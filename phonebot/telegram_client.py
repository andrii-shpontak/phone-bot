import json
import urllib.error
import urllib.request
from typing import Dict, List, Optional


class TelegramClient:
    def __init__(self, token: str, chat_id: str) -> None:
        self.token = token
        self.chat_id = chat_id

    def api_call(self, method: str, payload: Dict[str, object], timeout: int = 15) -> Dict[str, object]:
        request = urllib.request.Request(
            f"https://api.telegram.org/bot{self.token}/{method}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                result = json.load(response)
                if isinstance(result, dict):
                    return result
                return {}
        except urllib.error.HTTPError as error:
            body = error.read().decode(errors="replace")
            raise RuntimeError(
                f"Telegram {method} failed: HTTP {error.code} {body}"
            ) from None

    def send_message(self, text: str, chat_id: Optional[str] = None, parse_mode: Optional[str] = "Markdown") -> None:
        target_chat = chat_id if chat_id is not None else self.chat_id
        payload: Dict[str, object] = {"chat_id": target_chat, "text": text}
        if parse_mode:
            payload["parse_mode"] = parse_mode
        self.api_call("sendMessage", payload)

    def get_updates(self, offset: Optional[int], timeout: int) -> List[Dict[str, object]]:
        payload: Dict[str, object] = {"timeout": timeout}
        if offset is not None:
            payload["offset"] = offset
        response = self.api_call("getUpdates", payload, timeout=timeout + 10)
        result = response.get("result", [])
        if isinstance(result, list):
            return [item for item in result if isinstance(item, dict)]
        return []

    def set_commands(self) -> None:
        self.api_call(
            "setMyCommands",
            {
                "commands": [
                    {
                        "command": "hardware",
                        "description": "hardware",
                    },
                    {
                        "command": "weather",
                        "description": "weather",
                    },
                    {
                        "command": "markets",
                        "description": "markets",
                    },
                    {
                        "command": "battery",
                        "description": "battery",
                    },
                ]
            },
        )
