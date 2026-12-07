# Idea: a `social-icon` cotton component

## What

A shared cotton component, `<c-social-icon platform="..." />`, that draws one social platform's
logo as an inline SVG. It covers LinkedIn, X, Instagram, Facebook, TikTok, YouTube and Mastodon,
with a plain link glyph for any other name. It sizes itself at `1em` and fills with
`currentColor`, so it takes the font size and colour of the link around it, hover state included.
It is `aria-hidden`; the link that wraps it carries the accessible name.

Where it lives is a spec-time decision: `base`'s cotton components, or the `icons` app. `icons`
is the semantic-icon layer, which maps names to an icon set, and brand logos are not semantic
icons, so `base` is the likely home.

## Why

Every concrete project with a social row in its footer or header needs brand logos. FLS's icon
sets hold semantic icons, not brand marks. Today each project inlines its own SVGs. The component
holds no brand, URL or data, only the glyphs keyed by platform name, so any project can use it
with its own list of links. It is easy to test: render each platform and check for the SVG and its
attributes.

The glyphs come from Phosphor (`@iconify-json/ph`), MIT-licensed. The licence notice goes with
them.

## Reference implementation

First-Class-LMS (`/home/sheena/workspace/first_class/First-Class-LMS.git/main`):

- `templates/cotton/social-icon.html`

Its comment names the project's marketing site and its `SOCIALS` setting in
`config/context.py`; reword that on the way into FLS. The project would delete its copy once FLS
ships the component and keep its own `SOCIALS` list.
