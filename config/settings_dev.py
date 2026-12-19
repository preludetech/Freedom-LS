import hashlib
import os
import sys
from collections.abc import Mapping
from pathlib import Path

from freedom_ls.base.git_utils import branch_to_db_name, get_current_branch
from freedom_ls.icons.mappings import HEROICONS_MAPPING, ICON_SETS

from .settings_base import *  # noqa: F403

ADMONITION_TYPES = {
    **ADMONITION_TYPES,  # noqa: F405
    "regulation": {
        "label": "Regulation",
        "icon": "scale",
        "icon_fallback": "heroicons:scale",
        "color": "warning",
    },
}

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = "django-insecure-j7(y+5*bk359kji$691f-gpevyhm*id37y_)7me%scmurdd&pv"  # noqa: S105

TESTING = "test" in sys.argv or "PYTEST_VERSION" in os.environ

# The suite posts short passwords through signup and reset forms; tests that check
# validation opt in with override_settings.
if TESTING:
    AUTH_PASSWORD_VALIDATORS = []


INTERNAL_IPS = [
    # ...
    "127.0.0.1",
    # ...
]

if not TESTING:
    INSTALLED_APPS = [
        *INSTALLED_APPS,  # noqa: F405
        "debug_toolbar",
        "django_browser_reload",
    ]
    MIDDLEWARE = [
        "debug_toolbar.middleware.DebugToolbarMiddleware",
        *MIDDLEWARE,  # noqa: F405
    ]
    # The Templates panel keeps a copy of the context of every template it
    # sees. A page that renders thousands of partials, such as the course
    # outline of a long course, then runs the dev server out of memory. The
    # first two entries are the toolbar's own defaults, which this replaces.
    DEBUG_TOOLBAR_CONFIG = {
        "DISABLE_PANELS": {
            "debug_toolbar.panels.profiling.ProfilingPanel",
            "debug_toolbar.panels.redirects.RedirectsPanel",
            "debug_toolbar.panels.templates.TemplatesPanel",
        },
    }

# django_browser_reload is excluded above during TESTING: its /__reload__/events/
# view is an infinite StreamingHttpResponse (a server-sent-events ping loop) that
# never returns, so the request that opens it never fires request_finished and
# never releases its database connection. BrowserReloadMiddleware is what gets a
# real browser to open that connection -- it injects the reconnecting
# client-side script into every HTML response, and a Playwright test's browser
# does that on every page it visits. Left running, that connection can outlive
# the pytest session's own database teardown and make DROP DATABASE fail with
# "being accessed by other users".

INSTALLED_APPS = [
    *INSTALLED_APPS,
    # "django_watchfiles",
    "freedom_ls.qa_helpers",
    "freedom_ls.dev_tools",
]

# Django's own test environment forces settings.DEBUG to False for the
# duration of the suite, regardless of the True set above, so dev_tools'
# commands need this to stay runnable under pytest.
DEV_TOOLS_ENABLED = True

NOTIFICATIONS_ENABLED = True
MESSAGING_ENABLED = True

_template_options = TEMPLATES[0]["OPTIONS"]  # noqa: F405
_context_processors: list[str] = _template_options["context_processors"]  # type: ignore[index]
_context_processors.append("freedom_ls.base.context_processors.debug_branch_info")


####
# ALLAUTH

ACCOUNT_RATE_LIMITS = False
HEADLESS_SERVE_SPECIFICATION = True


###
# EMAIL
# Development email is captured by Mailpit (see dev_db/docker-compose.yaml).
# Browse the inbox at http://localhost:8025

# Dev uses the same queueing backend as production. Dev's TASKS is ImmediateBackend, so
# the task runs inline and Mailpit still receives the mail within the request, while
# manual QA exercises the serialise/rebuild round-trip production depends on.
EMAIL_BACKEND = "freedom_ls.mail.backends.QueuedEmailBackend"
EMAIL_UPSTREAM_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = "localhost"
EMAIL_PORT = 1025


#####
# DATABASE

# Every project on the shared dev server prefixes its database names, so two projects'
# checkouts of the same branch (both on main, say) never share a database. The fls-dev
# dev_db_init.sh and dev_db_delete.sh scripts read the same prefix from DB_PREFIX.
DB_PREFIX = "fls"


def is_mutmut_run(*, environ: Mapping[str, str], base_dir: Path) -> bool:
    # mutmut sets MUTANT_UNDER_TEST in every test run it starts, and runs the tests from a copy
    # of the project in mutants/. The variable alone is not enough: someone can export it in
    # the checkout itself to reproduce one mutant.
    return "MUTANT_UNDER_TEST" in environ and base_dir.name == "mutants"


# A mutmut run reads the branch from the checkout that holds mutants/.
_under_mutmut = is_mutmut_run(environ=os.environ, base_dir=BASE_DIR)  # noqa: F405
_branch = get_current_branch(
    base_dir=BASE_DIR.parent if _under_mutmut else BASE_DIR  # noqa: F405
)
# DEV_DB_NAME points a run at its own database, away from the branch database another
# checkout may share.
_db_name = os.environ.get("DEV_DB_NAME") or (
    branch_to_db_name(f"{DB_PREFIX}_{_branch}") if _branch else f"db_{DB_PREFIX}"
)


