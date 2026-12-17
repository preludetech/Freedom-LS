# Research: known complaints about auto-generated initials and switcher tiles

Scope: one web search (standard mode); findings are from search snippets, not read in full. Items marked "(not verified)" come from general knowledge.

## Complaints found

1. **Non-Latin names produce nothing or wrong output.**
   - DiceBear: "Initials PNG format not working for Chinese Characters" (https://www.github.com/dicebear/dicebear/issues/396).
   - Appwrite users report `getInitials` failing on Cyrillic names (https://appwrite.io/threads/1233070757785894992).
   - LeafyGreen's `getInitials` ignores anything outside English letters and common Latin accents, so it returns null (https://www.pkgstats.com/pkg:@leafygreen-ui/avatar).
   - intl-name-initials notes that initials are not common practice for Arabic names and returns undefined (https://github.com/lwelti/intl-name-initials).
   - A Stack Overflow thread concludes there is no generic approach, because each language group has its own convention (https://kaweah.freedombox.rocks/kiwix/content/stackoverflow.com_en_all_2023-11/questions/76174423/generating-user-initials-if-the-name-or-surname-starts-with-an-emojis).
2. **Emoji and punctuation break initials.**
   - GitLab fixed avatars that took half of a multi-codepoint emoji, then added emoji parsing (https://gitlab.com/gitlab-org/gitlab-ui/commit/f3fcb2ff5a2e74f77b3a96dc8922a3821c86e2fa, https://gitlab.com/gitlab-org/gitlab-ui/commit/d23c341bb8cef5683bf2d49556dabe4008be76cf).
   - Nextcloud NcAvatar filters special characters out of initials (https://redirect.github.com/nextcloud-libraries/nextcloud-vue/commit/ce3f1684e2acf22f202ded72b92d46d62907a5cc).
   - Karrot's rule: strip non-letters when letters exist, and otherwise take the first character (https://codeberg.org/karrot/karrot-frontend/pulls/2746).
   - Discourse has a thread on emoji letter avatars (https://meta.discourse.org/t/emoji-letter-avatars/306159/3).
3. **The same name gives different initials on different surfaces.** This is the exact complaint of this idea. Libraries that each implement their own rule (first and last word, versus first two words) drift apart. Design-system write-ups recommend one shared function (https://cur.at/9j8Yur8?m=web, "Names are complex: Displaying initials for an avatar component in a design system"). Not verified in detail.
4. **Collisions, offensive letter pairs and one-word names.**
   - Not found in the search. From general knowledge (not verified), two organisations with the same first letters get identical tiles, and two letters from a one-word name can spell something unfortunate. The usual mitigations are a per-name colour and a curated blocklist.
5. **Hooks that cannot be overridden.** The search did not find a specific GitHub issue. The pattern across the fixes above is that each library fixed its own initials function, which suggests that an override hook or a custom-initials prop is the usual request. Not verified.

## Implications for this spec

- Keep one source of truth, `Organisation.initials`, and have the switcher call it through the `ScopeConfig` hook. That removes complaint 3.
- The hook returning `None` for "no letters" with an icon fallback matches the convergent fix: when there are no letters, show something neutral.
- Counting emoji or non-Latin names as "has letters" is a decision for the spec. Check what `freedom_ls.base.initials.two_or_one` does with them. The icon fallback is the safe outcome.
- Collisions between organisations are out of scope for this idea. Note it as a known limit.

status: ok
