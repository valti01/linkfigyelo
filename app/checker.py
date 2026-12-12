import time
from dataclasses import dataclass
from enum import Enum

import httpx


class Action(Enum):
    NONE = "none"
    OPEN_INCIDENT = "open"
    CLOSE_INCIDENT = "close"


@dataclass(frozen=True)
class CheckResult:
    ok: bool
    status_code: int | None
    latency_ms: int
    error: str | None


@dataclass(frozen=True)
class Transition:
    status: str
    consecutive_failures: int
    action: Action


def evaluate(status: str, consecutive_failures: int, ok: bool, threshold: int) -> Transition:
    """Decides the new target state after one check.

    A target goes down only after `threshold` failures in a row, so a single
    timeout does not open an incident. One successful check brings it back up.
    """
    if ok:
        action = Action.CLOSE_INCIDENT if status == "down" else Action.NONE
        return Transition("up", 0, action)

    failures = consecutive_failures + 1
    if failures >= threshold and status != "down":
        return Transition("down", failures, Action.OPEN_INCIDENT)
    return Transition(status, failures, Action.NONE)


def check_url(client: httpx.Client, url: str) -> CheckResult:
    start = time.perf_counter()
    try:
        resp = client.get(url, follow_redirects=True)
        latency = int((time.perf_counter() - start) * 1000)
        ok = resp.status_code < 400
        return CheckResult(ok, resp.status_code, latency, None if ok else f"HTTP {resp.status_code}")
    except httpx.HTTPError as exc:
        latency = int((time.perf_counter() - start) * 1000)
        return CheckResult(False, None, latency, type(exc).__name__)
