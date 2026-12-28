import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from phonebot.battery import (
    BatteryState,
    BatteryStatus,
    evaluate_battery,
    load_state,
    save_state,
)


def discharging(level: int) -> BatteryStatus:
    return BatteryStatus(percentage=level, status="DISCHARGING", plugged="UNPLUGGED")


def charging(level: int) -> BatteryStatus:
    return BatteryStatus(percentage=level, status="CHARGING", plugged="PLUGGED_AC")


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


if __name__ == "__main__":
    unittest.main()
