# phone-bot

Telegram bot for monitoring system status, market quotes (Brent, Bitcoin), and weather forecasts with AI commentary.

## Commands

- `/hardware` — battery, RAM, disk, load
- `/battery` — current battery state and 24h stats from `battery.log`
- `/weather` — weather forecast
- `/markets` — Brent, Bitcoin and AI commentary

The bot checks the battery every 10 minutes, logs every check to `battery.log`, and sends one-time alerts at 20/15/10% while discharging and 80/90/100% while charging. It also alerts once when the battery exceeds 40°C while charging. Sent thresholds are stored in `battery_state.json`. On startup the bot sends a message with the phone uptime.

## Setup & Running

1. Create `.env` file in the root directory with:
   ```env
   TELEGRAM_TOKEN=your_bot_token
   TELEGRAM_CHAT_ID=your_chat_id
   GEMINI_API_KEY=your_gemini_api_key
   ```
2. Run the bot:
   ```bash
   python bot.py
   ```

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## Auto-start on Android (Termux:Boot)

1. Install **Termux:Boot** from F-Droid or Google Play.
2. Open Termux:Boot app once at least.
3. Copy the boot script to Termux boot directory:
   ```bash
   mkdir -p ~/.termux/boot
   cp scripts/termux_boot.sh ~/.termux/boot/phone-bot.sh
   chmod +x ~/.termux/boot/phone-bot.sh
   chmod +x ~/phone-bot/watchdog.sh
   ```
4. Now after phone reboot, Termux:Boot will automatically start the watchdog and bot in the background with wake lock.
