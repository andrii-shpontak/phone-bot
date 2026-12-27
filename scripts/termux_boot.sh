#!/data/data/com.termux/files/usr/bin/sh
# Termux:Boot script for phone-bot auto-start after phone reboot
termux-wake-lock
cd "$(dirname "$0")/.." || cd ~/phone-bot
python bot.py > bot.log 2>&1 &
