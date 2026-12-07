# Answers: panels-framework-add-organisation-switcher

Asked by `/sdd:start` before the spec was written.

- Q: What does choosing "Create organisation" in the switcher do, given the framework doesn't know the host's organisation model? → A: It opens the framework's standard dialog with a form the host supplies (asked up front)
- Q: After someone creates an organisation from the switcher, where do they land? → A: They are switched straight into the new organisation (asked up front)
- Q: A user with access to one organisation sees static text today. If that user may create organisations, what do they see? → A: A dropdown with the create option. The switcher is a dropdown whenever it has more than one organisation or a create option (asked up front)
- Q: Does this spec also move FLS's educator interface onto the framework's switcher and delete FLS's custom switcher code? → A: Yes, in this spec (asked up front)
- Q: A user who may create organisations but has none (a superuser on an empty site) gets a 404 at the interface root. What do they see? → A: A create-only landing at the interface root, an empty state with the Create organisation button. Someone who may not create still gets the 404 (asked while research ran)
- Q: Which fields does FLS's Create organisation dialog ask for? → A: Name only. The slug is derived from the name; logos and bio stay in the admin (asked while research ran)
- Q: How much of FLS's organisation handling moves into the panel framework? → A: Full scoping. The framework owns the organisation slug in the URL, the current and accessible organisations, the remembered last organisation and switch handling. The host supplies the model, an accessible-to(user) query and a may-create check (asked up front)
