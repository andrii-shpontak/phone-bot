#!/data/data/com.termux/files/usr/bin/sh
cd "$(dirname "$0")" || exit 1
while true; do
  if ! pgrep -f "python bot.py" >/dev/null 2>&1; then
    echo "$(date '+%Y-%m-%d %H:%M:%S') Watchdog starting bot" >> bot.log
    python bot.py >> bot.log 2>&1
  fi
  sleep 30
done
