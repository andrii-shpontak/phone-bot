import time
from pathlib import Path

from phonebot.ai_analysis import generate_price_commentary
from phonebot.battery import BATTERY_CHECK_INTERVAL_SECONDS, check_battery
from phonebot.config import get_settings
from phonebot.phone_status import get_phone_status_text
from phonebot.quotes import fetch_yahoo_quote, format_quote_text
from phonebot.telegram_client import TelegramClient
from phonebot.weather import fetch_mizhhiria_weather, format_weather_text

BASE_DIR = Path(__file__).resolve().parent
BATTERY_STATE_PATH = BASE_DIR / "battery_state.json"
BATTERY_LOG_PATH = BASE_DIR / "battery.log"


def log(message: str) -> None:
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"{stamp} {message}", flush=True)


def handle_hardware_command(client: TelegramClient, chat_id: str) -> None:
    try:
        text = get_phone_status_text()
    except Exception as error:
        text = f"⚙️ Hardware status failed: {error}"
    client.send_message(text, chat_id=chat_id)
    log("Replied to /hardware")


def handle_weather_command(client: TelegramClient, chat_id: str) -> None:
    try:
        weather_days, hourly_list = fetch_mizhhiria_weather()
        weather_str = format_weather_text(weather_days, hourly_list)
        text = "\n".join(["🌤️ **Weather Forecast**", "", weather_str])
    except Exception as error:
        text = f"🌤️ Weather failed: {error}"

    client.send_message(text, chat_id=chat_id)
    log("Replied to /weather")


def handle_markets_command(client: TelegramClient, chat_id: str, gemini_key: str) -> None:
    try:
        brent = fetch_yahoo_quote("BZ=F", "Brent Oil")
        btc = fetch_yahoo_quote("BTC-USD", "Bitcoin")

        brent_str = format_quote_text(brent, "🛢️")
        btc_str = format_quote_text(btc, "₿")
        ai_comment = generate_price_commentary(brent, btc, gemini_key)

        parts = [
            "📊 **Markets**",
            "",
            brent_str,
            btc_str,
            "",
            ai_comment,
        ]
        text = "\n".join(parts)
    except Exception as error:
        text = f"📊 Markets failed: {error}"

    client.send_message(text, chat_id=chat_id)
    log("Replied to /markets")


def run_battery_check(client: TelegramClient) -> None:
    try:
        message = check_battery(
            BATTERY_STATE_PATH,
            BATTERY_LOG_PATH,
            lambda text: client.send_message(text),
        )
        if message:
            log(f"Battery notification sent: {message}")
    except Exception as error:
        log(f"Battery check failed: {error}")


def main() -> None:
    settings = get_settings()
    if not settings.telegram_token or not settings.telegram_chat_id:
        raise SystemExit("TELEGRAM_TOKEN and TELEGRAM_CHAT_ID must be set in .env")

    client = TelegramClient(settings.telegram_token, settings.telegram_chat_id)
    log("Phone bot started")

    try:
        client.set_commands()
    except Exception as error:
        log(f"Setting commands failed: {error}")

    offset = None
    next_battery_check = 0.0

    while True:
        if time.monotonic() >= next_battery_check:
            next_battery_check = time.monotonic() + BATTERY_CHECK_INTERVAL_SECONDS
            run_battery_check(client)

        try:
            updates = client.get_updates(offset, timeout=25)
        except Exception as error:
            log(f"Telegram poll failed: {error}")
            time.sleep(5)
            continue

        for update in updates:
            offset = update["update_id"] + 1
            message = update.get("message") or {}
            text = (message.get("text") or "").strip()
            chat_id = str(message.get("chat", {}).get("id", ""))
            if not text:
                continue

            if chat_id != settings.telegram_chat_id:
                log(f"Replied to unknown chat {chat_id}")
                try:
                    client.send_message("You are not in the owners list.", chat_id=chat_id)
                except Exception:
                    pass
                continue

            cmd = text.split("@")[0].lower()
            if cmd == "/hardware":
                try:
                    handle_hardware_command(client, chat_id)
                except Exception as error:
                    log(f"Hardware command failed: {error}")
            elif cmd == "/weather":
                try:
                    handle_weather_command(client, chat_id)
                except Exception as error:
                    log(f"Weather command failed: {error}")
            elif cmd == "/markets":
                try:
                    handle_markets_command(client, chat_id, settings.gemini_api_key)
                except Exception as error:
                    log(f"Markets command failed: {error}")


if __name__ == "__main__":
    main()
