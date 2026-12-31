# Job Copilot

A Telegram bot that scores a job posting against your real profile, tailors a one-page resume PDF, and pre-fills the application form in a visible browser. You review the form and click Submit yourself.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![n8n](https://img.shields.io/badge/n8n-workflow-ff6d5a.svg)](https://n8n.io/)
[![Tests](https://github.com/yusufalsultani/job-copilot/actions/workflows/tests.yml/badge.svg)](https://github.com/yusufalsultani/job-copilot/actions/workflows/tests.yml)

## The problem

Job hunting means repeating the same work for every posting: read the job description, judge whether it is worth applying, rewrite your resume for it, copy your details into a form, and upload a PDF.

Job Copilot does the repetitive parts from Telegram and keeps you in control of the final step. It uses only the facts in your profile file. It does not invent experience, and it never clicks Submit.

## Features

- **Chat interface**: send a job link or paste the job description to your Telegram bot.
- **Job reading**: when you send a link, the n8n workflow fetches the page as text with [Jina Reader](https://jina.ai/reader/). When you paste text, it uses the text directly.
- **Honest fit score**: Groq returns a score from 1 to 10 and a short reason that names the biggest gap. The workflow uses the model `openai/gpt-oss-120b` with a strict prompt to avoid invented claims.
- **Low-fit skip**: postings scored below 6 are skipped with a short reason, and no resume is made.
- **Tailored resume PDF**: FastAPI builds an HTML resume from `data/portfolio_master.json` and prints a one-page A4 PDF with Playwright (Chromium). It reports whether the PDF is one page.
- **Approval step**: the bot sends the PDF, the chosen projects, the resume summary, a cover note, and any screening answers. You choose **Approve & Auto-Fill** or **Skip** in Telegram.
- **Visible browser auto-fill**: Playwright opens a normal Chromium window (it tries Microsoft Edge first on Windows), fills common fields, uploads your resume PDF, adds a banner, highlights the Submit button, and waits. It never clicks Submit.
- **Field report**: `GET /autofill/status` shows filled fields, skipped fields, and whether the resume was uploaded. `POST /autofill/refill` fills the open tab again after you log in or move to the next step.
- **Local practice form**: `GET /test-form` serves a small form so you can test auto-fill without applying anywhere.

## Architecture

The diagram matches the nodes and connections in [`n8n/job-copilot-workflow.json`](n8n/job-copilot-workflow.json).

```mermaid
flowchart LR
    TG["Telegram Trigger"] --> PM["Parse Message<br/>chat allow-list check"]
    PM --> SU{"Scrape URL?"}
    SU -- "yes" --> JINA["Jina Reader<br/>r.jina.ai"]
    SU -- "no (pasted text)" --> PJD["Prepare JD"]
    JINA --> PJD
    PJD --> GP["Get Profile<br/>GET /profile"]
    GP --> BGR["Build Groq Request"]
    BGR --> GROQ["Groq<br/>chat completions"]
    GROQ --> PR["Parse Result"]
    PR --> GF{"Good Fit?<br/>score >= 6"}
    GF -- "yes" --> GR["Generate Resume<br/>POST /generate-resume"]
    GR --> CA["Compose Approval"]
    CA --> DP["Download PDF<br/>GET /resumes/{file}"]
    DP --> SP["Send PDF"]
    SP --> AA["Approve Application?<br/>Approve / Skip"]
    AA --> AP{"Approved?"}
    AP -- "no" --> SKIP["Tell: Skipped"]
    AP -- "yes" --> HU{"Has Apply URL?"}
    HU -- "yes" --> SA["Start Autofill<br/>POST /autofill"]
    SA --> BO["Tell: Browser Opened"]
    HU -- "no" --> NU["Tell: No URL"]
    GF -- "no" --> LF["Tell: Low Fit"]
```

The FastAPI app runs on your machine at `127.0.0.1:8000`. It serves `/health`, `/profile`, `/generate-resume`, `/resumes/{filename}`, `/autofill`, `/autofill/status`, `/autofill/refill`, and `/test-form`.

## Requirements

- Python 3.10 or newer
- [n8n](https://n8n.io/) (Cloud or self-hosted) with a public HTTPS webhook URL for the Telegram Trigger
- A Groq API key
- A Telegram bot token and your Telegram chat ID
- Playwright Chromium (installed with `playwright install chromium`)

n8n must run on the same machine as FastAPI, because the workflow calls `http://127.0.0.1:8000`. FastAPI listens on localhost only.

## Quick start

### macOS / Linux

```bash
git clone https://github.com/yusufalsultani/job-copilot.git
cd job-copilot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
# On minimal Linux systems, also run: playwright install-deps chromium (needs root)
cp data/portfolio_master.example.json data/portfolio_master.json
cp .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Windows (PowerShell)

```powershell
git clone https://github.com/yusufalsultani/job-copilot.git
cd job-copilot
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
copy data\portfolio_master.example.json data\portfolio_master.json
copy .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Check the API

With the server running:

- Open <http://127.0.0.1:8000/health>. You should see `{"status":"ok"}`.
- Open <http://127.0.0.1:8000/test-form> for the practice application form.
- Open <http://127.0.0.1:8000/profile>. It returns your `data/portfolio_master.json` as JSON.

### Fill in your profile

Edit `data/portfolio_master.json`. Keep every claim true. The example file uses fake data; do not put real personal data in `portfolio_master.example.json`.

### Set up n8n

1. Import `n8n/job-copilot-workflow.json` into n8n (**Workflows → Import from File**).
2. Open the **Telegram Trigger** node and select (or create) a Telegram credential with your bot token.
3. Select the same Telegram credential on **Send PDF**, **Approve Application?**, **Tell: Browser Opened**, **Tell: No URL**, **Tell: Skipped**, and **Tell: Low Fit**.
4. Open the **Groq** node and select (or create) a **Header Auth** credential:
   - Name: `Authorization`
   - Value: `Bearer ` followed by your Groq API key
5. Open the **Parse Message** node and set `ALLOWED_CHAT_ID` to your chat ID as a string, for example `const ALLOWED_CHAT_ID = '123456789';`. While this value is empty, the workflow blocks every chat.
6. Save the workflow and activate it.
7. Send your bot a job link or paste a job description.

The exported workflow has no stored credential IDs or webhook IDs. You select your own credentials after import.

### Run the tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Getting the keys

### Groq API key

1. Sign in at <https://console.groq.com/>.
2. Open **API Keys** and create a new key.
3. Copy the key (it starts with `gsk_`) and store it safely. The full key is shown once.
4. Put it in the n8n **Groq** node's Header Auth credential as `Bearer gsk_...`.

### Telegram bot token

1. In Telegram, open [@BotFather](https://t.me/BotFather).
2. Send `/newbot`, choose a name, and choose a username that ends with `bot`.
3. Copy the token (it looks like `123456789:AA...`).
4. Put it in the n8n Telegram credential.

### Telegram chat ID

1. Send any message to your new bot.
2. Message [@userinfobot](https://t.me/userinfobot) to get your numeric chat ID. You can also open `https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getUpdates` and read `result[].message.chat.id`, but that only works while the bot webhook is not active.
3. Put the number in the **Parse Message** node as `ALLOWED_CHAT_ID`.
4. Only this chat can use the bot. All other chats are blocked with an error.

## Public HTTPS webhook for n8n's Telegram Trigger

Telegram only sends updates to a public HTTPS URL with a valid certificate. A Telegram Trigger cannot receive messages from `localhost`.

- **n8n Cloud**: the instance already has a public HTTPS URL. Activate the workflow and the Telegram Trigger registers its webhook automatically.
- **Self-hosted n8n**: expose n8n over HTTPS with a reverse proxy (for example Caddy or Nginx with a certificate), or with a tunnel such as Cloudflare Tunnel, ngrok, or Tailscale Funnel. Then set this environment variable for n8n and restart it:

  ```bash
  WEBHOOK_URL=https://your-public-host/
  ```

  Activate the workflow. The Telegram Trigger sets its webhook to `https://your-public-host/webhook/...`. Send a message to the bot and check the n8n execution list to confirm it arrived.

For a local test, run a tunnel to n8n's port (default `5678`), set `WEBHOOK_URL` to the tunnel's HTTPS URL, restart n8n, and activate the workflow.

## Example `.env`

`.env` is gitignored. The FastAPI app does not read this file: the Groq key and bot token go into n8n credentials, and the chat ID goes into the Parse Message node. Keep `.env` as a local reference for these values.

```dotenv
GROQ_API_KEY=gsk_your_groq_api_key_here
TELEGRAM_BOT_TOKEN=123456789:AA_your_telegram_bot_token_here
TELEGRAM_CHAT_ID=123456789
```

See [`.env.example`](.env.example). Never commit `.env` or your real `data/portfolio_master.json`.

## Privacy: what is sent where

Job Copilot runs locally, but a few steps use outside services:

- **Jina Reader**: when you send a job link, the link is sent to `https://r.jina.ai/<url>` to fetch the page text. Pasted job text is not sent to Jina.
- **Groq**: the job description text (up to 6000 characters) and your profile facts (summary, skills, experience, certifications, and projects) are sent to the Groq API to score the match and draft the resume text, cover note, and screening answers.
- **Telegram**: your messages, the bot replies, the resume PDF, and approval prompts pass through Telegram.
- **Application site**: when you approve auto-fill, Playwright opens the job link in a local browser. That site sees normal browser traffic. Form values are typed locally, and nothing is submitted by Job Copilot.
- **Local files**: `data/portfolio_master.json` and generated PDFs in `output/` stay on your machine and are gitignored.

No analytics or other network calls exist in this repository.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| `ModuleNotFoundError: No module named 'app'` | Run `uvicorn` from the repository root with the virtual environment active. |
| Playwright cannot find a browser | Run `playwright install chromium`. On Windows, the script tries Microsoft Edge first, then bundled Chromium. On minimal Linux, run `playwright install-deps chromium` (needs root) if a system library is missing. |
| Bot does not answer | Confirm the workflow is active, n8n is running, and `WEBHOOK_URL` is a public HTTPS URL. Check the n8n execution log. |
| `ALLOWED_CHAT_ID is not set` | Open the Parse Message node and set `ALLOWED_CHAT_ID` to your numeric chat ID. |
| `Blocked chat id` | The message came from a different chat. Use the chat ID of the chat you set in Parse Message. |
| `Could not read the job description` | Jina Reader could not read the page (for example, a login wall). Paste the job description text instead. |
| Groq errors or timeouts | Check the Header Auth value (`Bearer gsk_...`). The Groq node retries 3 times, 5 seconds apart. |
| `A browser session is already open` | Close the existing Chromium window, then try again. Only one auto-fill session runs at a time. |
| `Resume PDF not found` | Generate the resume first, or check the `filename`/`pdf_path` sent to `/autofill`. |
| n8n cannot reach `127.0.0.1:8000` | Run n8n on the same machine as FastAPI. FastAPI is bound to localhost on purpose. |
| PDF is more than one page | Shorten the summary or project bullets, or choose fewer projects. The workflow warns you when `one_page` is false. |
| `Activate.ps1` is blocked on Windows | Run `Set-ExecutionPolicy -Scope Process Bypass` in that PowerShell window, then activate again. |

## Limitations

- Single-user tool with one allowed Telegram chat and one browser session at a time.
- Auto-fill recognizes common fields only: email, phone, first name, last name, full name, LinkedIn, GitHub, location, cover note, and resume upload. Other questions are listed as skipped unless a matching entry is passed in `answers`.
- Answer matching is a simple case-insensitive phrase match on the field label and attributes.
- FastAPI has no authentication. Keep it bound to `127.0.0.1`.
- The workflow uses Groq model `openai/gpt-oss-120b`; your Groq account must have access to it.
- Jina Reader cannot read every site. Some job boards block automated fetches or need login.
- The resume uses one A4 template. The one-page check counts PDF page objects as a simple heuristic.
- `application_defaults` in the profile file is not used by the current code.
- The fit score and drafts come from an LLM. Always review the PDF, cover note, and answers before you approve.

## Roadmap

Ideas and planned improvements, not current features:

- Configurable fit-score threshold.
- Use `application_defaults` for common screening answers.
- More field patterns and more reliable answer matching.
- Additional resume templates.
- Optional configurable LLM endpoint and model.
- Playwright tests for the browser auto-fill flow.
- A same-host launcher script for FastAPI and n8n.

## Contributing and feedback

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first. Use the issue templates for bug reports and feature requests, and never include secrets or real personal data in issues, logs, or commits.

If Job Copilot saves you time, please give the repository a star. Stars help other people find it. If something is missing or broken, open an issue with your feedback. Your reports shape what gets fixed next.

## License

[MIT](LICENSE)
