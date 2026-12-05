# Finding the files that render a URL path

`user-docs` reads this file through the `Page sources guide` key. Given a URL path, list the files
a manual page about that screen must be checked against. Paths are from the project root.

1. **Resolve the path to its view.** Match the path against the root URLconf in `config/urls.py`,
   then follow each `include()` into the app's `urls.py`. The matching `path()` names the view.
   A path under a panel framework page resolves to its panel class instead; the panel's module
   is the view module.
2. **List the view module.** Add the file that defines the view, and the forms, panels or
   mixins it imports from the same app when they decide what the screen shows or accepts.
3. **List each template the view renders.** Read `template_name`, `render()` calls and
   `get_template_names()`. Templates live under `freedom_ls/<app>/templates/<app>/`, the
   convention in `fls-dev:template`.
4. **Follow what the template pulls in.** Add every `{% include %}` and `{% extends %}` target,
   every template partial the screen shows, and every cotton component it uses
   (`<c-name>` is `freedom_ls/<app>/templates/cotton/name.html`; search all apps for the file).
   Include only what the screen shows at the state the manual page documents.
5. **Shadowing in a concrete project.** A concrete project can replace an FLS template by placing a
   file at the same path under its own `templates/` directory. List the project's file in place
   of the FLS file it replaces, and do not list both.
