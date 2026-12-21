"""Seconds and the clock text the retry wait shows for them."""

CLOCK_CASES: list[tuple[int, str]] = [
    (0, "0:00"),
    (45, "0:45"),
    (59, "0:59"),
    (60, "1:00"),
    (845, "14:05"),
    (3599, "59:59"),
    (3600, "1:00:00"),
    (8100, "2:15:00"),
]
