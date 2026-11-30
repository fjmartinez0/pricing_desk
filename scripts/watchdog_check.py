"""Watchdog (GitHub Actions): alert when a scheduled run on the Mac mini didn't happen (D57).

Runs start at 07:00 and 19:00 Toronto. A run counts as missed when GRACE has passed since its start and the
last finished run (data/meta.json, written by every run) is older than that start. This doesn't depend on
when the check itself runs: GitHub starts scheduled workflows late, sometimes by hours (23 Nov: the 22:00
check ran at 07:02, while the 07:00 run was still going, and a plain "no run in 8 hours" rule fired).

Usage: python3 scripts/watchdog_check.py [--dry-run]   (NTFY_TOPIC from the environment)
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Toronto")
RUN_HOURS = (7, 19)
GRACE = dt.timedelta(hours=3)       # a normal run takes about 1 hour; time limits stop a stuck one sooner (D57)
META = Path(__file__).resolve().parent.parent / "data" / "meta.json"


def missed_run(last: dt.datetime, now: dt.datetime) -> dt.datetime | None:
    """The latest scheduled start that should have finished by now and has no run after it, else None."""
    local = now.astimezone(TZ)
    for days in range(0, 3):
        day = (local - dt.timedelta(days=days)).date()
        for hour in sorted(RUN_HOURS, reverse=True):
            start = dt.datetime.combine(day, dt.time(hour), TZ)
            if start + GRACE <= now:
                return start if last < start else None
    return None


def main(argv: list[str]) -> int:
    meta = json.loads(META.read_text())
    if not meta.get("last_run_at"):
        print("no run yet; nothing to check")
        return 0
    last = dt.datetime.fromisoformat(meta["last_run_at"])
    now = dt.datetime.now(dt.timezone.utc)
    due = missed_run(last, now)
    print(f"last run {last}; now {now.astimezone(TZ):%a %d %b %H:%M}; missed: {due}")
    if due is None or "--dry-run" in argv:
        return 0
    msg = (f"The {due:%a %d %b %H:%M} run didn't happen (last run {last.astimezone(TZ):%a %d %b %H:%M}). "
           "On the Mac mini: launchctl list | grep pricing_desk. A number in the first column = a run is stuck "
           "(RUNBOOK); '-' = check power, login, network.")
    req = urllib.request.Request(f"https://ntfy.sh/{os.environ['NTFY_TOPIC']}", data=msg.encode(),
                                 headers={"Title": "Pricing Desk: Mac mini silent", "Priority": "high",
                                          "Tags": "warning"})
    urllib.request.urlopen(req, timeout=20)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
