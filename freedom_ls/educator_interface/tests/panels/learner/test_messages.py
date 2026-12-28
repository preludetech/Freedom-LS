"""The learner page's Messages tab: educator_interface/panels/learner/messages.py.

The educator's own conversation, the composer that posts back into the tab, and the
oversight dialog that opens a colleague's conversation read-only.
"""

from __future__ import annotations

import json
from typing import cast
from uuid import uuid4

import lxml.html
import pytest

from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.actions import audit_actions
from freedom_ls.audit_log.writer import subject_key
from freedom_ls.comms.factories import MessageFactory
from freedom_ls.comms.messaging import (
    SendResult,
    encode_cursor,
    inbox_for,
    unread_conversation_count,
)
from freedom_ls.comms.messaging_policy import MessagingRefusal
from freedom_ls.comms.models import Conversation
from freedom_ls.educator_interface.messaging import OwnConversation
from freedom_ls.educator_interface.panels.learner.messages import (
    ORGANISATION_ADMIN_LABEL,
    SITE_ADMIN_LABEL,
)
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _grant,
    _learner_page,
    _msg_conversation,
    _msg_educator,
    _msg_learner,
    _older_url,
    _open_conversation,
    _oversight_scene,
    _tab_url,
    _view_conversation_url,
    _viewed_entries,
    messages_section,
)
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
)
from freedom_ls.learner_management.models import Learner
from freedom_ls.organisations.factories import OrganisationFactory

# The learner page's Messages tab: the educator's own conversation with the
# learner, and the composer that posts back into the tab.


def _send_url(learner: Learner) -> str:
    return f"{_tab_url(learner)}/__panels/conversation/__actions/send"


def _tab_document(client: Client, learner: Learner) -> lxml.html.HtmlElement:
    return _get_document(client, _tab_url(learner))


