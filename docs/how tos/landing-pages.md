# Landing pages in a concrete project

A landing page is a public marketing page that turns advert or referral traffic into learners: one page per advert, audience or course, with a headline that continues what the link said and a single primary action.

Landing pages are developer-authored templates in your project. FLS has no page model, admin editing or CMS for them. FLS supplies the head blocks in `_base.html`, the deferred-login CTA flow and small cotton components; your project owns routing, templates, copy, metadata values, sitemap entries and images.

`<c-page>`, `<c-button>`, `<c-callout>`, `<c-chip>` and `<c-media-card>` cover the small pieces. `<c-callout>` takes `tone`, not `level`. FLS has no hero, feature-grid, testimonial, FAQ or CTA-band component; build those in your own app.

## Head metadata blocks

The blocks and their defaults are in `freedom_ls/base/templates/_base.html`. Every block has a working default. On a landing page always override `head_title`, `meta_description` and `og_title` (the headline shown in Slack or WhatsApp).

- `meta_description` is also a context variable, and `og_description` falls back to it, so a view that sets it sets both.
- Set `meta_robots` to `noindex` for a page reachable by direct link but not ranked.
- The canonical URL drops the query string, so `utm_*` variants collapse onto one URL.
- Leave `head_seo` alone: overriding it removes the canonical link, robots tag and social tags together.
- `og_image` takes the whole `<meta>` tag with an absolute URL, because the crawler has no page to resolve a relative one against. Set `twitter_card` to `summary_large_image` with it.

```django
{% block og_image %}
    {% static 'landing/python-og.jpg' as og_path %}
    <meta property="og:image" content="{{ request.scheme }}://{{ request.get_host }}{{ og_path }}" />
{% endblock og_image %}
```

A static image is served exactly as committed: FLS re-encodes only `content_engine.File` uploads. Optimise it before committing.

## Styling

Add your app's template directory to the `@source` globs, or the page renders unstyled: see [build pitfalls](./theme-fls.md#build-pitfalls).

## The header competes with your CTA

`_base.html` includes `partials/header_bar.html`, which shows an anonymous visitor login and signup buttons. That suits the catalogue, not a page with one action. Keep a header, because a visitor who cannot confirm the organisation is real leaves; override `{% block header %}` with logo and name only:

```django
{% block header %}
    <header class="header">
        <a href="/" class="flex items-center gap-3 no-underline">
            {% if header_logo_static_path %}
                <img src="{% static header_logo_static_path %}" alt="{{ header_title }}" class="h-8 w-auto" />
            {% endif %}
            <span class="text-xl font-bold text-on-header">{{ header_title }}</span>
        </a>
    </header>
{% endblock header %}
```

The `site_config` context processor supplies both variables on every page.

## CTAs

All three work for an anonymous visitor:

| Action | CTA | Anonymous visitor |
|---|---|---|
| Sign up for the platform | link to allauth's `account_signup` | signs up |
| Apply to a course | link to `course_applications:apply` | gives their details and applies; the account comes from the emailed claim link (application-gated courses only) |
| Register interest in a coming-soon course | link to `learner_interface:course_detail`, whose button posts to `course_interest:express_interest` over htmx | is sent to signup or login, and the interest is recorded on return |

For your own action that needs an account, link at a `@login_required` view and let Django build `?next=`. From an htmx request, call `redirect_to_auth` in `freedom_ls/accounts/utils.py`, so the browser navigates instead of swapping a login form into your button.

- **Keep campaign data out of `next`.** `next` is where the visitor goes after login and nothing else; widening it widens the open-redirect risk.
- **Make every CTA a server-rendered link or form.** Visitors arrive cold from an advert or crawler, so the one action cannot depend on JavaScript.
- **Say what is behind the button.** `ACCOUNT_EMAIL_VERIFICATION = "mandatory"` means signing up ends with an emailed link, and applying means filling in a form.

## Indexing and the sitemap

`meta_robots` and sitemap membership are one decision. Drive both from one registry or config, so a `noindex` page is never listed in your sitemap.

Copy the pattern in `config/sitemaps.py`: `Sitemap` subclasses live in the composition root, which may depend on any app, and the Sites framework supplies the domain per request. For a page scoped to one tenant, resolve the site with `get_cached_site(request)` from `freedom_ls/site_aware_models/models.py`, which keeps it out of other tenants' sitemaps.

## Copy

Use the `brand-guidelines` skill for tone and `fls-dev:domain-glossary` before inventing a word. Urgency must be real and dated ("applications close 20 October"): fake countdowns and stale "3 spots left" banners are deceptive practice.
