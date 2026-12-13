#!/bin/sh
# Creates per-branch dev and test databases in the shared PostgreSQL container,
# owned by the non-superuser fls_dev role (created here if it doesn't exist yet).
# Idempotent: skips creation if a database or the role already exists.
# Assumes the docker container from dev_db/ is already running on port 6543.
#
# DB_PREFIX, exported by the project's wrapper, names the project: the database is
# db_<sanitized DB_PREFIX + "_" + branch>, as config/settings_dev.py builds it.
# NOTE: The branch-to-db-name sanitization here mirrors
# freedom_ls.base.git_utils.branch_to_db_name — keep them in sync.

set -e

if [ -z "${DB_PREFIX:-}" ]; then
    echo "DB_PREFIX is not set. Run this through the project's .claude/fls-dev/scripts wrapper, which exports it." >&2
    exit 1
fi

psql_cmd() {
    PGPASSWORD=password psql -h 127.0.0.1 -p 6543 -U pguser -d postgres "$@"
}

# Role first: the databases below are owned by it.
psql_cmd -v ON_ERROR_STOP=1 -f - <<'SQL'
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'fls_dev') THEN
        CREATE ROLE fls_dev LOGIN PASSWORD 'password' CREATEDB;
    END IF;
END
$$;
SQL

# The timeout sits on the role, not on individual databases, so pguser's own
# admin sessions are never cut off. No other timeout is set: statement or lock
# timeouts would abort slow migrations or a developer's open shell.
psql_cmd -c "ALTER ROLE fls_dev SET idle_in_transaction_session_timeout = '15min';"

ensure_db() {
    if psql_cmd -tc "SELECT 1 FROM pg_database WHERE datname = '$1'" | grep -q 1; then
        psql_cmd -c "ALTER DATABASE $1 OWNER TO fls_dev;"
    else
        psql_cmd -c "CREATE DATABASE $1 OWNER fls_dev;"
    fi
}

# A sanitized name over 50 characters becomes its first 41 characters, an
# underscore and 8 hex characters of its SHA-256, so long branches that share a
# prefix still get distinct databases.
sanitize_db_name() {
    SANITIZED=$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9]/_/g')
    if [ "${#SANITIZED}" -gt 50 ]; then
        if command -v sha256sum >/dev/null 2>&1; then
            DIGEST=$(printf '%s' "$SANITIZED" | sha256sum | cut -c1-8)
        else
            DIGEST=$(printf '%s' "$SANITIZED" | shasum -a 256 | cut -c1-8)
        fi
        SANITIZED="$(printf '%s' "$SANITIZED" | cut -c1-41)_${DIGEST}"
    fi
    printf '%s' "$SANITIZED"
}

# Detect branch and sanitize
BRANCH=$(git branch --show-current 2>/dev/null || true)
if [ -z "$BRANCH" ]; then
    DB_NAME="db_${DB_PREFIX}"
else
    DB_NAME="db_$(sanitize_db_name "${DB_PREFIX}_${BRANCH}")"
fi
TEST_DB_NAME="test_${DB_NAME}"

echo "Branch: ${BRANCH:-<none>} -> DB: ${DB_NAME}"

ensure_db "$DB_NAME"
ensure_db "$TEST_DB_NAME"

# Record which repo and worktree own this database, so stale_dbs can later
# tell a leftover per-branch database apart from a live one, and from another
# project's database sharing the same naming convention. The `db_<prefix>` fallback
# is shared by any worktree with no branch checked out, so it is never stamped.
if [ -n "$BRANCH" ]; then
    REPO=$(git rev-parse --path-format=absolute --git-common-dir)
    WORKTREE=$(git rev-parse --show-toplevel)
    STAMP=$(printf '{"repo": "%s", "worktree": "%s"}' "$REPO" "$WORKTREE" | sed "s/'/''/g")
    psql_cmd -c "COMMENT ON DATABASE ${DB_NAME} IS '${STAMP}';"
fi

echo "Databases ready: ${DB_NAME}, ${TEST_DB_NAME}"
