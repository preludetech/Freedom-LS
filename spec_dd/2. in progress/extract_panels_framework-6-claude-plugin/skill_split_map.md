# Split map: `fls-dev:panel-framework` into the plugin

Line numbers are for `claude_plugins/fls-dev/skills/panel-framework/SKILL.md` as of the spec's commit
(895 lines). Check them against the file before moving text: the headings are the stable anchor.
`research_codebase.md` section 1 has the line-by-line verdicts this map comes from.

## Generic text, by target skill

| Target skill | Source lines (heading) |
| --- | --- |
| `panel-framework` (entry) | 7-10 (title), 17-19 ("What it is" intro), 125-126 (public names) |
| `defining-a-panel` | 20-41, 92-98, 106-113 ("What it is"); 266-317 (Page header, Panels) |
| `tables-and-filters` | 42-58 ("What it is"); 319-409 (Tables, Filters and sorting); 513-538 (Selection bar) |
| `actions-and-bulk-actions` | 59-91 minus 90-91, 99-105 ("What it is"); 179-243 (Triggers and buttons); 540-637 (Adding and editing records, Forms with a file field, Placement) |
| `dialogs-and-quick-view` | 411-511 (Dialogs, sheets and the quick view) |
| `host-contract` | 114-118, 142-175 (housekeeping, scripts, "Sites, bulk runs and the task backend"), with the scoping rule for `BulkActionRun` going to `actions-and-bulk-actions` |
| `testing-panels` | generic parts of 681-765 ("What enforces it") |
| `components-and-templates` | 119-141 ("What it is"); 245-264 (Controls are components); 639-679 (Padding, gaps and phones) |
| plugin `resources/visual_checklist.md` | 767-894 ("Visual checklist") minus the FLS clauses below |

## FLS text that stays in `fls-dev:panel-framework`

- 1-5 frontmatter (rewritten as the FLS delta), 10-16 routing lines.
- 90-91 `CoursePageActionMixin` example.
- 118, 120-124 FLS shells and its own CSS build.
- 145-146, 153-154, 174-175 FLS resolver sentences.
- Part D FLS examples and wrappers: 221, 250-252, 258-264 wrappers, 279-284 allauth pages, 302, 316,
  336-338, 353-355, 365-369, 385 `CourseOutlineTable`, 446-449, 457-462, 466-470, 493-497 shell side
  panel, 502-503 preview, 535, 564-567, 573-574 add-staff email search, 610-611, 620-623 toast
  partial, 634, 645-648, 662-663.
- 684-686 FLS file paths, 696-698 FLS test names, 703-704, 711-729, 748, 753-757.
- Visual checklist: 836-838 (course outline example), 839-841 (preview dialog) and 815 (Deactivate
  wording) stay whole. 842-845 (sheet corners vs the shell side panel), 854-856 (list spacing vs the
  learner table's course rows) and 874-876 (panel-built pages vs set-password and reauthenticate) are
  split: the generic half moves, the FLS half stays. 846 starts a generic bullet and moves.

## Generic examples to replace

Every FLS example in a moved rule gets a neutral one from the package's `tests/stub_models.py`,
`tests/stub_panels.py` or the reference page (`reference/_examples.html`). The child-rows example
(385, `CourseOutlineTable`) needs a package-side stand-in.