@pytest.mark.django_db
@messages_section
class TestLearnerMessagesTab:
    def test_the_tab_is_in_the_learner_pages_tab_row(self, msg_client_for):
        organisation = OrganisationFactory()
        educator = _msg_educator(organisation)
        learner = _msg_learner(organisation)

        document = _learner_page(msg_client_for(educator), learner)

        assert document.xpath(f"//a[@href='{_tab_url(learner)}']")

    def test_the_tab_is_absent_and_its_url_404s_when_messaging_is_off(
        self, msg_client_for, settings
    ):
        settings.MESSAGING_ENABLED = False
        organisation = OrganisationFactory()
        educator = _msg_educator(organisation)
        learner = _msg_learner(organisation)
        client = msg_client_for(educator)

        document = _learner_page(client, learner)

        assert not document.xpath(f"//a[@href='{_tab_url(learner)}']")
        assert client.get(_tab_url(learner)).status_code == 404

    def test_it_shows_the_educators_own_conversation_and_not_a_colleagues(
        self, msg_client_for
    ):
        organisation = OrganisationFactory()
        educator = _msg_educator(organisation)
        colleague = _msg_educator(organisation)
        learner = _msg_learner(organisation)
        own = _msg_conversation(educator, learner.user)
        MessageFactory(conversation=own, sender=learner.user, body="for me")
        theirs = _msg_conversation(colleague, learner.user)
        MessageFactory(conversation=theirs, sender=learner.user, body="for them")

        document = _tab_document(msg_client_for(educator), learner)

        for section in document.xpath("//section[@data-panel='others']"):
            section.getparent().remove(section)
        text = document.text_content()
        assert "for me" in text
        assert "for them" not in text

    def test_a_nameless_learners_messages_name_them_by_address(self, msg_client_for):
        organisation = OrganisationFactory()
        educator = _msg_educator(organisation)
        learner = _msg_learner(
            organisation, first_name="", last_name="", email="zq@example.com"
        )
        conversation = _msg_conversation(educator, learner.user)
        message = MessageFactory(conversation=conversation, sender=learner.user)

        document = _tab_document(msg_client_for(educator), learner)

        (log,) = document.xpath("//*[@id='thread-log']")
        (entry,) = log.xpath(f"./li[@id='msg-{message.pk}']")
        assert learner.user.email in entry.text_content()
        assert learner.user.email in log.get("aria-label")

    def test_opening_the_tab_reads_the_thread_shown_without_a_header_of_its_own(
        self, msg_client_for
    ):
        """The panel's Messages title heads the conversation, so the thread
        adds no second header (avatar and name)."""
        organisation = OrganisationFactory()
        educator = _msg_educator(organisation)
        learner = _msg_learner(organisation)
        conversation = _msg_conversation(educator, learner.user)
        MessageFactory(conversation=conversation, sender=learner.user, body="hi")
        assert unread_conversation_count(educator) == 1

        document = _tab_document(msg_client_for(educator), learner)

        assert unread_conversation_count(educator) == 0
        (panel,) = document.xpath("//section[@data-panel='conversation']")
        (pane,) = panel.xpath(".//section[@x-data='conversationThread']")
        assert not pane.xpath(".//header")
        assert not pane.xpath(".//h1 | .//h2 | .//h3")

    def test_a_learner_with_no_conversation_shows_a_prompt_and_a_composer_posting_to_the_tab(
        self, msg_client_for
    ):
        organisation = OrganisationFactory()
        educator = _msg_educator(organisation)
        learner = _msg_learner(organisation)

        document = _tab_document(msg_client_for(educator), learner)

        (empty,) = document.xpath("//*[@data-testid='messages-empty']")
        assert "Ada Lovelace" in empty.text_content()
        composer = document.xpath("//form[@id='composer']")[0]
        assert composer.get("hx-post") == _send_url(learner)
        region_id = document.xpath("//section[@data-panel='conversation']")[0].get("id")
        assert composer.get("hx-target") == f"#{region_id}"
        assert composer.get("hx-swap") == "outerHTML"

    def test_an_educator_of_another_organisation_gets_404(self, msg_client_for):
        organisation = OrganisationFactory()
        learner = _msg_learner(organisation)
        outsider = _msg_educator(OrganisationFactory())

        response = msg_client_for(outsider).get(_tab_url(learner))

        assert response.status_code == 404

    def test_an_organisation_admin_sees_the_learners_educator_conversations_but_not_peers_or_their_own(
        self, msg_client_for
    ):
        organisation = OrganisationFactory()
        admin = _msg_educator(organisation)
        colleague = _msg_educator(organisation)
        peer = _msg_learner(organisation, first_name="Peer", last_name="Person")
        learner = _msg_learner(organisation)
        own = _msg_conversation(admin, learner.user)
        MessageFactory(conversation=own, sender=admin, body="my own words")
        theirs = _msg_conversation(colleague, learner.user)
        MessageFactory(conversation=theirs, sender=colleague, body="colleague words")
        among_peers = _msg_conversation(peer.user, learner.user)
        MessageFactory(conversation=among_peers, sender=peer.user, body="peer words")

        document = _tab_document(msg_client_for(admin), learner)

        (section,) = document.xpath("//section[@data-panel='others']")
        text = section.text_content()
        assert not section.xpath(".//*[@data-testid='other-conversations-empty']")
        assert colleague.display_name in text
        assert "colleague words" in text
        assert "my own words" not in text
        assert "peer words" not in text
        assert "Peer Person" not in text

    def test_a_site_admin_sees_the_list(self, msg_client_for, mock_site_context):
        organisation = OrganisationFactory()
        site_admin = cast(User, UserFactory(staff=True))
        _grant(site_admin, "site_admin", mock_site_context)
        colleague = _msg_educator(organisation)
        learner = _msg_learner(organisation)
        _msg_conversation(colleague, learner.user)

        document = _tab_document(msg_client_for(site_admin), learner)

        assert colleague.display_name in document.text_content()
        assert document.xpath("//section[@data-panel='others']//h2")

    @pytest.mark.parametrize("role", ["cohort_admin", "cohort_viewer"])
    def test_a_cohort_role_sees_no_list(self, msg_client_for, role):
        organisation = OrganisationFactory()
        cohort = CohortFactory(organisation=organisation)
        learner = _msg_learner(organisation)
        CohortMembershipFactory(cohort=cohort, learner=learner)
        educator = cast(User, UserFactory(staff=True))
        _grant(educator, role, cohort)
        colleague = _msg_educator(organisation)
        _msg_conversation(colleague, learner.user)

        document = _tab_document(msg_client_for(educator), learner)

        assert not document.xpath("//section[@data-panel='others']")
        assert not document.xpath("//*[@id='oversight-heading']")

    def test_a_deactivated_learner_shows_the_empty_state(self, msg_client_for):
        organisation = OrganisationFactory()
        admin = _msg_educator(organisation)
        learner = _msg_learner(organisation)
        _msg_conversation(_msg_educator(organisation), learner.user)
        learner.is_active = False
        learner.save()

        document = _tab_document(msg_client_for(admin), learner)

        assert document.xpath("//*[@data-testid='other-conversations-empty']")

    def test_the_list_renders_when_the_admins_own_area_is_hidden(
        self, msg_client_for, monkeypatch
    ):
        organisation = OrganisationFactory()
        admin = _msg_educator(organisation)
        colleague = _msg_educator(organisation)
        learner = _msg_learner(organisation)
        _msg_conversation(colleague, learner.user)
        monkeypatch.setattr(
            "freedom_ls.educator_interface.panels.learner.messages.own_conversation_with",
            lambda request, learner: OwnConversation(None, False),
        )

        document = _tab_document(msg_client_for(admin), learner)

        assert not document.xpath("//form[@id='composer']")
        assert colleague.display_name in document.text_content()

    def test_the_first_send_creates_the_conversation_and_rerenders_the_tab(
        self, msg_client_for
    ):
        organisation = OrganisationFactory()
        educator = _msg_educator(organisation)
        learner = _msg_learner(organisation)

        response = msg_client_for(educator).post(
            _send_url(learner),
            {"body": "Welcome aboard", "client_key": str(uuid4())},
            HTTP_HX_REQUEST="true",
        )

        assert response.status_code == 200
        assert "HX-Location" not in response
        assert json.loads(response["HX-Trigger"]) == {"conversationChanged": {}}
        conversation = inbox_for(educator).get()
        assert conversation.messages.get().body == "Welcome aboard"
        page = lxml.html.fromstring(response.content.decode())
        assert "Welcome aboard" in page.xpath("//*[@id='thread-log']")[0].text_content()

    def test_a_reply_into_an_existing_conversation_rerenders_the_tab(
        self, msg_client_for
    ):
        organisation = OrganisationFactory()
        educator = _msg_educator(organisation)
        learner = _msg_learner(organisation)
        conversation = _msg_conversation(educator, learner.user)

        response = msg_client_for(educator).post(
            _send_url(learner),
            {"body": "Second thoughts", "client_key": str(uuid4())},
            HTTP_HX_REQUEST="true",
        )

        assert response.status_code == 200
        assert "HX-Location" not in response
        assert json.loads(response["HX-Trigger"]) == {"conversationChanged": {}}
        assert conversation.messages.get().body == "Second thoughts"
        page = lxml.html.fromstring(response.content.decode())
        assert page.xpath("//*[@id='thread-log']")

    def test_a_refused_send_answers_422_with_the_draft_and_the_alert(
        self, msg_client_for, monkeypatch
    ):
        organisation = OrganisationFactory()
        educator = _msg_educator(organisation)
        learner = _msg_learner(organisation)
        monkeypatch.setattr(
            "freedom_ls.educator_interface.panels.learner.messages.send_message",
            lambda **kwargs: SendResult(refusal=MessagingRefusal.NO_RELATIONSHIP),
        )

        response = msg_client_for(educator).post(
            _send_url(learner),
            {"body": "Welcome aboard", "client_key": str(uuid4())},
            HTTP_HX_REQUEST="true",
        )

        assert response.status_code == 422
        page = lxml.html.fromstring(response.content.decode())
        assert page.xpath("//*[@role='alert'][not(@x-show)]")
        textarea = page.xpath("//textarea[@name='body']")[0]
        assert "Welcome aboard" in textarea.text_content()
        assert not inbox_for(educator).exists()

    def test_a_refused_send_to_a_nameless_learner_names_them_by_address(
        self, msg_client_for, monkeypatch
    ):
        organisation = OrganisationFactory()
        educator = _msg_educator(organisation)
        learner = _msg_learner(
            organisation, first_name="", last_name="", email="zq@example.com"
        )
        monkeypatch.setattr(
            "freedom_ls.educator_interface.panels.learner.messages.send_message",
            lambda **kwargs: SendResult(refusal=MessagingRefusal.NO_RELATIONSHIP),
        )

        response = msg_client_for(educator).post(
            _send_url(learner),
            {"body": "Welcome aboard", "client_key": str(uuid4())},
            HTTP_HX_REQUEST="true",
        )

        assert response.status_code == 422
        page = lxml.html.fromstring(response.content.decode())
        (alert,) = page.xpath("//*[@id='composer']//*[@role='alert'][not(@x-show)]")
        (label,) = page.xpath("//label[@for='message-body']")
        assert learner.user.email in alert.text_content()
        assert learner.user.email in label.text_content()

    def test_a_first_send_refused_after_starting_closed_keeps_the_draft_and_the_alert(
        self, msg_client_for, monkeypatch
    ):
        organisation = OrganisationFactory()
        educator = _msg_educator(organisation)
        learner = _msg_learner(organisation)
        monkeypatch.setattr(
            "freedom_ls.educator_interface.panels.learner.messages.own_conversation_with",
            lambda request, learner: OwnConversation(None, False),
        )
        monkeypatch.setattr(
            "freedom_ls.educator_interface.panels.learner.messages.send_message",
            lambda **kwargs: SendResult(refusal=MessagingRefusal.NO_RELATIONSHIP),
        )

        response = msg_client_for(educator).post(
            _send_url(learner),
            {"body": "Welcome aboard", "client_key": str(uuid4())},
            HTTP_HX_REQUEST="true",
        )

        assert response.status_code == 422
        page = lxml.html.fromstring(response.content.decode())
        assert page.xpath("//*[@role='alert'][not(@x-show)]")
        textarea = page.xpath("//textarea[@name='body']")[0]
        assert "Welcome aboard" in textarea.text_content()

    def test_a_post_with_messaging_off_is_denied_and_stores_nothing(
        self, msg_client_for, settings
    ):
        organisation = OrganisationFactory()
        educator = _msg_educator(organisation)
        learner = _msg_learner(organisation)
        settings.MESSAGING_ENABLED = False

        response = msg_client_for(educator).post(
            _send_url(learner),
            {"body": "Welcome aboard", "client_key": str(uuid4())},
            HTTP_HX_REQUEST="true",
        )

        assert response.status_code in {403, 404}
        assert not inbox_for(educator).exists()


