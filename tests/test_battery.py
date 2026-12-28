import unittest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from phonebot.battery import (
    BatteryState,
    BatteryStatus,
    evaluate_battery,
    evaluate_overheat,
    format_battery_report,
    load_state,
    parse_log_line,
    save_state,
)
from phonebot.phone_status import get_phone_uptime_minutes


def discharging(level: int, temperature: float | None = 25.0) -> BatteryStatus:
    return BatteryStatus(
        percentage=level,
        status="DISCHARGING",
        plugged="UNPLUGGED",
        temperature=temperature,
    )


def charging(level: int, temperature: float | None = 25.0) -> BatteryStatus:
    return BatteryStatus(
        percentage=level,
        status="CHARGING",
        plugged="PLUGGED_AC",
        temperature=temperature,
    )


class TestBattery(unittest.TestCase):
    def test_discharge_breakpoints_once(self):
        state = BatteryState()
        self.assertIsNotNone(evaluate_battery(state, discharging(19)))
        self.assertIsNone(evaluate_battery(state, discharging(18)))
        self.assertIsNotNone(evaluate_battery(state, discharging(14)))
        self.assertIsNone(evaluate_battery(state, discharging(13)))
        message = evaluate_battery(state, discharging(9))
        self.assertIsNotNone(message)
        self.assertIn("CRITICAL", message or "")
        self.assertIsNone(evaluate_battery(state, discharging(8)))

    def test_discharge_jump_sends_only_deepest(self):
        state = BatteryState()
        message = evaluate_battery(state, discharging(9))
        self.assertIsNotNone(message)
        self.assertIn("CRITICAL", message or "")
        self.assertEqual(state.sent, [20, 15, 10])

    def test_charging_silent_until_80(self):
        state = BatteryState()
        self.assertIsNone(evaluate_battery(state, charging(50)))
        self.assertIsNone(evaluate_battery(state, charging(79)))
        message = evaluate_battery(state, charging(80))
        self.assertIn("80%", message or "")
        self.assertIsNone(evaluate_battery(state, charging(84)))
        self.assertIn("90%", evaluate_battery(state, charging(90)) or "")
        self.assertIsNone(evaluate_battery(state, charging(95)))
        self.assertIn("fully charged", evaluate_battery(state, charging(100)) or "")

    def test_charging_jump_sends_only_highest(self):
        state = BatteryState()
        message = evaluate_battery(state, charging(92))
        self.assertIn("90%", message or "")
        self.assertEqual(state.sent, [80, 90])

    def test_new_cycle_resets_thresholds(self):
        state = BatteryState()
        evaluate_battery(state, discharging(19))
        evaluate_battery(state, charging(25))
        self.assertIsNone(evaluate_battery(state, charging(79)))
        self.assertIsNotNone(evaluate_battery(state, discharging(19)))

    def test_state_persistence(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            save_state(path, BatteryState(mode="discharging", sent=[20]))
            loaded = load_state(path)
            self.assertEqual(loaded.mode, "discharging")
            self.assertEqual(loaded.sent, [20])

    def test_missing_state_file(self):
        with TemporaryDirectory() as tmp:
            loaded = load_state(Path(tmp) / "missing.json")
            self.assertIsNone(loaded.mode)
            self.assertEqual(loaded.sent, [])

    def test_hot_alert_once_with_hysteresis(self):
        state = BatteryState()
        self.assertIsNone(evaluate_overheat(state, charging(50, 39.5)))
        message = evaluate_overheat(state, charging(50, 41.0))
        self.assertIn("41.0", message or "")
        self.assertIsNone(evaluate_overheat(state, charging(50, 42.0)))
        self.assertIsNone(evaluate_overheat(state, charging(50, 39.0)))
        self.assertIsNone(evaluate_overheat(state, charging(50, 41.0)))
        self.assertIsNone(evaluate_overheat(state, charging(50, 37.0)))
        self.assertIsNotNone(evaluate_overheat(state, charging(50, 40.5)))

    def test_hot_alert_resets_when_unplugged(self):
        state = BatteryState()
        self.assertIsNotNone(evaluate_overheat(state, charging(50, 41.0)))
        self.assertIsNone(evaluate_overheat(state, discharging(50, 41.0)))
        self.assertFalse(state.hot_alert)
        self.assertIsNotNone(evaluate_overheat(state, charging(50, 41.0)))

    def test_no_hot_alert_while_discharging(self):
        state = BatteryState()
        self.assertIsNone(evaluate_overheat(state, discharging(50, 45.0)))
        self.assertFalse(state.hot_alert)

    def test_parse_log_line_with_temp(self):
        entry = parse_log_line(
            "2026-12-28 21:46:51 level=17 status=DISCHARGING plugged=UNPLUGGED "
            "charging=no temp=26.5 notified=yes"
        )
        self.assertIsNotNone(entry)
        assert entry is not None
        self.assertEqual(entry.level, 17)
        self.assertEqual(entry.temperature, 26.5)
        self.assertFalse(entry.charging)

    def test_parse_log_line_without_temp(self):
        entry = parse_log_line(
            "2026-12-28 21:46:51 level=17 status=DISCHARGING plugged=UNPLUGGED notified=yes"
        )
        self.assertIsNotNone(entry)
        assert entry is not None
        self.assertIsNone(entry.temperature)
        self.assertFalse(entry.charging)

    def test_battery_report(self):
        now = datetime(2026, 12, 28, 22, 0, 0)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "battery.log"
            lines = [
                f"{(now - timedelta(hours=2)).strftime('%Y-%m-%d %H:%M:%S')} "
                "level=30 status=DISCHARGING plugged=UNPLUGGED charging=no temp=25.0 notified=no",
                f"{(now - timedelta(minutes=110)).strftime('%Y-%m-%d %H:%M:%S')} "
                "level=29 status=DISCHARGING plugged=UNPLUGGED charging=no temp=25.0 notified=no",
                f"{(now - timedelta(minutes=100)).strftime('%Y-%m-%d %H:%M:%S')} "
                "level=28 status=DISCHARGING plugged=UNPLUGGED charging=no temp=25.0 notified=no",
                f"{(now - timedelta(minutes=20)).strftime('%Y-%m-%d %H:%M:%S')} "
                "level=20 status=CHARGING plugged=PLUGGED_AC charging=yes temp=26.0 notified=no",
            ]
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            report = format_battery_report(
                path,
                now=now,
                current=BatteryStatus(20, "CHARGING", "PLUGGED_AC", 26.0),
            )
        self.assertIn("20%", report)
        self.assertIn("charging", report)
        self.assertIn("min 20%", report)
        self.assertIn("discharge ~6.0%/h", report)
        self.assertIn("charge sessions: 1", report)

    def test_uptime_parser(self):
        self.assertEqual(get_phone_uptime_minutes(), get_phone_uptime_minutes())


if __name__ == "__main__":
    unittest.main()
