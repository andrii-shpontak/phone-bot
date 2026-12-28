#!/data/data/com.termux/files/usr/bin/sh
# Termux:Boot script for phone-bot auto-start after phone reboot
termux-wake-lock
cd ~/phone-bot || exit 1
setsid nohup ./watchdog.sh >> bot.log 2>&1 < /dev/null &
