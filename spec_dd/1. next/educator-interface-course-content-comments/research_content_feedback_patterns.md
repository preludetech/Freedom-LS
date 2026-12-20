# Research: how platforms let reviewers flag problems in published content

Researched 2026-12-20 with a multi-agent web search. Each sourced claim in "Verified findings" was checked by three adversarial votes. "Search-stage notes" were read from search results and vendor pages but not voted on, so treat them as leads.

The question: how do LMSs, docs platforms, proofing tools and wikis let someone who is not the author (an educator, reviewer or editor) flag a problem in published content or ask for a change? How is a comment anchored, typed, routed and resolved, and what happens to it when the content changes?

## Verified findings

### 1. Most systems anchor feedback to a whole page or content item, not a text selection (high)

Microsoft Learn has a Feedback link on every docs page and training unit, and nothing finer. Articulate Review 360 ties a comment to a Storyline slide or a Rise lesson; its users have asked for block- and text-level comments for years and not got them. iQualify puts a flag icon beside each content item, so every report belongs to that item.

Sources: [Microsoft Learn feedback](https://learn.microsoft.com/contribute/content/provide-feedback), [Review 360 comments](https://community.articulate.com/articles/review-360-use-comments-to-give-feedback), [Articulate in-context review](https://www.articulate.com/features/in-context-review/), [iQualify report content](https://intercom.help/iqualify/en/articles/9354211-how-to-report-content-in-your-course).

### 2. A report carries a reason from a fixed list, and content problems are kept apart from platform problems (high)

Microsoft Learn asks for a thumbs up or down, one or more preset reasons and an optional comment of up to 999 characters. Writers triage content feedback. A separate link sends product feedback to product teams. iQualify reporters pick one or more reasons (errors, inaccuracies, inappropriate material). Coursera in 2013 sent course-material errors to a forum course staff read and technical issues to one Coursera read.

Sources: [Microsoft Learn feedback](https://learn.microsoft.com/contribute/content/provide-feedback), [iQualify](https://intercom.help/iqualify/en/articles/9354211-how-to-report-content-in-your-course), [Coursera blog, 2013](https://blog.coursera.org/new-support-tools-for-new-courses/).

### 3. Triage often has two stages, and the author only sees confirmed reports (high)

In iQualify, facilitators review a flag and its reasons, then confirm it so it reaches the course authors. Authors see confirmed reports in the Course hub, fix them and mark them complete. A report leaves the list when the course is republished. Author emails can be turned on or off, and admins get a Reported content dashboard. At Microsoft Learn, writers and content contributors watch submissions, and the form connects to support systems for routing.

Sources: [iQualify](https://intercom.help/iqualify/en/articles/9354211-how-to-report-content-in-your-course), [Microsoft Learn announcement, 2024](https://techcommunity.microsoft.com/blog/microsoftlearnblog/announcing-a-new-way-to-give-feedback-on-microsoft-learn/4027635).

### 4. Status is usually just open or resolved (medium)

In Review 360 any reviewer can resolve a comment. Resolved comments are hidden by default; each viewer can show them again and reopen one. Resolving does not notify the commenter. No source showed a third state such as "in progress". The Articulate primary page returned 403, so this rests on search snippets of Articulate's own docs.

Source: [Review 360 comments](https://community.articulate.com/articles/review-360-use-comments-to-give-feedback).

### 5. Comments survive content changes in one of three ways (high)

- **Pin to a version.** Since June 2023, Review 360 accepts comments only on the latest version. When a new version is published, the old one closes to comments and reviewers see a Refresh prompt.
- **Snapshot what the reviewer saw.** Review 360 captures a screenshot when a comment thread starts, so the record survives later edits.
- **Re-anchor, and show what can't be placed.** Hypothesis stores three selectors per annotation: an XPath range, a text position, and the quoted text with 32 characters either side. It tries each in turn, ending with a fuzzy search above a similarity threshold. Small edits survive. If the text is deleted, the annotation becomes an orphan and shows in a separate Orphans tab.

Sources: [Review 360 version history](https://access.articulate.com/support/article/Articulate-Review-Version-History), [Review 360 comments](https://community.articulate.com/articles/review-360-use-comments-to-give-feedback), [Hypothesis fuzzy anchoring](https://web.hypothes.is/blog/fuzzy-anchoring/), [Hypothesis orphaned annotations](https://web.hypothes.is/blog/showing-orphaned-annotations).

### 6. Where content lives in a source repository, reports and proposed edits are separate routes (high)

A GitBook change request is a copy of the content that is edited, reviewed and merged, like a pull request. In 2024 Microsoft Learn turned off GitHub Issues for most content repos and replaced them with the in-page form, but kept the pencil icon that opens a pull request against the markdown source. Reports go to the form. Edits go to the repo.

Sources: [GitBook change requests](https://gitbook.com/docs/collaborate/change-requests), [Microsoft Learn announcement](https://techcommunity.microsoft.com/blog/microsoftlearnblog/announcing-a-new-way-to-give-feedback-on-microsoft-learn/4027635), [Microsoft Learn feedback](https://learn.microsoft.com/contribute/content/provide-feedback).

### Refuted

Four claims failed verification, so don't rely on them: that Coursera has a per-resource Help entry point; that Articulate's only status is resolve with @mentions (the workflow description was overstated); that Articulate keeps comments organised across versions; and that GitBook reviewers have three outcomes (approve, comment, request edits).

## Search-stage notes (not voted on)

**Canvas and similar LMSs.** No native flow for flagging content was found. Oregon State Ecampus suggests adding error-report questions to surveys that ask for the exact page or assignment ([Ecampus](https://ecampus.oregonstate.edu/faculty/inspire/2024/10/29/enhancing-course-quality/)). Third-party tools such as BugHerd pin comments to page elements and turn each into a task on a kanban board ([BugHerd](https://bugherd.com/use-case/elearning)).

**Docs-as-code sites.** The older Microsoft Learn model, and themes like Docsy, put "Create documentation issue" beside "Edit this page". The issue opens with the page title, URL and source file path filled in ([Docsy](https://www.docsy.dev/docs/content/repository-links/), [Microsoft Learn module](https://learn.microsoft.com/en-us/training/modules/become-learn-contributor/3-review-documentation-github-issues)). Elastic proposed separate issue templates for "something is wrong" and "suggest a change" ([Elastic](https://github.com/elastic/docs-builder/issues/748)). Microsoft moved away from GitHub Issues partly because asking reviewers to sign in to GitHub put them off.

**Wikipedia.** A maintenance tag names a problem type from a fixed index (outdated, accuracy, sources, style) and puts the page in a maintenance category that works as a backlog. Inline tags such as `{{citation needed|date=...}}` carry a date, so stale flags show. Software never removes a tag; a person fixes the problem and removes it, giving a reason. Wikimedia's own research found tags pile up and many are never resolved: one project counted over 606,000 articles with citation-needed tags. Flagging is cheap and fixing is the bottleneck. ([Tagging pages](https://en.wikipedia.org/wiki/Wikipedia:Tagging_pages_for_problems), [Template removal](https://en.wikipedia.org/wiki/Help:Maintenance_template_removal), [Cleanup index](https://en.wikipedia.org/wiki/Wikipedia:Template_index/Cleanup), [Maintenance template research](https://meta.wikimedia.org/wiki/Research:Understanding_the_use_of_maintenance_templates).)

**Proofing tools.** Filestage keeps a file-level review decision (In review, Needs changes, Approved) apart from its comments, and the author ticks comments off like a to-do list. When a new version is uploaded, the author chooses which comments to copy forward, and copies start unresolved ([versions](https://help.filestage.io/en/articles/6318439-copy-comments-between-reviewer-groups-and-versions), [statuses](https://help.filestage.io/en/articles/9112719-how-to-track-the-progress-of-your-projects-and-files), [to-do list](https://help.filestage.io/en/articles/3641608-use-the-to-do-list)). Ziflow resolves and reopens with one icon, emails on resolve, filters to unresolved, and supports comment labels ([Ziflow](https://help.ziflow.com/hc/en-us/articles/30725269180180)). Adobe Workfront users keep asking for open comments to carry to new versions ([Workfront request](https://experienceleaguecommunities.adobe.com/adobe-workfront-23/proof-option-to-transfer-unresolved-comments-to-new-version-137781)).

**Fine anchors break.** Figma comments on a cut-and-pasted layer lose their anchor ([Figma](https://help.figma.com/hc/en-us/articles/360039824594)). Confluence stores inline-comment markers in the page source, and auto-resolves a comment when its text is moved or a version diff wrongly says it was deleted; those comments can't be reopened ([Atlassian KB](https://support.atlassian.com/confluence/kb/keep-inline-comments-while-editing-confluence-pages/), [CONFCLOUD-79573](https://jira.atlassian.com/browse/CONFCLOUD-79573)). A 2015 study found 22% of Hypothesis highlights already detached from live pages ([arXiv](https://arxiv.org/pdf/1512.06195)). Review 360 users report comments lost when lessons are restructured or the course is republished as a new item ([thread](https://community.articulate.com/discussions/review-360/comments-vanish-when-new-version-is-republished)).

**Outdated, not deleted.** GitHub pins each review comment to a commit and line, and labels the conversation "outdated" only when that line changes, rather than moving or deleting it ([GitHub changelog](https://github.blog/changelog/2018-09-25-precision-review-comment-outdating/)).

## Patterns

1. Anchor to the content item. Every verified system does, and the ones that anchor finer report lost or drifting comments.
2. Give the reporter a short reason list and a free-text box. Keep "the content is wrong" apart from "the site is broken".
3. Keep status to open and resolved. Hide resolved items by default and let them be reopened.
4. Record what the reviewer saw: the version, a quote, or a snapshot.
5. When content changes, mark a comment as made on an older version. Never resolve or drop it silently.
6. Keep reports apart from edits. Fixes happen in the source.
7. Somebody has to own the backlog. Dated items, filters and a list per owner help; without them flags pile up, as Wikipedia's do.

## Gaps

Canvas, Moodle, Open edX, Docebo, Kajabi, Thinkific, Notion, Google Docs suggestion mode and Frame.io produced no verified claims. Little evidence was found on notifications or on who can see a report. The only data points are that Microsoft Learn feedback is anonymous, private and gets no reply, and that iQualify author emails can be switched off. In iQualify and Coursera the reporters are learners, so their routing is an analogy for educators.
