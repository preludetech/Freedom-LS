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
5. **Overrides in a concrete project.** FLS lives under `submodules/Freedom-LS/`. List each project
   file below in place of the FLS file it replaces, never both. A listed file outside the submodule
   is what marks the screen as customised.
   - **Template shadow:** a file at the same template path under a directory in
     `TEMPLATES[*]['DIRS']` or a project app's `templates/`. Cotton components shadow the same way.
   - **URL route:** a pattern in the project's `config/urls.py`, placed before the FLS `include()`,
     that sends the path to the project's own view.
   - **Subclassed view or panel:** a project class that extends the FLS view or panel and is the one
     the URL resolves to.
   - **Swapped backend:** a setting in the project's `config/` that points an FLS hook at project
     code, such as `COURSE_ACCESS_BACKEND`. List the project module it names.

   Theme files (`themes/`, Tailwind input, static CSS) change only how a screen looks. Leave them
   out.
