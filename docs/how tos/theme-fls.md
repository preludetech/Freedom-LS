# Theming FreedomLS

Use the lowest tier that does the job:

| Tier | What it changes | When to use it |
|------|-----------------|----------------|
| 1. CSS tokens | Colours, radii, fonts | Most rebrands: write one `theme.css`, point `FLS_THEME` at it, rebuild |
| 2. Component classes | The shared primitives in `tailwind.components.css`: buttons, chips, callouts, surfaces, header, course card | The token values are right but a primitive's shape or look is not |
| 3. Template overrides | Cotton components, partials, page-shell blocks, full HTML structure | Anything specific to one component, its look included |

Tier 2 covers only the shared primitives. Every other component, such as the flashcard, accordion, picture and the interface shell's side panel, keeps its styling in its own template, so Tier 3 is the way to restyle it. A `theme.css` rule aimed at one loses, because the template's own `<style>` block comes later in the document.

A theme is sparse: it ships only what it overrides. Defaults stay with FLS.

## Theme directory

Only `static/themes/<slug>/theme.css` is required:

```
themes/<slug>/
    theme.md                      # optional manifest; FLS does not read it
    static/themes/<slug>/
        theme.css                 # Tier 1, optionally Tier 2
        logo.svg                  # optional brand assets
    templates/                    # optional Tier 3
        cotton/<component>.html
        <app>/...
        _base.html
```

The `<slug>` under `static/themes/` stops collected static files colliding between themes.

## Resolution and failure

`configure_theme` in `freedom_ls/base/theming.py` takes the first directory in `FLS_THEMES_DIRS` that contains the `FLS_THEME` slug. `config/settings_base.py` lists `BASE_DIR / "themes"` before the FLS package, so a project's `themes/default/` shadows the built-in one. It puts the theme's `templates/` first on the template search path, and adds the `static/` directory of every theme, not just the active one, so inactive themes resolve for email branding and design-system pages.

A slug found in no directory raises `ImproperlyConfigured` at startup, naming the slug and the directories searched.

## Building

Templates and static files resolve at runtime; the CSS is compiled separately, so switching theme needs `npm run tailwind_build`.

- **In this repo** the build (`package.json`) first writes `tailwind.active_theme.css`, an `@import` of the `FLS_THEME` theme, and `tailwind.panel_framework.css`, then compiles `tailwind.input.css`.
- **A downstream project** owns its `tailwind.input.css` and hardcodes the active theme: `@import "<path to themes>/<slug>/static/themes/<slug>/theme.css";`. Edit it when switching, and run `manage.py write_panel_framework_css` before building.

The cascade order is default tokens, component classes, panel framework, active theme, so a theme wins without `!important`.

## Tier 1: tokens

The token names, defaults and derived values are in `freedom_ls/themes/default/static/themes/default/theme.css`. Redeclare only what differs, in an `@theme` block. A new typeface also needs its font files loaded, by a `<link>` or bundled files.

## Tier 2: component classes

Re-open a class inside `@layer components` in the theme's `theme.css`. `freedom_ls/themes/first_class/static/themes/first_class/theme.css` is the reference for Tiers 1 and 2; it ships no templates.

## Tier 3: template overrides

A file at the same relative path under the theme's `templates/` replaces the FLS template, for example `themes/my-theme/templates/cotton/button.html` or `themes/my-theme/templates/learner_interface/partials/course_card_registered.html`.

A cotton override keeps the component's full `<c-vars>` contract (same props, same defaults) and forwards `{{ attrs }}` and `{{ slot }}`; callers break silently otherwise.

A `templates/_base.html` replaces the whole page shell. Prefer a component override or a CSS layer.

## Structural hooks an override must keep

An override may change copy, layout and classes, but must keep every `id`, `data-testid` and other `data-*` attribute of the template it replaces: FLS's test suite ships to your project and asserts on them. Copy them across from the FLS template. The table explains the ones whose meaning the template does not make plain; it is not the full list.

| Template | Hook | Marks |
|---|---|---|
| `learner_interface/dashboard.html` | `id="dashboard-greeting"` | the personalised greeting, authenticated only |
| `learner_interface/partials/course_list.html` | `id="current-courses"` | the in-progress section |
| `learner_interface/partials/course_list.html` | `id="recommended-courses"` | the recommendations section |
| `learner_interface/partials/course_list.html` | `id="available-courses"` | the discovery section |
| `learner_interface/partials/course_list.html` | `id="learning-history"` | the completed-courses section |
| `learner_interface/partials/course_list.html` | `data-testid="in-progress-empty-no-registrations"` | empty state for a learner who never registered |
| `learner_interface/partials/course_list.html` | `data-testid="in-progress-empty-with-history"` | empty state for a learner whose registrations are all complete |
| `reports/partials/*.html` | `data-empty-state="<slot>"` | each degenerate-case line (`cover-courses`, `summary-tables`, `course-learners`, `learner-details`, `course-items`) |
| `reports/partials/learner_detail.html` | `data-subhead="quiz-attempts"` | the per-learner sub-heading |
| `reports/partials/methodology.html` | `data-methodology-rule="<slug>"` | one per stated rule; reword or translate freely, but a report that drops rules is not defensible to the educator reading it |
| `reports/partials/title_page.html` | `data-meta="organisation"` | the cover's organisation row |

`learner_interface/partials/anonymous_hero.html` needs no attribute — it is identified by its
own template path — but it must still link to `learner_interface:courses`.

## Build pitfalls

### `@source` globs

Tailwind generates a utility class only if a file matched by an `@source` glob in `tailwind.input.css` uses it. A template directory that no glob covers (your own app's, or a theme's `templates/`) compiles to nothing, with no warning, and the page renders unstyled. Add its glob, then run `npm run tailwind_build`:

```css
@source "./your_project/landing/templates/**/*.html";
@source "./themes/<slug>/templates/**/*.html";
```

### `.gitignore`

`@source` honours `.gitignore`. If FLS sits under an ignored path (`.venv/`, `node_modules/`, an ignored vendor directory), its templates are skipped with no error and their classes are missing from the bundle. Un-ignore the path, point the glob at a symlink from an unignored location (`ln -s submodules/Freedom-LS/freedom_ls freedom_ls`), or copy the templates to one during the build.
