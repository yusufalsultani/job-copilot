# Contributing to Job Copilot

Thanks for helping improve Job Copilot.

## Report bugs and request features

- Search existing issues first.
- Open a bug report or feature request with the issue templates.
- Include your operating system, Python version, and the steps to reproduce.
- Remove API keys, bot tokens, chat IDs, resume text, and other personal data from logs and screenshots.

## Send a pull request

1. Fork the repository and create a branch from `main`:
   ```bash
   git checkout -b fix/short-description
   ```
2. Make small, focused changes.
3. Install dependencies and run the tests:
   ```bash
   python -m venv .venv
   source .venv/bin/activate   # Windows: .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt -r requirements-dev.txt
   pytest -q
   ```
4. Update `README.md` if behavior, setup, or privacy changes.
5. Open a pull request and describe what changed and how you tested it.

## Security and privacy rules

- Never commit `.env`, API keys, bot tokens, chat IDs, or the real `data/portfolio_master.json`.
- Keep `data/portfolio_master.example.json` fake. Use `example.com` addresses and fictional employers, schools, and projects.
- Do not store n8n credentials, `webhookId` values, or instance IDs in the workflow JSON.
- Keep the chat check in the Parse Message node fail closed: an empty `ALLOWED_CHAT_ID` must block every chat.
- Keep FastAPI bound to `127.0.0.1` in documentation and scripts.
- Job Copilot must never click Submit on an application form.

## Code style

- Keep Python code simple and readable, with comments only where behavior is not obvious.
- Keep the n8n workflow JSON valid and importable into n8n.
- Do not add new services or data collection without documenting it in the privacy section.

## License

By contributing, you agree that your contributions are licensed under the MIT License.
