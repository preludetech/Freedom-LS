FLS keeps its own copy of the page shell that the `django-panel-framework` package now ships as
`panel_framework/shell/base.html`.

The copy is `freedom_ls/base/templates/_base_interface.html`. Three layouts extend it:
`educator_interface/_shell.html`, `accounts/_account_shell.html` and
`learner_interface/_course_base.html`. It duplicates the package shell's `sidePanel` wrapper, the
`.side-panel-grid`, the navigation `<dialog>`, `<main id="interface-main">` and the side-panel CSS
(mobile bottom sheet and drawer, docked on desktop). The package and FLS can drift apart.

FLS can't extend the package shell yet:

- The package shell renders a whole `<!DOCTYPE>` document, so FLS's `_base.html` (site header,
  footer, analytics, toasts, FLS stylesheet and scripts) has nowhere to sit.
- Its outer wrapper, body wrapper and `<main>` have fixed classes and no block to change them. The
  educator layout is flush-left, full height and has no outer padding.
- The two templates name their blocks differently (`extra_head` vs `head_extra`,
  `sidebar_content` vs `navigation`, and so on).

The work, in order:

1. In the package, on its `main` branch: add class hooks for the wrapper, body and `<main>`, plus
   site header and footer slots. Release a tag.
2. In FLS: bump the pin, move all three layouts onto the package shell together, and delete what
   `_base_interface.html` duplicates.
3. Today's layouts must look the same afterwards. Compare before and after screenshots of an
   educator page, an account page and a learner course page at 375, 768 and 1920.

Found in QA of `extract_panels_framework-5-package-and-install`. That spec kept FLS's shell on
purpose ("No FLS template changes").
