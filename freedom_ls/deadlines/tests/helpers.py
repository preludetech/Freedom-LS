"""Course files written into a test directory, and the webhook events a run recorded."""

from __future__ import annotations

import uuid
from pathlib import Path

from django.apps import apps
from django.contrib.sites.models import Site
from django.db.models import QuerySet

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.models import Organisation

COURSE_UUID = "70000000-0000-0000-0000-000000000001"


def _uuid_for(name: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, name))


def write_course(root: Path) -> None:
    """Write the course file that the parts below sit in."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "course.md").write_text(
        f"---\ncontent_type: COURSE\ntitle: Moving Course\nslug: moving-course\nuuid: {COURSE_UUID}\n---\n"
    )


def write_part(root: Path, part: str, children: list[str] | None = None) -> Path:
    """Write a part directory; `children` are author paths relative to it, in order."""
    part_dir = root / part
    part_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        "---",
        "content_type: COURSE_PART",
        f"title: {part}",
        f"uuid: {_uuid_for(part)}",
    ]
    if children is not None:
        lines.append("children:")
        lines.extend(f"  - path: {child}" for child in children)
    (part_dir / "part.yaml").write_text("\n".join(lines) + "\n")
    return part_dir


def write_topic(part_dir: Path, name: str) -> Path:
    """Write a topic file with a stable uuid, so moving the file keeps its identity."""
    topic_file = part_dir / f"{name}.md"
    topic_file.write_text(
        f"---\ncontent_type: TOPIC\ntitle: {name}\nuuid: {_uuid_for(name)}\n---\n\nBody.\n"
    )
    return topic_file


def webhook_events() -> QuerySet:
    """Every recorded webhook event. Resolved by name because deadlines does not depend
    on the webhooks app at runtime, only on the event it fires."""
    model = apps.get_model("freedom_ls_webhooks", "WebhookEvent")
    events: QuerySet = model._base_manager.all()
    return events


def grant_object_role(
    user: User, target: Cohort | Organisation | Site, role: str
) -> None:
    """Give `user` `role` on a cohort, organisation or site, granted by a superuser."""
    assign_role(UserFactory(superuser=True), user, role, target)
