# Job Copilot

Telegram bot that scrapes a job posting, scores your fit with Groq, tailors a one-page resume PDF, and opens the application form pre-filled. You review and click Submit yourself.

Stack: n8n, FastAPI, Playwright, Groq, Telegram.

## Setup
1. `python -m venv .venv` then `.\.venv\Scripts\Activate.ps1`
2. `pip install -r requirements.txt` and `playwright install chromium`
3. Copy `data/portfolio_master.example.json` to `data/portfolio_master.json` and fill in your details
4. Create `.env` with GROQ_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
5. Run `uvicorn app.main:app --port 8000`
6. Import `n8n/job-copilot-workflow.json` into n8n, add your Telegram and Groq credentials, and set your chat ID in the Parse Message node
