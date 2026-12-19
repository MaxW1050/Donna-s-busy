"""The live-floor poller must run whenever a chamber might be sitting: every day, 8 a.m. to midnight Eastern.

GitHub's schedule is in UTC, so a late evening in the US lands on the next UTC day. This reads the cron lines out of
the workflow file and checks every Eastern hour of every day of the week (Eastern standard time, UTC-5).
"""
import functools
import re
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "poll-live.yml"


def field(spec, lo, hi):
    """The set of numbers a cron field matches. Supports *, */N, a-b, a-b/N and comma lists."""
    out = set()
    for part in spec.split(","):
        rng, _, step = part.partition("/")
        step = int(step) if step else 1
        if rng == "*":
            a, b = lo, hi
        elif "-" in rng:
            a, b = map(int, rng.split("-"))
        else:
            a = b = int(rng)
        out.update(range(a, b + 1, step))
    return out


@functools.lru_cache(maxsize=None)  # read and parsed once, not on each of the few hundred checks
def schedules():
    lines = re.findall(r'-\s*cron:\s*"([^"]+)"', WORKFLOW.read_text())
    return [(field(m, 0, 59), field(h, 0, 23), field(dw, 0, 6)) for m, h, _dom, _mon, dw in (l.split() for l in lines)]


def minutes_per_hour(eastern_day, eastern_hour):
    """How many runs fall in this Eastern hour (day 0 = Sunday)."""
    utc_hour = (eastern_hour + 5) % 24
    utc_day = (eastern_day + (1 if eastern_hour + 5 >= 24 else 0)) % 7
    return sum(len(mins) for mins, hours, days in schedules() if utc_hour in hours and utc_day in days)


class ScheduleTests(unittest.TestCase):
    def test_every_eastern_hour_from_8am_to_midnight_is_covered_every_day(self):
        gaps = [(d, h) for d in range(7) for h in range(8, 24) if minutes_per_hour(d, h) == 0]
        names = "Sun Mon Tue Wed Thu Fri Sat".split()
        self.assertEqual(gaps, [], "not polled at: " + ", ".join("%s %d:00 ET" % (names[d], h) for d, h in gaps))

    def test_weekdays_every_5_minutes_weekends_every_15(self):
        for d in range(7):
            expected = 4 if d in (0, 6) else 12
            for h in range(8, 24):
                self.assertEqual(minutes_per_hour(d, h), expected, "day %d hour %d" % (d, h))

    def test_no_polling_overnight(self):
        # 1 a.m. to 7 a.m. Eastern: nothing sits, and each run costs Actions minutes
        for d in range(7):
            for h in range(1, 8):
                self.assertEqual(minutes_per_hour(d, h), 0, "day %d hour %d" % (d, h))


if __name__ == "__main__":
    unittest.main()
