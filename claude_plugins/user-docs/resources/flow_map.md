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
  - <audience folder>/<page-slug>.md | <subject>
```

- **Seed** is the command that creates the flow's data, or `none`.
- **Start** is the URL path where the first actor begins.
- **Personas** lists each user the flow signs in as, with the audience folder that user's page goes in.
- **Actors** lists the acting personas in the order things happen. Each one produces the manual page
  after the arrow.
- **Concepts** lists each concept page the flow's pages link, with the subject it explains. Its
  audience folder follows the page standard's concept-page rule, not the flow's personas. Leave
  the line out when the flow needs none.
