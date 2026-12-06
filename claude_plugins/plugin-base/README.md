# plugin-base

Initialises any plugin for a project, and holds the rules for writing one
(`Skill(plugin-base:plugin-writing)`).

```
/plugin-base:init <plugin name or directory>
```

A plugin ships only the files it needs:

| File in the plugin | What init does with it |
|---|---|
| `templates/settings.json` | merged into `.claude/settings.json` |
| `templates/config.md` | created as, or merged into, `.claude/<name>/config.md` |
| `templates/config.local.md` | copied to `.claude/<name>/config.local.md` when absent |
| `templates/gitignore` | each line added to `.gitignore` when absent |
| `templates/wrapper_scripts/*` | each copied to `.claude/<name>/scripts/` when absent, executable |
| `resources/init_checks.md` | the plugin's checks, followed before anything is written |
| `resources/init_steps.md` | the plugin's own steps, followed after the merge |

`<name>` is the `name` in the plugin's `.claude-plugin/plugin.json`. `{{plugin}}` in a template
becomes the plugin's directory: relative to the project when it is inside it, absolute otherwise.

`scripts/init_plugin.py` does the merge. `tests/test_plugin_base_init.py` in the host repo covers it.