def _read_markers(conversation: Conversation) -> list[str]:
    return sorted(str(p.last_read_at) for p in conversation.participants.all())


@pytest.mark.django_db
@messages_section
class TestOversight:
    @pytest.fixture
    def scene(self):
        return _oversight_scene()

    def test_an_organisation_admin_reads_the_thread_read_only_and_is_audited(
        self, msg_client_for, scene
    ):
        organisation, educator, learner, conversation = scene
        admin = _msg_educator(organisation)
        client = msg_client_for(admin)
        before = _read_markers(conversation)

        response = _open_conversation(client, learner, conversation.pk)

        assert response.status_code == 200
        page = lxml.html.fromstring(response.content.decode())
        text = " ".join(page.text_content().split())
        assert "oversight me" in text
        (log,) = page.xpath("//*[@role='log']")
        assert educator.display_name in log.get("aria-label")
        assert log.get("tabindex") == "0"
        assert not page.xpath("//*[@id='app-modal-title'] | //header")
        assert response.context["viewer_role_label"] == ORGANISATION_ADMIN_LABEL
        assert page.xpath("//*[@data-testid='thread-read-only-banner']")
        assert not page.xpath("//*[@id='composer']")
        assert _read_markers(conversation) == before
        (entry,) = _viewed_entries()
        assert entry.target_label == f"Conversation with {educator.display_name}"
        assert entry.actor == admin
        assert entry.organisation == organisation
        assert entry.target == conversation
        assert subject_key(learner) in entry.subjects
        history = _learner_page(client, learner, "history").text_content()
        assert audit_actions()["conversation.viewed"].label in history

    def test_a_nameless_learner_and_educator_are_both_named_by_address(
        self, msg_client_for, scene
    ):
        organisation, educator, learner, conversation = scene
        for user in (educator, learner.user):
            user.first_name = user.last_name = ""
            user.save(update_fields=["first_name", "last_name"])
        MessageFactory(conversation=conversation, sender=learner.user)

        response = _open_conversation(
            msg_client_for(_msg_educator(organisation)), learner, conversation.pk
        )

        page = lxml.html.fromstring(response.content.decode())
        (log,) = page.xpath("//*[@role='log']")
        text = log.text_content()
        assert educator.email in text
        assert learner.user.email in text

    def test_a_site_admin_is_named_as_one(
        self, msg_client_for, scene, mock_site_context
    ):
        _, _, learner, conversation = scene
        site_admin = cast(User, UserFactory(staff=True))
        _grant(site_admin, "site_admin", mock_site_context)

        response = _open_conversation(
            msg_client_for(site_admin), learner, conversation.pk
        )

        assert response.context["viewer_role_label"] == SITE_ADMIN_LABEL

    def test_a_second_open_writes_a_second_entry(self, msg_client_for, scene):
        organisation, _, learner, conversation = scene
        client = msg_client_for(_msg_educator(organisation))

        _open_conversation(client, learner, conversation.pk)
        _open_conversation(client, learner, conversation.pk)

        assert len(_viewed_entries()) == 2

    def test_a_plain_get_is_404_and_writes_nothing(self, msg_client_for, scene):
        organisation, _, learner, conversation = scene
        client = msg_client_for(_msg_educator(organisation))

        response = client.get(
            f"{_view_conversation_url(learner)}?conversation={conversation.pk}"
        )

        assert response.status_code == 404
        assert _viewed_entries() == []

    def test_a_conversation_outside_the_oversight_set_is_404(
        self, msg_client_for, scene
    ):
        organisation, _, learner, _ = scene
        client = msg_client_for(_msg_educator(organisation))
        peer = _msg_learner(organisation, first_name="Peer")
        peer_conversation = _msg_conversation(peer.user, learner.user)
        stranger = _msg_learner(OrganisationFactory())
        foreign = _msg_conversation(_msg_educator(stranger.organisation), stranger.user)

        for target in (peer_conversation.pk, foreign.pk, uuid4(), "not-a-uuid", ""):
            response = _open_conversation(client, learner, target)
            assert response.status_code == 404, target
        assert _viewed_entries() == []

    def test_the_viewers_own_conversation_is_404_and_writes_nothing(
        self, msg_client_for, scene
    ):
        _, educator, learner, conversation = scene
        client = msg_client_for(educator)

        opened = _open_conversation(client, learner, conversation.pk)
        older = client.get(
            _older_url(
                learner, conversation.pk, encode_cursor(conversation.messages.get())
            ),
            HTTP_HX_REQUEST="true",
        )

        assert opened.status_code == 404
        assert older.status_code == 404
        assert _viewed_entries() == []

    def test_a_cohort_admin_is_denied_and_nothing_is_written(
        self, msg_client_for, scene
    ):
        organisation, _, learner, conversation = scene
        cohort = CohortFactory(organisation=organisation)
        CohortMembershipFactory(cohort=cohort, learner=learner)
        cohort_admin = cast(User, UserFactory(staff=True))
        _grant(cohort_admin, "cohort_admin", cohort)

        response = _open_conversation(
            msg_client_for(cohort_admin), learner, conversation.pk
        )

        # The panel that holds the action is not shown to them, so its
        # address is a 404 like any other out-of-scope path.
        assert response.status_code == 404
        assert _viewed_entries() == []

    def test_the_action_is_denied_when_messaging_is_off(
        self, msg_client_for, scene, settings
    ):
        organisation, _, learner, conversation = scene
        client = msg_client_for(_msg_educator(organisation))
        settings.MESSAGING_ENABLED = False

        response = _open_conversation(client, learner, conversation.pk)

        assert response.status_code in (403, 404)
        assert _viewed_entries() == []

    def test_a_post_is_404(self, msg_client_for, scene):
        organisation, _, learner, conversation = scene
        client = msg_client_for(_msg_educator(organisation))

        response = client.post(
            _view_conversation_url(learner),
            {"conversation": str(conversation.pk)},
            HTTP_HX_REQUEST="true",
        )

        assert response.status_code == 404
        assert _viewed_entries() == []

    def test_each_row_is_a_closed_button_controlling_its_conversation_region(
        self, msg_client_for, scene
    ):
        organisation, _, learner, conversation = scene
        admin = _msg_educator(organisation)

        document = _tab_document(msg_client_for(admin), learner)

        (row,) = document.xpath("//section[@data-panel='others']//li")
        (button,) = row.xpath("./button")
        assert button.get("type") == "button"
        assert button.get("aria-expanded") == "false"
        (region,) = row.xpath(".//*[@id=$id]", id=button.get("aria-controls"))
        assert region.get("hx-get") == (
            f"{_view_conversation_url(learner)}?conversation={conversation.pk}"
        )
        assert region.get("hx-target") == "this"
        assert row.xpath(
            ".//*[@role='status']//*[@data-testid='other-conversation-error']"
        )

    def test_loading_the_tab_writes_no_entry(self, msg_client_for, scene):
        organisation, _, learner, _ = scene

        _tab_document(msg_client_for(_msg_educator(organisation)), learner)

        assert _viewed_entries() == []
