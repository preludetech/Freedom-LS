# Answers: update_content_from_repos-1-repo-ownership

Asked by `/sdd:start` before the spec was written.

- Q: When `content_save` runs without the new content-repo option (a whole-site save), what happens to the owner recorded on the rows it writes? → A: It leaves each row's existing owner unchanged. (asked up front)
- Q: What happens when staff delete a content repo in the admin while it still owns content rows? → A: Deletion is refused until no live rows are owned by it. `ContentSave` history keeps the save and loses the link to the repo. (asked up front)
- Q: With the new option, what does the path passed to `content_save` point at? → A: The content directory itself, as today. The repo's configured content path is not applied. (asked up front)
