import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    telegram_token: str
    telegram_chat_id: str
    gemini_api_key: str


# Minimal .env loader that never overrides existing environment variables.
def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def get_settings() -> Settings:
    base_dir = Path(__file__).resolve().parent.parent
    load_env(base_dir / ".env")
    token = os.environ.get("TELEGRAM_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
    gemini_key = os.environ.get("GEMINI_API_KEY", "")
    return Settings(
        telegram_token=token,
        telegram_chat_id=chat_id,
        gemini_api_key=gemini_key,
    )
