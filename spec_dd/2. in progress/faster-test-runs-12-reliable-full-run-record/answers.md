# Answers: faster-test-runs-12-reliable-full-run-record

Asked by `/sdd:start` before the spec was written.

- Q: If another process commits while a full run is going, what should the run record? → A: Record the commit the run started on, but only when the tier selector puts the commits made during the run at tier `none` (they changed nothing a test reads). Otherwise record nothing and print why. (asked up front)
- Q: Where should the code change land? → A: On control_plane_plugins `main`. The FLS worktree holds only the spec, plan and todo. (asked up front)
