# Answers: faster-test-runs-12-reliable-full-run-record

Asked by `/sdd:start` before the spec was written.

- Q: If another process commits while a full run is going, what should the run record? → A: Record the commit the run started on, but only when the tier selector puts the commits made during the run at tier `none` (they changed nothing a test reads). Otherwise record nothing and print why. (asked up front)
- Q: Where should the code change land? → A: On control_plane_plugins `main`. The FLS worktree holds only the spec, plan and todo. (asked up front)
- Q: Uncommitted tracked edits at the start or end of a full run: judged by the tier selector like commits made during the run, or does any dirty tracked file void the record? → A: Judged by the selector like commits made during the run: record the start commit when they are tier `none`, record nothing when any edit could change a test result. (asked at the end of `/sdd:spec_from_idea`)
