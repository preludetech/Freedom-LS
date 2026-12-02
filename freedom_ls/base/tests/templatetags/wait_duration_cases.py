"""Seconds and the text the wait countdown shows for them.

Each number is joined to its unit with a no-break space so the wait line never wraps
between them.
"""

WAIT_DURATION_CASES: list[tuple[int, str]] = [
    (0, "0\u00a0s"),
    (45, "45\u00a0s"),
    (59, "59\u00a0s"),
    (60, "1\u00a0min\u00a00\u00a0s"),
    (845, "14\u00a0min\u00a05\u00a0s"),
    (3599, "59\u00a0min\u00a059\u00a0s"),
    (3600, "1\u00a0h\u00a00\u00a0min"),
    (8100, "2\u00a0h\u00a015\u00a0min"),
]
