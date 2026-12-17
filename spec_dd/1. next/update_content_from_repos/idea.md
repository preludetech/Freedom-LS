> This idea has been cut into 3 specs. Their order, dependencies, the decisions already taken and
> the assumptions are in the "Content repos" section of `spec_dd/1. next/roadmap.md`. Start there.
> The text below is the original brief and is kept as written.

Currently we update the content on a live concrete implementation by copying the content onto the server, and then calling content_save. This is tedious. We need something more user-friendly.

One concrete implementation might have multiple content repos, possibly for different sites.

It would be nice to have CI/CD functionality for automatically updating live content, but we often want to deploy to staging to see how things work first, then deploy to prod.

Suggested implementation:
Have a "content repo" site scoped model, it should have info about the git repo and how to access it. Currently we are using github.

Have some UI controls for saving content. This should allow us to save content safely, if there are multiple repos involved then saying that one has been updated should not "retire" content from other repos.

When we run this then clone or pull latest main branch (or maybe we configure the branch to use) then save it.

Also make this funcionality available through an api so we can hook it into CI/CD if we want to
