import json
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

DISCHARGE_THRESHOLDS: tuple[int, ...] = (20, 15, 10)
CHARGE_THRESHOLDS: tuple[int, ...] = (80, 90, 100)
BATTERY_CHECK_INTERVAL_SECONDS = 600


@dataclass(frozen=True)
class BatteryStatus:
    percentage: int
    status: str
    plugged: str

    @property
    def is_charging(self) -> bool:
        return self.status in ("CHARGING", "FULL") or self.plugged != "UNPLUGGED"


@dataclass
class BatteryState:
    mode: Optional[str] = None
    sent: list[int] = field(default_factory=list)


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
    return BatteryStatus(
        percentage=int(percentage),
        status=str(data.get("status", "")),
        plugged=str(data.get("plugged", "")),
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
    return BatteryState(mode=mode, sent=sent)


def save_state(path: Path, state: BatteryState) -> None:
    try:
        path.write_text(
            json.dumps({"mode": state.mode, "sent": state.sent}),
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


def log_battery(path: Path, battery: BatteryStatus, notified: bool) -> None:
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    charging = "yes" if battery.is_charging else "no"
    line = (
        f"{stamp} level={battery.percentage} status={battery.status} "
        f"plugged={battery.plugged} charging={charging} notified={'yes' if notified else 'no'}"
    )
    try:
        with path.open("a", encoding="utf-8") as file:
            file.write(line + "\n")
    except Exception:
        pass


def check_battery(
    state_path: Path,
    log_path: Path,
    notify: Callable[[str], None],
) -> Optional[str]:
    battery = read_battery_status()
    if battery is None:
        return None
    state = load_state(state_path)
    message = evaluate_battery(state, battery)
    save_state(state_path, state)
    log_battery(log_path, battery, message is not None)
    if message is not None:
        try:
            notify(message)
        except Exception:
            pass
    return message
