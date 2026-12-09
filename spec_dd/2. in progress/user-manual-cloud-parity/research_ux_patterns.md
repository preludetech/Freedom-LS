# Research: UX patterns (topic `ux_patterns`)

Read first: `idea.md` and `answers.md` in this spec directory. Today's config shape is in
`claude_plugins/user-docs/resources/config_keys.md`, where each key is a bold name, then a colon,
then a sentence. A blank key either means "feature off" or ends the command `status: blocked`
naming the key. Placeholders are written `<PORT>` and `<PROJECT_ROOT>`. A local file wins key by key.

Web results were summaries from search, not full-page reads. The URLs are the evidence, and exact
wording should be checked on the live page before quoting.

## 1. Optional config keys, defaults and blank behaviour

Patterns seen in developer tooling (general practice plus what `config_keys.md` already does):

- **Blank means off, stated in the key's own line.** The existing file does this well:
  "Role table audiences ... Blank: no page gets one", "Commit command ... Blank: a run stages
  exact paths and tells the owner to commit". Each new key should end with a `Blank: ...` sentence
  saying what happens, so the owner never has to read the command to learn it.
- **Two kinds of blank must stay distinct.** (a) Optional, blank = skip silently (the three new keys).
  (b) Required for a command, blank = `status: blocked` naming the key. Do not mix them. The new
  keys belong to (a). One exception worth a rule: a key that is set but points at a missing file or
  a failing command should fail loudly, never fall back to blank behaviour. "Set but broken" is
  a different state from "unset".
