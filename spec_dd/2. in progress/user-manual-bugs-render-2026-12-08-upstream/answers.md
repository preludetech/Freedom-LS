# Answers: user-manual-bugs-render-2026-12-08-upstream

Asked by `/sdd:start` before the spec was written.

- Q: How should FLS deal with the django-unfold 0.98.0 bug where the admin sidebar button does nothing at 1280px and narrower (FLS override plus upstream report, cap the unfold version, or upstream only)? → A: "dont worry about admin ui bugs. not important". The sidebar bug is out of scope: no override, no version cap. (asked up front)
- Q: FLS's uv.lock pins django-unfold 0.87.0, which does not have the bug, while First-Class-LMS runs 0.98.0. Should this spec move FLS's lock to a newer release? → A: "use the latest release, in case of security fixes. The ui bug doesn't matter". The spec's work is to bump FLS to the latest django-unfold release. (asked up front)
- Q: Should the spec include an issue or pull request on the django-unfold GitHub repo? → A: Nothing upstream. (asked up front)
