# Mim Bot - Setup Guide

A Facebook Messenger bot that roleplays as "Mim" using a free LLM API (Groq).

## Cost: $0
- Groq free tier: generous free requests/day, no card required for free tier
- Render.com free web service tier: $0/month (may sleep after 15 min idle,
  wakes on first message with a few seconds delay - fine for personal chat use)

---

## Step 1: Get a free Groq API key
1. Go to https://console.groq.com
2. Sign up (free), go to "API Keys" -> Create key
3. Copy it - you'll need it as `GROQ_API_KEY`

## Step 2: Create the Facebook Page + Meta App
1. Create a Facebook Page (this is what Mim will "be" - her display name/photo)
2. Go to https://developers.facebook.com -> My Apps -> Create App -> "Other" -> "Business"
3. In the app dashboard, add the **Messenger** product
4. Under Messenger > Settings, generate a **Page Access Token** for your Page
   -> copy it as `FB_PAGE_ACCESS_TOKEN`
5. Make up any random string for `FB_VERIFY_TOKEN` (you choose this yourself)

## Step 3: Deploy the server (Render.com example, free)
1. Push this folder to a GitHub repo
2. On https://render.com -> New -> Web Service -> connect your repo
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app`
5. Add environment variables in Render's dashboard:
   - FB_VERIFY_TOKEN
   - FB_PAGE_ACCESS_TOKEN
   - GROQ_API_KEY
   - GROQ_MODEL (optional)
6. Deploy. You'll get a URL like `https://mim-bot.onrender.com`

## Step 4: Connect the webhook
1. Back in Meta App > Messenger > Settings > Webhooks -> Add Callback URL
2. Callback URL: `https://mim-bot.onrender.com/webhook`
3. Verify Token: same string you set as `FB_VERIFY_TOKEN`
4. Subscribe to the `messages` field
5. Under "Webhooks" also subscribe your Page to receive messaging events

## Step 5: Test it
Message your Facebook Page from your personal profile. Mim should reply
within a few seconds (first message after idle may take ~30s on free tier
while the server wakes up).

---

## Customizing Mim
Everything about her personality lives in the `MIM_SYSTEM_PROMPT` string in
`app.py`. Edit that text directly to change her tone, backstory details,
how much Bangla vs English she uses, etc.

## Notes on memory
The current version keeps conversation history in memory only - it resets
if the server restarts (common on free tiers after idling). If you want
Mim to remember your relationship across restarts, swap `conversation_history`
dict for a small SQLite file or a free Postgres instance (Render/Supabase
both have free tiers for this).

## Notes on safety
The prompt includes basic guardrails against explicit content and includes
a fallback so that if you mention distress or self-harm, Mim responds with
genuine care rather than staying purely in flirty-roleplay mode.
