# Idea: a concrete project's user manual looks like its cloud site

## What

When a concrete project renders its user manual, every screenshot should look like the deployed
site: the project's real organisation and logo, its real course names and content, believable people,
and partner-branded screens that show a partner organisation with its own logo.

First-Class-LMS is the first project to do this:

- The default organisation is `learnfirstclasstraining`, with the First Class logo.
- Courses come from the live content checkout at `/home/sheena/workspace/first_class/ls_content`:
  the public free courses (`start-here/introduction_to_drone_industry`, the five `business/*`
  courses and the three `ua-practical-primers/*` courses) and the application-gated `get_qualified/*`
  and `renewals/*` courses, so the catalogue looks as full as the cloud's.
- A made-up partner organisation called "Your Brand", with a logo the owner supplies, appears on
  partner-branded screens. The real partner in `ls_content` (`rpas-training-academy`) is never used.
- People in the screenshots have localised (South African) names.

## Why

The rendered First Class manual already has the right theme and header logo. Its data comes from
FLS demo seeds, so the screenshots show cards titled "Functionality Demo - Course Parts", a learner
greeted as "Welcome back, demodev_s1", and the collapsed "DjDT" debug-toolbar tab
(`docs/user_manual/images/learner-continue-a-course-01.png`). First Class customers read this manual,
and screenshots that don't match the site they log in to make it look unfinished and harder to
follow.

## What is in the way

There are three gaps.

1. **The dev server shows dev chrome.** The project's `Screenshot prep` collapses the debug toolbar
   to its tab instead of hiding it. FLS's own config hides `#djDebug` entirely. Fixing this only
   needs a config change. A further step is to run the manual's server under a settings module that
   is close to production: no toolbar, no branch badge, and the project's real branding settings.
   The `Dev server start` key can set that module, so this needs no plugin change either.
2. **Seeds hard-code FLS demo identities.** Every flow inherited from upstream runs an FLS
   `qa_create_*` command. Those commands default to the site named `DemoDev`, look up
   `functionality-demo-*` course slugs, and create `demodev_*@email.com` and `*@qa.test` users with
   demo names. The flow map's personas repeat those emails and names.
3. **Nothing creates the project's world.** No command builds the default organisation with its
   logo, creates partner organisations with logos, or loads a chosen set of real courses. Logos are
   uploaded files in the database, not static files, so a fresh dev database has none.

## Proposed shape

### A baseline the plugin runs before flows (small, generic plugin change)

Add one optional config key to `user-docs`: a **baseline seed** command. `render_manual` runs it once
at the start of a run, and `document_flow` runs it when the baseline is missing. The project owns the
command. For First Class, the command:

- names the site and default organisation as they are on the cloud, and gives the organisation its
  logo variants (light, dark and profile) and bio;
- creates each made-up partner organisation from a data folder in the project repo, one folder per
  partner holding its name, slug, bio and logo files, so a different partner means a new folder and
  no code;
- runs `content_save` on the listed `ls_content` course folders. `content_save` already accepts
  several paths in one call.

The command loads from the live `ls_content` checkout, not a pinned commit, so screenshots follow
the content as it changes. The checkout path depends on the machine, so it goes in
`config.local.md` or an environment variable. The list of course folders is committed in the project
repo.

The "Your Brand" logo is in this idea's directory for now. The project copies it into its partner
data folder, because the spec directory moves when the work is archived and a seed must not read
from it.

### Feature flows on real content (no plugin change)

Many upstream flows demonstrate one feature on a demo course built for it: timed quiz, shuffled
quiz, question pools, presence rule, end-with-quiz. The public First Class courses may not contain
those features. The flow map already lets a project **override** a flow's `Seed` or **replace** the
flow, so the project can write its own seed for each such flow. That seed takes a real `ls_content`
course and sets the feature up on it. This is project code only.

Flows whose screenshots never show course body text can keep the FLS seed if its course titles and
user names are replaced, which leads to the persona question below.

### Personas: a persona map key

Persona emails and display names appear in screenshots and in page text, and the flow map is how the
plugin knows who to sign in as. A project has two ways to change them:

- **Override `Personas` on every inherited flow.** This needs no plugin change but repeats data in
  about 25 flow sections, and each project seed must create the matching users.
- **A persona map key.** The project gives one file that maps each upstream persona email to the
  project's email, password and display name. The plugin applies it to the effective flow map.

Use the persona map. It keeps every inherited flow inherited, and any concrete project can use
it. The key is optional: with it blank, upstream personas apply unchanged, so the FLS manual and
projects that don't set it behave as they do now. A map lists only the personas it changes. First
Class maps each persona to a localised name and an email on a domain it owns for the manual. The
upstream personas' roles and passwords are fine as they are.

The map changes who the browser signs in as, but the users in the database come from each flow's
seed, which runs after the baseline. So the plugin gets a second optional key, an **after seed**
command, run straight after every flow's seed. The project owns it. First Class's after-seed
command reads the persona map and renames and re-addresses the seeded users to match. Flows that
keep an FLS seed can also have that command retitle the seed's demo courses.

## Changes by location

| Where | Change |
| --- | --- |
| `user-docs` plugin (FLS `claude_plugins/user-docs`) | Baseline seed key, run by `render_manual` and `document_flow`. After seed key, run after every flow's seed. Persona map key, applied to the effective flow map. Updates to `config_keys.md`, `flow_map.md`, the config template and the README. |
| FLS `qa_helpers` seeds | Possibly: resolve the default site from `FORCE_SITE_NAME` when it is set, not the literal `DemoDev`. Check first how the last First Class render got past this. |
| First-Class-LMS | `Screenshot prep` fix; a manual settings module; the baseline seed command; the after-seed command that renames seeded users to match the persona map; the "Your Brand" data folder with the supplied logo; the persona map; seed overrides for feature flows; the `ls_content` course list. |

## Settled

- Content is loaded from the live `ls_content` checkout and not invented. Public free courses and
  application-gated courses are both loaded.
- The made-up partner organisation is "Your Brand". The owner supplies its logo. Further partners
  are added as data, with no code changes.
- Real partners never appear in the manual.
- Personas change through an optional persona map key, not per-flow overrides. First Class uses
  localised names. An optional after-seed command brings the seeded users in line with the map.
- All three new plugin keys are optional. Left blank, the plugin behaves as it does today.
- The manual still stands alone and links nothing in the upstream manual.
