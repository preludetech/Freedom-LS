"""Count the queries a test captured by the table each one reads."""

from __future__ import annotations

from django.test.utils import CaptureQueriesContext

SITE_GRANT_TABLE = "freedom_ls_role_based_permissions_siteroleassignment"
OBJECT_GRANT_TABLE = "freedom_ls_role_based_permissions_objectroleassignment"


def queries_reading(table: str, captured: CaptureQueriesContext) -> int:
    """How many captured queries read `table` as their first FROM.

    A grant table also appears nested inside other queries' EXISTS
    subqueries; only a query that reads it first is a grant load.
    """
    return sum(
        1
        for query in captured.captured_queries
        if query["sql"].partition(" FROM ")[2].startswith(f'"{table}"')
    )
