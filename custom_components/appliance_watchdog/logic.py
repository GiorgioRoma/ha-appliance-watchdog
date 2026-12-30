"""Pure decision rules for outlet recovery."""
from dataclasses import dataclass

RETRY_SECONDS = 60
VERIFY_SECONDS = 20 * 60


@dataclass
class Memory:
    restore_at: float = 0
    retry_at: float = 0
    verify_until: float = 0
    on_attempts: int = 0
    cycles: int = 0
    paused: bool = False


def decide(memory, *, now, outlet, low_for, off_for, mode, maintenance,
           off_seconds, low_seconds, limit):
    if memory.restore_at:
        if now < memory.restore_at:
            return "waiting_to_restore"
        if outlet == "on":
            return "outlet_restored"
        if outlet != "off":
            return "outlet_unavailable"
        if now < memory.retry_at:
            return "waiting_to_retry"
        return "restore_failed" if memory.on_attempts >= limit else "turn_on"

    if outlet not in ("on", "off"):
        return "outlet_unavailable"
    if maintenance:
        return "maintenance"
    if mode == "observe":
        return "observing"
    if outlet == "off":
        return "schedule_restore" if off_for >= off_seconds else "outlet_off"
    if memory.verify_until:
        return "verifying"
    if mode == "cycle" and low_for >= low_seconds:
        return "turn_off" if memory.cycles < limit else "cycle_limit"
    return "monitoring"
