# Flow map shape

The flow map is a markdown file at the path in `Flow map`. The project owns it. It holds one `##`
section per manual flow, in the order the flows should run. A flow id is kebab-case.

```markdown
## <flow-id>

- Topic: <topic>
- Seed: <command> | none
- Start: <URL path>
- Personas:
  - <persona> | <audience folder> | <email> | <password> | <display name>
- Actors:
  1. <persona> -> <audience folder>/<page-slug>.md
- Uses:
  - <persona> | <flow id>
- Concepts:
  - reference/<page-slug>.md | <subject> [| <topic>]
```

- **Topic** is the subject the flow belongs to in `index.md`, such as `Quizzes` or `Messaging`.
  Flows with the same topic share a section there. Topics appear in the order the flow map first
  names them.
- **Seed** is the command that creates the flow's data, or `none`.
- **Start** is the URL path where the first actor begins.
- **Personas** lists each user the flow signs in as, with the audience folder that user's page goes in.
  A persona whose email and password are both `none` works outside the browser, in files or on the
  command line, and never signs in. A trailing comment, two or more spaces then `#` to the end of
  the line (such as `  # pragma: allowlist secret`), is dropped before the line is split.
- **Actors** lists the acting personas in the order things happen. Each one produces the manual page
  after the arrow.
- **Uses** is optional. It has one line per actor that opens with a linked step, naming the flow
  whose page that step links. A used flow must come earlier in the effective flow map. A run that
  finds a used flow later, omitted or replaced ends `status: needs-approval`, naming it.
- **Concepts** lists each concept page the flow's pages link, with the subject it explains. Concept
  pages live in `reference/`; the audiences that use one are in its own front matter. A concept
  page goes under the `<topic>` its line gives, or else under the topic of the first flow that
  names it. Every concept page is named by at least one flow. Leave the line out when the flow needs none.

## Layering on an upstream flow map

When `Upstream flow map` is set, the project's flow map holds only what this project changes. The
**effective flow map** is the upstream flow map with the project's sections applied on top. Every
command that reads flows reads the effective flow map.

A project section's first bullet sets its form:

```markdown
## <upstream flow-id>
- <any field that differs>

## <flow-id>
- Replaces: <upstream flow-id>
- Seed: ...

## <upstream flow-id>
- Omit: <why this project leaves the flow out>
```

| Form | How to recognise it | Effect |
| --- | --- | --- |
| Inherit | An upstream flow with no project section | The upstream flow, unchanged |
| Override | A section with an upstream flow's id and no `Replaces` or `Omit` | Each field given replaces the upstream field. A list field (`Personas`, `Actors`, `Uses`, `Concepts`) replaces the whole upstream list |
| Replace | `- Replaces: <upstream flow-id>` | The upstream flow drops out. This flow takes its place in the order, a whole flow in the shape above |
| Omit | `- Omit: <reason>` | The upstream flow drops out |
| Project flow | An id the upstream map lacks, with no marker | A whole flow in the shape above |

- **Order:** upstream order, each replacing flow in its target's place, then project flows in
  project order.
- **Source:** each effective flow's source is `upstream`, `override`, `replaces` or `project`.
  An `upstream` or `override` flow is an **inherited flow**.
- **Audiences:** each persona's audience must be a folder in this project's `Audiences`. A run that
  meets one that is not asks the owner to add the audience or override the flow's `Personas`.

Without `Upstream flow map`, the effective flow map is the project's flow map.

## Persona map

When `Persona map` is set, the file at that path renames personas for this project's data. It is
a markdown file with one line per persona:

```markdown
- <email> | <new email> | <new password> | <new display name>
- learner@example.com | ada@yourbrand.test | example-password | Ada Lovelace  # pragma: allowlist secret
```

- **Parse rule:** take lines starting `- `, drop a trailing comment (two or more spaces then `#`
  to the end of the line), split on `|`, trim each field, and expect four fields. Every other line
  is a note. A project's `After seed` command parses the file the same way, comment dropped too.
- **Applied** after layering, to every effective flow whatever its source. A `Personas` entry
  whose email matches a line's first field takes the new email, password and display name. The
  persona name and audience folder stay. A persona whose email is `none` is never matched. The
  map edits entries, never lists, so a flow's source does not change and an inherited flow stays
  inherited.
- **Errors:** two lines for the same email, or a line without four fields, end the run
  `status: blocked`, naming the line number.
- **Unused lines:** a line that matches no persona in any effective flow does not stop the run.
  The run report lists it as unused, by line number and email.
- **Passwords** from the map appear in no table, file, question or report a run writes or shows:
  not the Step 1 table, the progress file, the confirmation question or the run report. Those show
  email and display name only.

Without `Persona map`, the effective flow map is unchanged.
