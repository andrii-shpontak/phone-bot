import json
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Optional

DISCHARGE_THRESHOLDS: tuple[int, ...] = (20, 15, 10)
CHARGE_THRESHOLDS: tuple[int, ...] = (80, 90, 100)
BATTERY_CHECK_INTERVAL_SECONDS = 600
HOT_TEMPERATURE_C = 40.0
HOT_RESET_TEMPERATURE_C = 38.0
REPORT_WINDOW_HOURS = 24
MAX_RATE_GAP_HOURS = 0.5


@dataclass(frozen=True)
class BatteryStatus:
    percentage: int
    status: str
    plugged: str
    temperature: Optional[float] = None

    @property
    def is_charging(self) -> bool:
        return self.status in ("CHARGING", "FULL") or self.plugged != "UNPLUGGED"


@dataclass
class BatteryState:
    mode: Optional[str] = None
    sent: list[int] = field(default_factory=list)
    hot_alert: bool = False


@dataclass(frozen=True)
class BatteryLogEntry:
    timestamp: datetime
    level: int
    status: str
    plugged: str
    temperature: Optional[float]
    charging: bool


def read_battery_status() -> Optional[BatteryStatus]:
    try:
        result = subprocess.run(
            ["termux-battery-status"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
    except Exception:
        return None
    try:
        data = json.loads(result.stdout)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    percentage = data.get("percentage")
    if isinstance(percentage, bool) or not isinstance(percentage, (int, float)):
        return None
    temperature_raw = data.get("temperature")
    temperature: Optional[float] = None
    if isinstance(temperature_raw, (int, float)) and not isinstance(temperature_raw, bool):
        temperature = float(temperature_raw)
    return BatteryStatus(
        percentage=int(percentage),
        status=str(data.get("status", "")),
        plugged=str(data.get("plugged", "")),
        temperature=temperature,
    )


def load_state(path: Path) -> BatteryState:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return BatteryState()
    if not isinstance(raw, dict):
        return BatteryState()
    mode = raw.get("mode")
    if mode not in ("charging", "discharging"):
        mode = None
    sent_raw = raw.get("sent")
    sent: list[int] = []
    if isinstance(sent_raw, list):
        for item in sent_raw:
            if isinstance(item, int) and not isinstance(item, bool):
                sent.append(item)
    hot_alert = raw.get("hot_alert") is True
    return BatteryState(mode=mode, sent=sent, hot_alert=hot_alert)


def save_state(path: Path, state: BatteryState) -> None:
    try:
        path.write_text(
            json.dumps(
                {"mode": state.mode, "sent": state.sent, "hot_alert": state.hot_alert}
            ),
            encoding="utf-8",
        )
    except Exception:
        pass


def discharge_message(threshold: int, percentage: int) -> str:
    if threshold <= 10:
        return f"🪫 CRITICAL: battery is below {threshold}% ({percentage}% left)"
    return f"🔋 Battery is below {threshold}% ({percentage}% left)"


def charge_message(threshold: int, percentage: int) -> str:
    if threshold >= 100:
        return f"🔋 Phone is fully charged ({percentage}%)"
    return f"🔌 Phone is charging and reached {threshold}% ({percentage}%)"


def evaluate_battery(state: BatteryState, battery: BatteryStatus) -> Optional[str]:
    mode = "charging" if battery.is_charging else "discharging"
    if state.mode != mode:
        state.mode = mode
        state.sent = []

    if mode == "discharging":
        crossed = [
            threshold
            for threshold in DISCHARGE_THRESHOLDS
            if battery.percentage < threshold and threshold not in state.sent
        ]
        if not crossed:
            return None
        threshold = min(crossed)
        state.sent.extend(crossed)
        return discharge_message(threshold, battery.percentage)

    crossed = [
        threshold
        for threshold in CHARGE_THRESHOLDS
        if battery.percentage >= threshold and threshold not in state.sent
    ]
    if not crossed:
        return None
    threshold = max(crossed)
    state.sent.extend(crossed)
    return charge_message(threshold, battery.percentage)


def evaluate_overheat(state: BatteryState, battery: BatteryStatus) -> Optional[str]:
    temperature = battery.temperature
    if temperature is None or not battery.is_charging:
        state.hot_alert = False
        return None
    if state.hot_alert:
        if temperature <= HOT_RESET_TEMPERATURE_C:
            state.hot_alert = False
        return None
    if temperature > HOT_TEMPERATURE_C:
        state.hot_alert = True
        return f"🔥 Battery hot: {temperature:.1f}°C while charging"
    return None


def log_battery(path: Path, battery: BatteryStatus, notified: bool) -> None:
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    charging = "yes" if battery.is_charging else "no"
    temp_text = f"{battery.temperature:.1f}" if battery.temperature is not None else "na"
    line = (
        f"{stamp} level={battery.percentage} status={battery.status} "
        f"plugged={battery.plugged} charging={charging} temp={temp_text} "
        f"notified={'yes' if notified else 'no'}"
    )
    try:
        with path.open("a", encoding="utf-8") as file:
            file.write(line + "\n")
    except Exception:
        pass


def parse_log_line(line: str) -> Optional[BatteryLogEntry]:
    parts = line.strip().split()
    if len(parts) < 4:
        return None
    try:
        timestamp = datetime.strptime(parts[0] + " " + parts[1], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    fields: dict[str, str] = {}
    for token in parts[2:]:
        if "=" in token:
            key, value = token.split("=", 1)
            fields[key] = value
    level_raw = fields.get("level")
    if level_raw is None:
        return None
    try:
        level = int(level_raw)
    except ValueError:
        return None
    temperature: Optional[float] = None
    temp_raw = fields.get("temp")
    if temp_raw is not None and temp_raw != "na":
        try:
            temperature = float(temp_raw)
        except ValueError:
            temperature = None
    status = fields.get("status", "")
    plugged = fields.get("plugged", "")
    charging_raw = fields.get("charging")
    if charging_raw in ("yes", "no"):
        charging = charging_raw == "yes"
    else:
        charging = status in ("CHARGING", "FULL") or plugged != "UNPLUGGED"
    return BatteryLogEntry(
        timestamp=timestamp,
        level=level,
        status=status,
        plugged=plugged,
        temperature=temperature,
        charging=charging,
    )


def read_log_entries(path: Path) -> list[BatteryLogEntry]:
    entries: list[BatteryLogEntry] = []
    try:
        with path.open("r", encoding="utf-8") as file:
            for line in file:
                entry = parse_log_line(line)
                if entry is not None:
                    entries.append(entry)
    except Exception:
        return []
    entries.sort(key=lambda entry: entry.timestamp)
    return entries


def format_battery_report(
    log_path: Path,
    now: Optional[datetime] = None,
    current: Optional[BatteryStatus] = None,
) -> str:
    if now is None:
        now = datetime.now()
    if current is None:
        current = read_battery_status()

    if current is None:
        lines = ["🔋 Battery now: N/A"]
    else:
        charging_text = "charging" if current.is_charging else "unplugged"
        temp_text = (
            f", {current.temperature:.1f}°C" if current.temperature is not None else ""
        )
        lines = [
            f"🔋 Battery now: {current.percentage}% {current.status} "
            f"({charging_text}){temp_text}"
        ]

    entries = [
        entry
        for entry in read_log_entries(log_path)
        if entry.timestamp >= now - timedelta(hours=REPORT_WINDOW_HOURS)
    ]
    if not entries:
        lines.append("📊 Last 24h: no log data yet")
        return "\n".join(lines)

    min_level = min(entry.level for entry in entries)
    total_drop = 0.0
    total_hours = 0.0
    for previous, current_entry in zip(entries, entries[1:]):
        if previous.charging or current_entry.charging:
            continue
        hours = (current_entry.timestamp - previous.timestamp).total_seconds() / 3600
        if hours <= 0 or hours > MAX_RATE_GAP_HOURS:
            continue
        drop = previous.level - current_entry.level
        if drop > 0:
            total_drop += drop
            total_hours += hours

    parts = [f"min {min_level}%"]
    if total_hours > 0:
        parts.append(f"discharge ~{total_drop / total_hours:.1f}%/h")

    sessions = 0
    previous_charging: Optional[bool] = None
    last_charging: Optional[datetime] = None
    for entry in entries:
        if entry.charging:
            last_charging = entry.timestamp
            if previous_charging is not True:
                sessions += 1
        previous_charging = entry.charging
    parts.append(f"charge sessions: {sessions}")
    if last_charging is not None:
        parts.append(f"last charging at {last_charging.strftime('%H:%M')}")

    lines.append("📊 Last 24h: " + ", ".join(parts))
    return "\n".join(lines)


def check_battery(
    state_path: Path,
    log_path: Path,
    notify: Callable[[str], None],
) -> list[str]:
    battery = read_battery_status()
    if battery is None:
        return []
    state = load_state(state_path)
    messages: list[str] = []
    level_message = evaluate_battery(state, battery)
    if level_message is not None:
        messages.append(level_message)
    hot_message = evaluate_overheat(state, battery)
    if hot_message is not None:
        messages.append(hot_message)
    save_state(state_path, state)
    log_battery(log_path, battery, bool(messages))
    for message in messages:
        try:
            notify(message)
        except Exception:
            pass
    return messages
