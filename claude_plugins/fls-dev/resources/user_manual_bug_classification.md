# Classify a bug in FLS or in a concrete project

Used for a failing integration cell and for a bug met while writing a manual page in a concrete
project. Read the table top to bottom; the first matching row wins. The thing that failed is a
test, a page, a command or an observed behaviour.

| class | action |
| --- | --- |
| a manual run sees a screen differ from the FLS manual, on a screen the project customises (a project file renders it, as `user_manual_page_sources.md` step 5 lists) | not a bug: the page documents what the project shows |
| FLS code bug, or an FLS test that assumes FLS's own settings, theme, icon set or demo content | FLS fix |
| `upgrade_notes.md` of the spec missed a step the project needed | FLS fix: correct `<done>/<spec>/upgrade_notes.md` in FLS's spec root (`spec_paths.md` in the sdd plugin; committed with its `commit_paths.sh` when central), plus code if any |
| the project's own code is stale against the spec: a link, query, setting, test, override, subclass or template shadow | project fix |

- An FLS fix is made in FLS, never as a workaround in the project.
- A project fix is made in the project.
