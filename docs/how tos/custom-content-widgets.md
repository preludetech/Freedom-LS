# Custom content widgets in a concrete project

A content widget is a cotton component that authors write straight into Markdown, such as `<c-youtube video_id="...">`. A concrete project adds its own without touching FLS. `render_markdown` in `freedom_ls/markdown_rendering/markdown_utils.py` sanitises before cotton runs, so a tag or attribute missing from `MARKDOWN_ALLOWED_TAGS` is removed with no error.

## 1. Write the component

Put the template in a `templates/cotton/` directory that Django searches (any app, or a theme). The filename is the tag name without `c-`.

`your_project/course_extras/templates/cotton/worked-example.html`:

```django
<c-vars markdown="" title="Worked example" difficulty="" />

{% load content_tags %}

<section class="my-6 rounded-lg border border-border p-4">
    <h3 class="font-semibold text-on-surface">
        {{ title }}
        {% if difficulty %}<span class="text-muted text-sm">({{ difficulty }})</span>{% endif %}
    </h3>
    <div class="mt-3 space-y-4">
        {% markdown_body slot markdown %}
    </div>
</section>
```

For a Markdown body, declare `markdown=""` in `c-vars`, emit the slot with `{% markdown_body slot markdown %}` and add the tag to `MARKDOWN_BODY_TAGS` (step 2). `render_markdown` converts those bodies in its one pass; under an unmarked parent such as a raw `<div>`, `markdown_body` converts it instead. `{% markdown slot %}` would sanitise a second time and strip the interactive markup of FLS widgets nested in the body.

A file with an FLS widget's name, found before FLS's, replaces it everywhere, FLS's own templates included. That is how you restyle one ([theming](./theme-fls.md)). Otherwise check `freedom_ls/content_engine/templates/cotton/` and `freedom_ls/base/templates/cotton/` before naming yours.

## 2. Add it to the allowlist

The setting replaces rather than adds: FLS's default in `freedom_ls/markdown_rendering/config.py` is empty, so keep every FLS entry your settings file copied from `config/settings_base.py`, or those widgets vanish from rendered content.

```python
from freedom_ls.markdown_rendering.config import MarkdownRenderingConfig

MARKDOWN_ALLOWED_TAGS = {
    # ... every FLS widget entry ...
    "c-worked-example": {"title", "difficulty"},
}

MARKDOWN_BODY_TAGS = (
    *MarkdownRenderingConfig.declared_settings["MARKDOWN_BODY_TAGS"].default,
    "c-worked-example",
)
```

List every attribute the template reads; an unlisted one never reaches it. When an FLS upgrade note lists `MARKDOWN_ALLOWED_TAGS` under `changed_settings`, copy the new entries across, or the new attribute is stripped and the widget renders its default.

## 3. Make Tailwind scan your templates

Add an `@source` glob for your app and rebuild: see [build pitfalls](./theme-fls.md#build-pitfalls).

## 4. Use it in content

```markdown
<c-worked-example title="Splitting the bill" difficulty="harder">

Four people share a R480 bill and one of them pays an extra R60 tip. How much does each person pay?

</c-worked-example>
```

Put the tags on their own lines with blank lines around the body. `content_save` does not check widgets or attributes, so a typo shows only on the rendered page.

## 5. Tell authors

The `fls-content` Claude plugin reads one declaration per widget from the content repo, at `.claude/fls-content/widgets/c-<name>.md`. The format and rules are in [custom-widgets.md](../../claude_plugins/fls-content/skills/widget-reference/resources/custom-widgets.md).

## What a widget can rely on

- Attribute values arrive as strings: `open="false"` is truthy, so compare against a value.
- `content_instance` is in the context when a content model's `rendered_content` renders, and file widgets resolve relative paths with `src|get_file_by_path:content_instance`.
- Form question text and legal documents go through the same pipeline without `content_instance`, where `get_file_by_path` raises. Guard with `{% if content_instance %}`.
- Content and form questions render with `request` set to `None`: no user, session or per-learner state. A widget that needs the learner needs a view and htmx.

## Treat attributes as untrusted

Authors write the values and nh3 passes an allowlisted attribute through unchanged. Autoescaping covers text, so never apply `|safe` or `{% autoescape off %}` to one. Pass any value that ends up in `href`, `src` or `cite` through the `safe_url` filter from `content_tags`, as `c-pull-quote` does. The filter blanks every scheme except `http` and `https`, so `mailto:` and `tel:` links go too. It passes `http(s)` and scheme-relative `//host` URLs to any host, so a widget that must stay on the site needs its own check.
