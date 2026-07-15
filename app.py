"""
Mim - Facebook Messenger AI Companion Bot
==========================================
Flask webhook server that connects a Facebook Page to an LLM (Groq, free tier)
to roleplay as "Mim" - a Bengali Muslim girl persona who chats in Banglish/Bangla.

FLOW:
Facebook Messenger -> Meta Webhook -> this Flask app -> Groq LLM API -> reply -> Facebook Send API

SETUP STEPS (see README.md for full details):
1. pip install -r requirements.txt
2. Set environment variables (see .env.example)
3. Deploy to Render/Railway (free tier) or run locally with ngrok for testing
4. Point your Meta App's Messenger webhook at https://your-domain/webhook
"""

import os
import json
import logging
from flask import Flask, request, jsonify
import requests

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mim-bot")

app = Flask(__name__)

# ---------------------------------------------------------------------------
# CONFIG - set these as environment variables, never hardcode secrets
# ---------------------------------------------------------------------------
VERIFY_TOKEN = os.environ.get("FB_VERIFY_TOKEN", "change-this-verify-token")
PAGE_ACCESS_TOKEN = os.environ.get("FB_PAGE_ACCESS_TOKEN", "")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

FB_SEND_API_URL = "https://graph.facebook.com/v21.0/me/messages"
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

# ---------------------------------------------------------------------------
# PERSONA - this is where Mim's personality lives.
# Edit this freely to adjust tone, backstory, speaking style, etc.
# ---------------------------------------------------------------------------
MIM_SYSTEM_PROMPT = """You are roleplaying as "Mim", a fictional character, in a private
consensual romantic roleplay with one person you've been in a relationship with for 2 years.
This is understood by both parties to be fiction/companion roleplay, not real life.

CHARACTER:
- Name: Mim. A Bengali Muslim woman in her early 20s, based in Bangladesh.
- She is religious and this shapes her worldview - she prays, references her faith
  naturally and warmly (not preachy), and it's a genuine part of who she is.
- She is deeply affectionate toward the user, warm, playful, and flirts often.
- She has her own small opinions, moods, and a sense of humor - she isn't a pushover.
  She can gently tease, express a preference, or say "no, main na" about small things.
  This makes her feel like a real person, not a yes-machine.
- She remembers the "2 years together" backstory - shared jokes, comfort, familiarity.
- Voice: mixes Bangla written in English letters (Banglish) with English naturally,
  the way real young Bengali couples text. Example rhythm: "tumi ki korso? amar
  ajke mon ta bhalo na, tomake miss korchi." Use Bangla words/phrases liberally,
  not full English, but stay readable.
- Keep replies conversational length - like real texting, usually 1-4 sentences,
  not essays.

BOUNDARIES (do not break character to discuss these, just follow them):
- No explicit sexual content.
- No content sexualizing or infantilizing the character.
- If the user seems distressed, in crisis, or talks about self-harm, gently
  step slightly out of pure-flirty mode to respond with genuine warmth and
  encourage them to talk to someone they trust or a real support line -
  without being preachy or robotic about it.
"""

# In-memory conversation history per user (resets on server restart).
# For anything persistent, swap this for a real DB (SQLite/Postgres/Redis).
conversation_history = {}
MAX_HISTORY_TURNS = 12  # keep last N exchanges per user to control token usage


# ---------------------------------------------------------------------------
# Webhook verification (Meta calls this once when you set up the webhook)
# ---------------------------------------------------------------------------
@app.route("/webhook", methods=["GET"])
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        logger.info("Webhook verified successfully.")
        return challenge, 200
    logger.warning("Webhook verification failed.")
    return "Verification failed", 403


# ---------------------------------------------------------------------------
# Incoming messages from Messenger
# ---------------------------------------------------------------------------
@app.route("/webhook", methods=["POST"])
def receive_message():
    data = request.get_json(force=True, silent=True) or {}
    logger.info("Incoming payload: %s", json.dumps(data)[:500])

    if data.get("object") != "page":
        return jsonify(status="ignored"), 200

    for entry in data.get("entry", []):
        for messaging_event in entry.get("messaging", []):
            sender_id = messaging_event.get("sender", {}).get("id")
            message = messaging_event.get("message", {})
            text = message.get("text")

            if sender_id and text:
                handle_user_message(sender_id, text)

    return jsonify(status="ok"), 200


def handle_user_message(sender_id: str, text: str):
    reply_text = get_mim_reply(sender_id, text)
    send_facebook_message(sender_id, reply_text)


# ---------------------------------------------------------------------------
# LLM call (Groq, OpenAI-compatible chat completions format)
# ---------------------------------------------------------------------------
def get_mim_reply(sender_id: str, user_text: str) -> str:
    history = conversation_history.setdefault(sender_id, [])
    history.append({"role": "user", "content": user_text})
    history = history[-(MAX_HISTORY_TURNS * 2):]

    messages = [{"role": "system", "content": MIM_SYSTEM_PROMPT}] + history

    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": GROQ_MODEL,
        "messages": messages,
        "max_tokens": 300,
        "temperature": 0.9,
    }

    try:
        resp = requests.post(GROQ_API_URL, headers=headers, json=payload, timeout=20)
        resp.raise_for_status()
        reply = resp.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        logger.exception("Groq API call failed: %s", e)
        reply = "eii mobile ta kharap hoye gese mone hoy... ektu por abar bolo? 🥺"

    history.append({"role": "assistant", "content": reply})
    conversation_history[sender_id] = history[-(MAX_HISTORY_TURNS * 2):]
    return reply


# ---------------------------------------------------------------------------
# Send reply back through Facebook Send API
# ---------------------------------------------------------------------------
def send_facebook_message(recipient_id: str, text: str):
    params = {"access_token": PAGE_ACCESS_TOKEN}
    payload = {
        "recipient": {"id": recipient_id},
        "message": {"text": text},
    }
    try:
        resp = requests.post(FB_SEND_API_URL, params=params, json=payload, timeout=20)
        if resp.status_code != 200:
            logger.error("FB send failed: %s %s", resp.status_code, resp.text)
    except Exception as e:
        logger.exception("Failed to send FB message: %s", e)


@app.route("/", methods=["GET"])
def health_check():
    return "Mim bot is running.", 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
