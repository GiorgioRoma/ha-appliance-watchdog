"""Regression tests for the outlet recovery decisions."""
import unittest

from logic import Memory, decide


class RecoveryTests(unittest.TestCase):
    def decision(self, memory=None, **changes):
        settings = dict(now=1000, outlet="on", low_for=3000, off_for=300,
                        mode="cycle", maintenance=False, off_seconds=300,
                        low_seconds=3000, limit=2)
        return decide(memory or Memory(), **(settings | changes))

    def test_observation_never_initiates_a_command(self):
        for outlet in ("on", "off"):
            self.assertEqual(self.decision(mode="observe", outlet=outlet), "observing")

    def test_independent_restore_budget_after_last_cycle(self):
        memory = Memory(restore_at=1000, cycles=2)
        self.assertEqual(self.decision(memory, outlet="off"), "turn_on")

    def test_recovery_survives_mode_changes_until_outlet_on(self):
        memory = Memory(restore_at=1000)
        self.assertEqual(self.decision(memory, outlet="off", mode="observe",
                                       maintenance=True), "turn_on")

    def test_waits_until_minimum_off_time(self):
        memory = Memory(restore_at=1001)
        self.assertEqual(self.decision(memory, outlet="off"), "waiting_to_restore")

    def test_unavailable_outlet_uses_no_attempt(self):
        memory = Memory(restore_at=1000)
        self.assertEqual(self.decision(memory, outlet="unavailable"), "outlet_unavailable")
        self.assertEqual(self.decision(memory, outlet="off"), "turn_on")

    def test_last_attempt_has_time_to_take_effect(self):
        memory = Memory(restore_at=1000, retry_at=1060, on_attempts=2)
        self.assertEqual(self.decision(memory, outlet="off"), "waiting_to_retry")
        self.assertEqual(self.decision(memory, outlet="on"), "outlet_restored")
        self.assertEqual(self.decision(memory, now=1060, outlet="off"), "restore_failed")

    def test_verification_prevents_new_cycle(self):
        self.assertEqual(self.decision(Memory(verify_until=1100)), "verifying")

    def test_restore_only_never_cycles(self):
        self.assertEqual(self.decision(mode="restore"), "monitoring")
        self.assertEqual(self.decision(mode="restore", outlet="off"), "schedule_restore")
