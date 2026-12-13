# Known complaints: organisation/workspace switchers and logo avatars

Scope: web search only (two queries). Findings come from other products and are attributed to them. Several requested angles (alt text read twice, layout shift, upload requirements) were not found directly and are marked as general guidance.

## Findings

1. **Initials are ambiguous.** Atlassian users say org icons show only two letters. Orgs that start with the same letters can only be told apart by hovering for the full name. They asked for custom org icons.
   https://jira.atlassian.com/browse/CLOUD-11742
   Shopify's avatar docs also note that initials beyond two characters may be truncated, which makes similar names collapse into the same badge.
   https://shopify.dev/docs/api/app-home/web-components/media-and-visuals/avatar

2. **Transparent logos get a white box or vanish in dark UI.**
   - Loom renders transparent PNG workspace logos on a white background. https://jira.atlassian.com/browse/LOOM-180
   - Smartsheet: a dark logo is barely visible on a dark sidebar, and a light logo is needed on the light panel. https://community.smartsheet.com/discussion/comment/485401
   - Atlassian advises a transparent background and a white outline so dark logos stay visible on dark UI. https://community.atlassian.com/forums/Jira-articles/How-to-Upload-A-Logo-To-Work-in-Both-Light-and-Dark-Mode-In-Jira/ba-p/2557970
   - Users ask for separate light and dark logos. https://community.atlassian.com/forums/Jira-questions/logo-customization-according-to-theme/qaq-p/2986709

3. **Logos are cropped or too small, and the size to upload is unclear.**
   - Trello: "What is the Workspace Logo Size?" Uploads are cropped and look poor. https://community.atlassian.com/t5/Trello-questions/What-is-the-Workspace-Logo-Size/qaq-p/1770433
   - Figma: the workspace icon shows too small or is cropped. https://forum.figma.com/ask-the-community-7/workspace-icon-issue-39206
   - XenForo: switching between the light and dark logo breaks it when width and height are not set. This is a layout-shift and sizing problem. https://XenForo.com/community/threads/if-logo-width-height-is-not-set-switching-to-light-dark-breaks-logo.221016/

4. **The switcher shows the wrong avatar or a broken one.** GitLab fixed an organisation switcher that showed the wrong avatars for users in several organisations, because of a bad avatar URL path. https://gitlab.com/gitlab-org/gitlab/-/merge_requests/154344

5. **Fallback behaviour is expected but easy to get wrong.**
   - Shopify's avatar renders initials if the image fails or loads slowly. https://shopify.dev/docs/api/app-home/web-components/media-and-visuals/avatar
   - Salesforce notes the image path can fail because the user is offline or the image was deleted. https://developer.salesforce.com/docs/platform/lightning-component-reference/guide/lightning-avatar
   - The fallback must also cover a file that is missing from storage, not only an empty field. This is a design inference, not a quoted complaint.

6. **Wordmarks are unreadable at small size.** No source was found. Square marks work in small avatars, and wide wordmarks shrink to illegible. Treat this as an expectation to test, not a cited complaint.

7. **Accessibility, with alt text read twice.** No source was found. WCAG guidance is that the name beside a logo should not be repeated, so use `alt=""` when the org name is already in adjacent text. This is general guidance, not a cited complaint.

## Implications for the spec

- Fall back to initials when no logo is set and when the image fails to load. Cover a missing file too.
- Give the image fixed width and height, and use `object-contain` so logos are not cropped or squashed.
- Provide a background or border so transparent and dark logos stay visible in light and dark themes.
- Keep the org name as visible text, or in a tooltip, so similar orgs can be told apart. Use `alt=""` when the name is adjacent.
- State the recommended upload size and format in the admin upload field.

status: ok
