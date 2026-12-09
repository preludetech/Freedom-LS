import pytest
from lxml import html

from django.urls import reverse


@pytest.mark.django_db
@pytest.mark.parametrize(
    "url_name",
    ["admin:index", "admin:freedom_ls_reports_generatedreport_generate"],
)
def test_an_admin_page_loads_only_unfolds_htmx(staff_client, url_name):
    response = staff_client.get(reverse(url_name))

    htmx_scripts = html.fromstring(response.content).xpath(
        "//script[contains(@src, 'htmx')]/@src"
    )
    assert len(htmx_scripts) == 1
    assert htmx_scripts[0].endswith("unfold/js/htmx/htmx.js")
