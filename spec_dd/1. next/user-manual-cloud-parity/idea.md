# Idea: user-docs lets a concrete project's manual use the project's own data

## What

Give the `user-docs` plugin three optional config keys, so a concrete project can render its manual
on its own organisation, courses and people, not FLS demo data:

- **Baseline seed**: a project-owned command that builds the project's data. `render_manual` runs
  it once at the start of a run, and `document_flow` runs it when the baseline is missing.
- **After seed**: a project-owned command run straight after every flow's seed, to bring the seeded
  data in line with the project. For example, it renames users to match the persona map or
  retitles demo courses.
- **Persona map**: a file that maps each upstream persona email to the project's email, password and
  display name. The plugin applies it to the effective flow map, so every inherited flow stays
  inherited. A map lists only the personas it changes.

Each key is optional. Left blank, the plugin behaves as it does today, and the FLS manual itself
sets none of them.

## Why

A concrete project's manual should look like its cloud site. First-Class-LMS's rendered manual has
the right theme and header logo, but its data comes from FLS demo seeds. Its screenshots show cards
titled "Functionality Demo - Course Parts" and a learner greeted as "Welcome back, demodev_s1".
First Class customers read that manual.

Today the only way to change this is per flow: override `Seed` and `Personas` on about 25 inherited
flows, with each project seed creating matching users. That repeats the same data everywhere and
turns inherited flows into overrides. The three keys make it one baseline, one after-seed step and
one map.

## Also in FLS

FLS `qa_create_*` seeds default to the site named `DemoDev`. A concrete project's dev site has its
own name (First Class uses `FORCE_SITE_NAME = "First Class"`). Check how the last First Class
render got past this. If projects need to, have the seeds resolve their default site from
`FORCE_SITE_NAME` when it is set.

## First user

First-Class-LMS is the first project to use the keys. Its side of the work is in its own idea,
`spec_dd/1. next/user-manual-cloud-parity/idea.md` in that repo: the baseline and after-seed
commands, the persona map with localised names, the "Your Brand" partner organisation, and courses
loaded from the live `ls_content` checkout. That work needs this idea done first.

## Settled

- All three keys are optional, and blank keys change nothing.
- The plugin stays free of project specifics. Projects own the commands and the map. The plugin
  only runs the commands and applies the map.
- Persona changes go through the map, not per-flow `Personas` overrides.
- Docs to update: `config_keys.md`, `flow_map.md`, the config template and the README.
