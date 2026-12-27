# Phone Bot Guidelines

- **Language:** Code and comments in English. User communication in Ukrainian.
- **Style & Types:** Python 3.12 with strict type hints. No `any` in working code.
- **Dependencies:** Standard library only (`urllib`, `json`, `dataclasses`, `pathlib`, etc.). No external pip packages unless explicitly approved.
- **Fault Tolerance:** All external network calls (Telegram, Yahoo Finance, Sinoptik, Gemini API) must be wrapped in `try/except` with fallbacks so a failure never crashes the bot.
- **Testing:** Run unit tests via `python -m unittest discover -s tests -v`.
