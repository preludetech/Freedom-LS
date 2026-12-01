"""Seconds and the text the wait countdown shows for them."""

WAIT_DURATION_CASES: list[tuple[int, str]] = [
    (0, "0 s"),
    (45, "45 s"),
    (59, "59 s"),
    (60, "1 min 0 s"),
    (845, "14 min 5 s"),
    (3599, "59 min 59 s"),
    (3600, "1 h 0 min"),
    (8100, "2 h 15 min"),
]
