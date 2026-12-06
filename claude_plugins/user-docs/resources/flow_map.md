# Flow map shape

The flow map is a markdown file at the path in `Flow map`. The project owns it. It holds one `##`
section per manual flow, in the order the flows should run. A flow id is kebab-case.

```markdown
## <flow-id>

- Seed: <command> | none
- Start: <URL path>
- Personas:
  - <persona> | <audience folder> | <email> | <password> | <display name>
- Actors:
  1. <persona> -> <audience folder>/<page-slug>.md
- Concepts:
  - reference/<page-slug>.md | <subject>
```

- **Seed** is the command that creates the flow's data, or `none`.
- **Start** is the URL path where the first actor begins.
- **Personas** lists each user the flow signs in as, with the audience folder that user's page goes in.
  A persona whose email and password are both `none` works outside the browser, in files or on the
  command line, and never signs in.
- **Actors** lists the acting personas in the order things happen. Each one produces the manual page
  after the arrow.
- **Concepts** lists each concept page the flow's pages link, with the subject it explains. Concept
  pages live in `reference/`; the audiences that use one are in its own front matter. Leave the
  line out when the flow needs none.