def build_test_db_name(*, db_name: str, under_mutmut: bool) -> str:
    # A mutation run lasts hours, so it gets a test database that an ordinary pytest run on
    # the same branch never creates or drops.
    name = f"test_{db_name}"
    if not under_mutmut:
        return name
    suffix = "_mutmut"
    if len(name) + len(suffix) <= 63:
        return f"{name}{suffix}"
    # The suffix would push the name past PostgreSQL's 63 characters. The cut name ends in a
    # hash of the whole name, so two names that share a prefix still get distinct databases.
    # dev_db_delete.sh mirrors this.
    digest = hashlib.sha256(name.encode()).hexdigest()[:8]
    return f"{name[: 63 - len(suffix) - 9]}_{digest}{suffix}"


def build_application_name(
    *, testing: bool, argv: list[str], worker: str | None, db_name: str
) -> str:
    if testing:
        kind = "pytest"
    elif len(argv) > 1 and Path(argv[0]).name == "manage.py":
        kind = argv[1]
    else:
        kind = "django"
    return f"{kind}:{worker or '-'}:{db_name}"[:63]


# The branch-derived part goes last so truncation to Postgres's 63-character limit
# only ever cuts that, never the kind or worker.
_application_name = build_application_name(
    testing=TESTING,
    argv=sys.argv,
    worker=os.environ.get("PYTEST_XDIST_WORKER"),
    db_name=_db_name,
)

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "USER": "fls_dev",
        "NAME": _db_name,
        "PASSWORD": "password",  # pragma: allowlist secret
        "HOST": "127.0.0.1",
        "PORT": "6543",
        "TEST": {
            "NAME": build_test_db_name(db_name=_db_name, under_mutmut=_under_mutmut),
            "TEMPLATE": "template0",
        },
        "OPTIONS": {"application_name": _application_name},
    },
}

# Give each worktree a unique session cookie so branches don't invalidate each other's sessions
SESSION_COOKIE_NAME = f"sessionid_{_db_name}"


if not TESTING:
    MIDDLEWARE = [
        *MIDDLEWARE,
        "django_browser_reload.middleware.BrowserReloadMiddleware",
    ]


#####
# ROLE-BASED PERMISSIONS

FREEDOMLS_PERMISSIONS_MODULES = {
    "DemoDev": "config.role_based_permissions.demodev",
}

FORCE_SITE_NAME = os.environ.get("FORCE_SITE_NAME", "DemoDev")

# Development only: lets a dev server on any port reach the FORCE_SITE_NAME
# Site through Django's own host lookup (admin, allauth). System check
# freedom_ls_site_aware_models.E001 refuses it when DEBUG is False.
MIDDLEWARE.insert(
    MIDDLEWARE.index("freedom_ls.site_aware_models.middleware.CurrentSiteMiddleware"),
    "freedom_ls.site_aware_models.middleware.ForcedSiteHostMiddleware",
)


REQUIRE_TERMS_ACCEPTANCE = True

HEADER_LOGO_STATIC_PATH = "images/first_class_logo.png"
HEADER_LOGO_ON_DARK_STATIC_PATH = "images/first_class_logo_on_dark.png"
FAVICON_STATIC_PATH = "images/first_class_logo.png"
HEADER_TITLE = "FirstClass"
HEADER_TITLE_STYLE = "font-style: italic;"


OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE = False
OVERRIDE_COURSE_ACCESS_TO_FREE = False

# Exercises every host route of the icons app on the dev server and in pytest.
# Each name has a glyph in every shipped set, and the override comes from the active set,
# so the icons checks pass whichever set SEMANTIC_ICONS_SET names above this block.
SEMANTIC_ICONS_NAMES = {
    "dev_demo_badge": {
        set_name: icon_set.mapping["achievement"]
        for set_name, icon_set in ICON_SETS.items()
    },
    "dev_demo_marker": {
        set_name: icon_set.mapping["notifications"]
        for set_name, icon_set in ICON_SETS.items()
    },
}
SEMANTIC_ICONS_SVG = {"dev_demo_badge": "icons/dev_demo_badge.svg"}
# The dev-demo set is not a shipped set; it holds the heroicons glyphs.
_ACTIVE_ICON_MAPPING = ICON_SETS.get(
    SEMANTIC_ICONS_SET,  # noqa: F405
    ICON_SETS["heroicons"],
).mapping
SEMANTIC_ICONS_OVERRIDES = {"dev_demo_marker": _ACTIVE_ICON_MAPPING["reference"]}
SEMANTIC_ICONS_SETS = {
    "dev-demo": {
        "data": "icons/dev_demo_set.json",
        "mapping": {**HEROICONS_MAPPING, "dev_demo_marker": "bell"},
    },
}
