> This idea has been cut into 5 specs. Their order, dependencies, the decisions already taken and
> the assumptions are in the "Contextual help" section of `spec_dd/1. next/roadmap.md`. Start there.
> The text below is the original brief and is kept as written.

# panels framework changes

I would like a helptext widget for the panels framework

For standard panels and widgets, it should have standard locations. It should be optional.

We should also be able to add a "helptext" attributes to buttons to make it show up inside a button

On mobile: press to expand
On larger devices: hover

When it is expanded then it shows helptext. Sometimes this will just be text, but it can include other elements. Eg later on we might want to include little animations and diagrams to explain things. We need to make sure it is flexible, but dont need anything fancy right now.

# educator interface help

Then go through the educator interface and add helptext where things could be confusing.
Some things that are worth adding helptext to:

- Staff management:
    - add role, deactivate staff member, deactivate role
    - title area of "other educator conversations" when looking at a learner
    - learner management buttons, eg deactivate learner, restart course

We dont want the helptext icons to add a lot of visual noise, so if we are explaining a button that only appears in one table column: put the helptext in the table column header.

If we are adding helptext for a few buttons in a table column then all those buttons can be explained in one helptext from the header area. The buttons themselves can be illustrated in the helptext if it looks fine, they should of course not be clickable. Eg:

helptext
```
**Deactivate role**
[Deactivate role]
This removes permission...
```

# plugins

We need to have a helptext authoring plugin/skills that explains how to write good helptext.

This should have hooks for vocabulary so we stick to language from the current domain. We can also use panels_framework domain language (eg refer to a tab, panel, data table and other visual elements)

make a separate plugin in the control plane for managing domain vocabulary so we can track vocab consistently across multiple projects.  vocab can be stored in multiple files (panels domain vocab in the panels framework repo, fls vocab in the fls repo, etc). concrete fls implementations might have their own vocab, but would also need to use the fls vocab.

The SDD plugin should rely on the domain language plugin, it can use hooks if needed or just make use of the plugin directly.

CONTROL_PLANE_PLUGINS=/home/sheena/workspace/control_plane_plugins/plugins

plugin dependencies:

- domain-knowledge: base level plugin for tracking/managing language in any project. location control-plane
- sdd: relied on domain-knowledge

helptext-authoring: I'm not sure. Maybe this should be inside the panels-framework, or maybe a seperate helptext-authoring plugin that the panels-framework relies on and extends. I imagine we might want to include helptext in non-panels-framework things in future and would want well-defined best practices that are portable.