- **Set-together keys.** If one key only makes sense with another (a persona map whose names need
  the after-seed command to rename users in the database), say so in the key text. Warn at the
  start of a run when one is set and the other is not. Do not block, since each key is independently
  optional (the idea's "Settled" section).
- **Show the default in the template, commented out.** `templates/config.md` should list the three
  keys with empty values and a one-line hint, so the key and section names exist for readers to find.
  The config file says "Readers find a value by its section and key name, so keep those exact",
  so an absent key line is worse than a present empty one.
- **Layering.** The `config.local.md` "wins, key by key" rule is the same override model as git
  config and EditorConfig. Document that an empty value in the local file means "unset here",
  and decide whether it masks the shared value. Recommend: a blank local value does not mask.
- **Idempotent commands.** The answers file already settles that the baseline command must be
  safe to re-run. State this in the key text. This is the same contract as Rails/Django
  `db:seed`-style tasks and `get_or_create` seeds.

## 2. Placeholder substitution in command strings

- **Convention.** Google's developer style guide uses UPPERCASE_WITH_UNDERSCORES for placeholders
  and says to list placeholders in the order they appear in the command, with a short explanation
  each, and to stay internally consistent if the convention clashes with context
  (https://developers.google.com/style/placeholders). Cloudflare's guide uses `<angle brackets>`
  for values the user must supply (https://developers.cloudflare.com/style-guide/style-and-grammar/formatting/code-conventions-and-format/).
  The plugin's `<PORT>` form (angle brackets, uppercase) combines both and matches the new
  `<PERSONA_MAP>` and `<FLOW_ID>`. Keep it.
- **Per-key placeholder list.** Today each key names its placeholders inline
  ("`<PORT>` and `<PROJECT_ROOT>` are placeholders"). Do the same for the new key
  (`After seed`: `<PERSONA_MAP>` and `<FLOW_ID>`), in the order they appear. Say which keys
  support which placeholders, so an owner does not put `<PORT>` in a seed command and expect it to fill.
- **Unknown placeholder behaviour.** Common failure is a typo such as `<FLOWID>` passing through
  literally to the shell. Pattern: at run start, scan the command for `<[A-Z_]+>` tokens not in that
  key's supported list and stop with `status: blocked` naming key and token. A cheap check, and it
  turns a confusing shell error into a clear message.
- **Quoting.** Substituted values (paths with spaces, flow ids) should be shell-quoted by the
  plugin, or the docs should say they are inserted verbatim. Pick one and document it.
- **Unused placeholder is fine.** A command that omits `<FLOW_ID>` is valid (the project may not need it).
  Do not warn.
- **Blank placeholder value.** If the persona map key is blank but After seed uses `<PERSONA_MAP>`,
  the substitution would produce an empty argument. Pattern: treat as a configuration error and
  block, naming both keys.

## 3. Mapping files (one line per entry) and unknown/unused entries

Existing shape: audiences use `- <folder> | <name> | <description>`, and `flow_map.md` lists flows.
The persona map follows the same family (one persona per line, email to email, password, display name).

- **Parse rules to publish in the doc.** Pipe-separated fields, trim whitespace, ignore blank lines
  and lines not starting with `-`, so prose notes can sit in the file. Say what a malformed line
  does: block with the line number, never skip silently.
- **Unknown entries (map names a persona that no flow or seed uses).** The closest tooling analogy is
  the CODEOWNERS validator, which has a check for patterns that match no file in the repository
  and treats warnings as failures by default, with a setting to fail only on errors
  (https://github.com/tweag/codeowners-validator). Pattern: report each unmatched entry by line
  number and name, as a **warning**, and still continue. Because the upstream persona set can change
  between FLS releases, a hard failure would break a concrete project on every upstream update.
  A stale entry is more likely than a typo.
- **Unused entries versus unmapped personas.** Two different reports, keep both:
  1. map entry matching no upstream persona ("unknown", likely a typo or removed persona);
  2. upstream persona the flow uses with no map entry ("unmapped", expected, because
     the idea says "A map lists only the personas it changes"). Report 2 only in a verbose
     or summary mode, never as a warning.
- **Duplicates.** Two lines for the same upstream email should block, since "last wins" hides mistakes.
- **Shadowing.** The CODEOWNERS validator also flags earlier entries made unreachable by later
  ones. Not needed here because matching is exact by email, which is a reason to keep exact-match
  keys and not patterns.
- **Where to report.** End-of-run summary line in the command's result, such as
  `persona map: 7 applied, 1 unknown (line 9: dana@x.test)`. This matches the status-footer
  habit of the commands. A count that is always printed (even `0 unknown`) lets the owner see the
  map was read at all.
- **Cross-check with the after-seed command.** The plugin applies the map to flow personas
  (logins). The project's command renames database users from the same file. Both read one file
  so they cannot drift. Say in the doc that the after-seed command must handle the same file
  format, and recommend that the project command fail on unknown emails too.
- **Never print passwords in reports.** The map holds passwords. Summaries should list emails only.
  Treat the file as development-only data (the CLAUDE.md rule on credentials allows this
  for dev use only).

## 4. Docs readers: sample data and fictional brands in screenshots

Sources agree on the following:

- **One fictional organisation, used everywhere.** Chef uses "Fourth Cafe, Inc." throughout
  its docs (https://docs.chef.io/community/style/chef_house/). SSW recommends one dummy company
  and a made-up contact to stand for all clients
  (https://ssw.com.au/rules/use-generic-consistent-names-on-examples/). Google reserves
  documentation-only domains and an "Example Organization" name
  (https://developers.google.com/style/examples). Splunk's guide covers example names and domains
  (https://help.splunk.com/en/splunk-style-guide/grammar-and-word-choice/example-names-and-domains/names).
  Fit: "Your Brand" is the one partner brand. It reads as obviously fictional and invites
  the customer to substitute their own. Use it on every partner-branded screen, with the same logo
  variants (light, dark, profile).
- **Same persona on every page.** A learner who appears as "Maria Santos" on page A and
  someone else on page B in the same flow reads as an error and breaks the story. Keep a small
  fixed cast, one name per role (learner, educator, admin) and reuse across pages. The
  persona map is the right mechanism, since it pins one name per upstream persona.
- **Diverse, localised names.** Microsoft's bias-free guidance: choose names that reflect a variety
  of gender identities and cultural backgrounds, avoid job-role stereotypes
  (https://learn.microsoft.com/style-guide/bias-free-communication). Older Microsoft Manual of
  Style advice rotates national origin of names, currencies and places across examples
  (https://learn.microsoft.com/de-de/style-guide/global-communications/examples-scenarios).
  Google adds: check that a chosen name does not carry an unintended gender in a given language
  or culture, avoid stereotypes tied to job roles (https://developers.google.com/style/examples).
  Fit: the customer's audience decides the locale mix (First Class). Pick names that fit
  that audience's real locales, mix genders across roles (do not make every educator one gender),
  and keep the cast stable.
- **Avoid real people, real customers and copyrighted characters.** WordPress: do not use character
  names from films, TV or books (https://make.wordpress.org/docs/style-guide/formatting/examples/).
  Splunk: do not use your own name or friends' and family's names. DigitalOcean: remove sensitive
  or personal information from screenshots (https://docs.digitalocean.com/style/pdocs/screenshots/).
  Mixpanel recommends demo data and light-mode screenshots (https://docs.mixpanel.com/docs/docs-style-guide.md).
  Fit: no name taken from a real customer list or from staff. "Believable" does not mean "real":
  generate names, then do a quick search for famous people matches.
- **Do not mix themes.** One guide warns that a company name from one domain reads wrong inside
  another domain's example (an "acme-corp" in a geographic example). Course names, brand and people
  should fit the same story: real course titles from the live content, one partner brand.
- **Reserved contact data.** Use documentation-only domains and the 800-555-0100 to 0199 phone
  range (Google, above). Persona emails in screenshots should use a domain the project owns or a
  reserved one (`example.com`, `.test`), never a real customer domain.
- **Real course names are fine, real learners are not.** Course titles are product content, so the
  idea's use of the live `ls_content` checkout is reasonable. Check that no course titled after a
  specific client appears.
- **Optional disclaimer.** Microsoft's older manual suggests a note that resemblance to real people
  or organisations is coincidental. A one-line note in the manual's introduction suffices.
- **Consistency checks the plugin could offer.** (a) A grep of rendered pages for the old demo
  strings (`demodev_`, "Functionality Demo") after a render; (b) a count of distinct persona names
  per flow. Neither is in the idea, so propose only as follow-ups ("do not build what is not asked").

## 5. Recommendations for the spec

1. Give each new key a `Blank: ...` sentence and a commented hint in `templates/config.md`.
2. Warn when `After seed` uses `<PERSONA_MAP>` and `Persona map` is blank. Block on unknown
   placeholder tokens, naming key and token.
3. Persona map: document line format; block on malformed or duplicate lines; warn (not fail) on
   entries matching no upstream persona; print an applied/unknown count at the end of every run.
4. Never echo passwords in run output.
5. Keep "Your Brand" the single partner brand, with a fixed small cast of localised, mixed-gender
   personas reused across all pages of a flow.

## Sources

- https://developers.google.com/style/examples
- https://developers.google.com/style/placeholders
- https://learn.microsoft.com/style-guide/bias-free-communication
- https://learn.microsoft.com/de-de/style-guide/global-communications/examples-scenarios
- https://docs.chef.io/community/style/chef_house/
- https://ssw.com.au/rules/use-generic-consistent-names-on-examples/
- https://help.splunk.com/en/splunk-style-guide/grammar-and-word-choice/example-names-and-domains/names
- https://make.wordpress.org/docs/style-guide/formatting/examples/
- https://docs.digitalocean.com/style/pdocs/screenshots/
- https://docs.mixpanel.com/docs/docs-style-guide.md
- https://developers.cloudflare.com/style-guide/style-and-grammar/formatting/code-conventions-and-format/
- https://github.com/tweag/codeowners-validator

status: ok · reason: web results were search summaries, not full-page reads
