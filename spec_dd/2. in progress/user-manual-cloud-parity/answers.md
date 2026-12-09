# Answers: user-manual-cloud-parity

Asked by `/sdd:start` before the spec was written.

- Q: The idea says `document_flow` runs the baseline seed "when the baseline is missing", but the plugin has no way to tell. How should `document_flow` decide? → A: The baseline command must be idempotent (safe to re-run); `document_flow` runs it at the start of every run, as `render_manual` does. No detection logic in the plugin. (asked up front)
- Q: What should the plugin hand the after-seed command, so it knows what to rename? → A: Two placeholders in the command, `<PERSONA_MAP>` (the persona map path) and `<FLOW_ID>` (the flow id), filled in like `Dev server start`'s `<PORT>`. (asked up front)
- Q: Should the after-seed command run for a flow whose Seed is `none`? → A: Yes, after every flow, whether or not it seeded, so the baseline's own users and courses always match the map. (asked up front)
- Q: What are `Logo on dark.jpeg` and `Logo on light.jpeg` in the spec directory for? → A: Partner-branded functionality, for example showing the partner's organisation in the educator interface and in generated reports. (asked up front)
- Q: Should FLS's own seeds use the "Your Brand" logos, which widens this spec beyond the idea? → A: Yes. The FLS qa/demo seeds create a "Your Brand" partner organisation with these logos (light, dark and profile), so FLS's own manual shows partner branding in the educator interface and reports, and concrete projects inherit it. The logos move out of the spec directory to a stable location the seeds read from. (asked up front)
- Q: Main has an untracked `spec_dd/1. next/revision-on-off/` directory, which blocked the worktree step. How should it be handled? → A: Create the worktree anyway and leave that directory untouched. (asked up front)
- Q: Design access → A: Not applicable: the spec directory has no `design_prompt.md`. (asked up front)
