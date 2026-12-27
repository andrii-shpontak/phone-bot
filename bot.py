import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CHECK_INTERVAL_SECONDS = 5 * 60
CHARGE_BANDS = (80, 90, 100)
DISCHARGE_BANDS = (30, 20, 15, 10)


def load_env(path):
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


load_env(BASE_DIR / ".env")
TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

if not TOKEN or not CHAT_ID:
    raise SystemExit("TELEGRAM_TOKEN and TELEGRAM_CHAT_ID must be set in .env")


def log(message):
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"{stamp} {message}", flush=True)


def api_call(method, payload, timeout=15):
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{TOKEN}/{method}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        body = error.read().decode(errors="replace")
        raise RuntimeError(
            f"Telegram {method} failed: HTTP {error.code} {body}"
        ) from None


def send_message(text, chat_id=CHAT_ID):
    api_call("sendMessage", {"chat_id": chat_id, "text": text})


def read_battery():
    result = subprocess.run(
        ["termux-battery-status"],
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    return json.loads(result.stdout)


def run_command(args, timeout=10):
    result = subprocess.run(
        args,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
    )
    return result.stdout


def status_text():
    battery = read_battery()

    mem = {}
    with open("/proc/meminfo") as file:
        for line in file:
            key, _, rest = line.partition(":")
            mem[key] = int(rest.split()[0]) * 1024
    mem_total = mem["MemTotal"]
    mem_available = mem.get("MemAvailable", mem.get("MemFree", 0))
    mem_used = mem_total - mem_available

    disk = shutil.disk_usage(os.path.expanduser("~"))
    uptime_output = run_command(["uptime"])
    uptime_match = re.search(r"\bup\s+(.+?),\s+\d+\s+user", uptime_output)
    load_match = re.search(r"load average:\s*(.+?)\s*$", uptime_output)
    uptime = uptime_match.group(1) if uptime_match else "unknown"
    load = load_match.group(1) if load_match else "unknown"

    def gb(value):
        return value / 1024 / 1024 / 1024

    return "\n".join(
        [
            f"Battery: {battery['percentage']}% {battery['status']}, "
            f"{battery['temperature']} C",
            f"RAM: {gb(mem_used):.1f} / {gb(mem_total):.1f} GB used",
            f"Disk (home): {gb(disk.used):.1f} / {gb(disk.total):.1f} GB used",
            f"Load: {load}",
            f"Uptime: {uptime}",
        ]
    )


charge_band_sent = 0
discharge_band_sent = None


def check_battery():
    global charge_band_sent, discharge_band_sent

    battery = read_battery()
    percentage = battery["percentage"]
    status = battery["status"]
    plugged = battery.get("plugged", "UNPLUGGED")
    log(f"Battery: {percentage}% {status}")

    if status in ("CHARGING", "FULL") or plugged != "UNPLUGGED":
        discharge_band_sent = None
        reached = max((band for band in CHARGE_BANDS if percentage >= band), default=0)
        if reached > charge_band_sent:
            charge_band_sent = reached
            if reached == 100:
                text = f"Phone fully charged: {percentage}%"
            else:
                text = f"Phone charged: {percentage}% ({reached}%+)"
            send_message(text)
            log(f"Sent charge alert for {reached}%")
        return

    charge_band_sent = 0
    if percentage >= DISCHARGE_BANDS[0]:
        discharge_band_sent = None
        return

    reached = min(band for band in DISCHARGE_BANDS if percentage < band)
    if discharge_band_sent is None or reached < discharge_band_sent:
        discharge_band_sent = reached
        if reached == 10:
            text = f"CRITICAL: phone battery is {percentage}%"
        else:
            text = f"Phone battery low: {percentage}%"
        send_message(text)
        log(f"Sent discharge alert for {reached}%")


def get_updates(offset, timeout):
    payload = {"timeout": timeout}
    if offset is not None:
        payload["offset"] = offset
    response = api_call("getUpdates", payload, timeout=timeout + 10)
    return response.get("result", [])


def handle_status_command():
    try:
        text = status_text()
    except Exception as error:
        text = f"Status failed: {error}"
    send_message(text)
    log("Replied to /status")


def set_commands():
    api_call(
        "setMyCommands",
        {
            "commands": [
                {
                    "command": "status",
                    "description": "Phone status: battery, RAM, disk, load, uptime",
                },
            ]
        },
    )
    log("Bot commands menu set")


def main():
    log("Phone bot started")
    try:
        set_commands()
    except Exception as error:
        log(f"Setting commands failed: {error}")
    offset = None
    next_battery_check = 0.0

    while True:
        if time.monotonic() >= next_battery_check:
            try:
                check_battery()
            except Exception as error:
                log(f"Battery check failed: {error}")
            next_battery_check = time.monotonic() + CHECK_INTERVAL_SECONDS

        remaining = next_battery_check - time.monotonic()
        if remaining < 1:
            continue

        poll_timeout = max(1, min(25, int(remaining)))
        try:
            updates = get_updates(offset, poll_timeout)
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
            if chat_id != CHAT_ID:
                log(f"Replied to unknown chat {chat_id}")
                try:
                    send_message("You are not in the owners list.", chat_id=chat_id)
                except Exception as error:
                    log(f"Reply to unknown chat failed: {error}")
                continue
            if text.split("@")[0] == "/status":
                try:
                    handle_status_command()
                except Exception as error:
                    log(f"Status command failed: {error}")


if __name__ == "__main__":
    main()
