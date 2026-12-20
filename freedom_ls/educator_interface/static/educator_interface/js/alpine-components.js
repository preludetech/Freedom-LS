document.addEventListener("alpine:init", () => {
    // The lazily loaded attempt paper holds the question a link's #question-…
    // hash names, but the browser looks for that target before the paper
    // arrives. When the first load brings the paper in, scroll the named
    // question into view below the sticky header. A later reload of the paper
    // (a moderated mark, the quick view) leaves the page where it is.
    let questionLinkScrolled = false;
    Alpine.data("questionLinkScroll", () => ({
        init() {
            if (questionLinkScrolled) {
                return;
            }
            questionLinkScrolled = true;
            const id = decodeURIComponent(window.location.hash.slice(1));
            if (!id.startsWith("question-")) {
                return;
            }
            const target = document.getElementById(id);
            if (target === null) {
                return;
            }
            const header = document.querySelector("header.header");
            const offset = header ? header.getBoundingClientRect().height : 0;
            const top = target.getBoundingClientRect().top + window.scrollY;
            window.scrollTo(0, top - offset);
        },
    }));

    // The role radios of the Add member dialog. The cohorts block shows only
    // for a role that is given on cohorts, which each radio announces with
    // its data-needs-cohorts attribute. Choosing a role tells the checklist,
    // which offers only the cohorts that role may be given on.
    Alpine.data("memberRoleChooser", () => ({
        showsCohorts: false,

        init() {
            this.syncRole();
        },

        syncRole() {
            const checked = this.$root.querySelector('input[name="role"]:checked');
            this.showsCohorts = checked !== null && checked.dataset.needsCohorts === "true";
        },

        chooseRole() {
            this.syncRole();
            window.dispatchEvent(new CustomEvent("staff-role-chosen"));
        },
    }));

    // The cohort rows of the Edit roles dialog. Remove takes a row out of the
    // page, so the row's fields are not posted and the role is reviewed as
    // removed. "No cohort roles" shows while no row is left. Add cohort
    // searches the cohorts sent as JSON and adds a row set to Cohort viewer;
    // names are written with x-text only. A ticked organisation role that
    // includes another role, or Cohort admin, says so.
    Alpine.data("roleScreen", () => ({
        serverRows: 0,
        added: [],
        listed: [],
        cohorts: [],
        inclusion: { includers: {}, cohort_admin_includers: [] },
        ticked: [],
        searching: false,
        query: "",

        get isEmpty() {
            return this.serverRows === 0 && this.added.length === 0;
        },

        // The active cohorts matching the typed text that are not already a row.
        get matches() {
            const text = this.query.trim().toLowerCase();
            return this.cohorts.filter(
                (cohort) =>
                    !this.listed.includes(cohort.pk) && cohort.name.toLowerCase().includes(text),
            );
        },

        get reachesEveryCohort() {
            const reaching = this.inclusion.cohort_admin_includers.find((entry) =>
                this.ticked.includes(entry.role),
            );
            return reaching === undefined ? "" : reaching.name;
        },

        init() {
            this.cohorts = JSON.parse(
                document.getElementById(this.$root.dataset.cohortsId).textContent,
            );
            this.inclusion = JSON.parse(
                document.getElementById(this.$root.dataset.inclusionId).textContent,
            );
            this.countRows();
            this.syncTicked();
        },

        countRows() {
            this.serverRows = this.$root.querySelectorAll(
                "[data-cohort-row]:not([data-added-row])",
            ).length;
            this.listed = [
                ...Array.from(
                    this.$root.querySelectorAll('[data-cohort-row]:not([data-added-row]) input[name="cohort"]'),
                ).map((input) => input.value),
                ...this.added.map((cohort) => cohort.pk),
            ];
        },

        removeRow(event) {
            event.currentTarget.closest("[data-cohort-row]").remove();
            this.countRows();
        },

        removeAdded(pk) {
            this.added = this.added.filter((cohort) => cohort.pk !== pk);
            this.countRows();
        },

        toggleSearch() {
            this.searching = !this.searching;
            if (this.searching) {
                this.$nextTick(() => this.$refs.search.focus());
            }
        },

        addCohort(cohort) {
            this.added.push({ pk: cohort.pk, name: cohort.name });
            this.query = "";
            this.searching = false;
            this.countRows();
        },

        syncTicked() {
            this.ticked = Array.from(
                this.$root.querySelectorAll("input[data-org-role]:checked"),
            ).map((input) => input.value);
        },

        // The name of the first ticked role that includes `role`, or "".
        includer(role) {
            const including = (this.inclusion.includers[role] || []).find((entry) =>
                this.ticked.includes(entry.role),
            );
            return including === undefined ? "" : including.name;
        },
    }));

    // The folded part of a staff member's cohort lines in the Staff table. The
    // toggle opens and closes it; the button's text and aria-expanded follow.
    // data-count is the number of cohorts the button offers to show.
    Alpine.data("cohortLineList", () => ({
        open: false,

        toggle() {
            this.open = !this.open;
        },

        get toggleLabel() {
            return this.open
                ? "Show fewer"
                : "Show all " + this.$root.dataset.count + " cohorts";
        },
    }));

    // A cohort checklist. A row shows when its name contains the search text
    // and, in a form with role radios, the chosen role is one of the roles the
    // row is offered for (data-roles). A row that is not offered is also
    // disabled, so it is neither counted nor submitted. In a form with no role
    // radios every row is offered.
    Alpine.data("cohortChecklist", () => ({
        query: "",
        selected: 0,

        get selectedLabel() {
            return this.selected + " selected";
        },

        init() {
            this.filter();
        },

        _chosenRole() {
            const form = this.$root.closest("form");
            if (form.querySelector('input[type="radio"][name="role"]') === null) {
                return null;
            }
            const checked = form.querySelector('input[name="role"]:checked');
            return checked === null ? "" : checked.value;
        },

        filter() {
            const role = this._chosenRole();
            const text = this.query.trim().toLowerCase();
            this.$root.querySelectorAll("[data-cohort-row]").forEach((row) => {
                const offered = role === null || row.dataset.roles.split(" ").includes(role);
                row.querySelector("input").disabled = !offered;
                row.hidden = !offered || !row.dataset.name.includes(text);
            });
            this.count();
        },

        count() {
            this.selected = this.$root.querySelectorAll(
                "[data-cohort-row] input:checked:not(:disabled)",
            ).length;
        },
    }));

    // The email field of the Add staff member dialog as a list-autocomplete
    // combobox. The server swaps in the matching people as role="option"
    // rows; the arrow keys move through them, Enter or a click copies the
    // option's data-email into the posted email field and submits the lookup,
    // and Escape closes the list without closing the dialog (the native
    // dialog closes on Escape unless its default action is prevented). The visible
    // input is the search term (q); the hidden email input is what posts.
    Alpine.data("staffSearchCombobox", () => ({
        expanded: false,
        activeIndex: -1,

        get activeId() {
            const active = this.options()[this.activeIndex];
            return active === undefined ? null : active.id;
        },

        options() {
            return Array.from(
                this.$root.querySelectorAll('[role="option"]:not([aria-disabled])'),
            );
        },

        syncEmail(event) {
            this.$root.querySelector('input[name="email"]').value = event.target.value;
        },

        markActive() {
            this.options().forEach((option, index) => {
                if (index === this.activeIndex) {
                    option.setAttribute("aria-selected", "true");
                    option.scrollIntoView({ block: "nearest" });
                } else {
                    option.removeAttribute("aria-selected");
                }
            });
        },

        onKeydown(event) {
            const count = this.options().length;
            const pressed = event.key;
            if (pressed === "ArrowDown" || pressed === "ArrowUp") {
                if (count === 0) {
                    return;
                }
                event.preventDefault();
                this.expanded = true;
                const step = pressed === "ArrowDown" ? 1 : -1;
                this.activeIndex = (this.activeIndex + step + count) % count;
                this.markActive();
            } else if (pressed === "Enter") {
                const active = this.options()[this.activeIndex];
                if (this.expanded && active !== undefined) {
                    event.preventDefault();
                    this.choose(active);
                }
            } else if (pressed === "Escape" && this.expanded) {
                event.preventDefault();
                event.stopPropagation();
                this.close();
            }
        },

        pick(event) {
            this.choose(event.currentTarget);
        },

        choose(option) {
            const email = option.dataset.email;
            this.$root.querySelector('input[name="q"]').value = email;
            this.$root.querySelector('input[name="email"]').value = email;
            this.close();
            this.$root.closest("form").requestSubmit();
        },

        close() {
            this.expanded = false;
            this.activeIndex = -1;
            this.markActive();
        },

        setStatus(text) {
            this.$refs.status.textContent = text;
        },

        beforeRequest(event) {
            if (event.target.getAttribute("name") === "q") {
                this.setStatus("Searching…");
            }
        },

        afterSwap(event) {
            const results = this.$root.querySelector("#staff-search-results");
            if (event.target !== results) {
                return;
            }
            const count = parseInt(results.dataset.count, 10);
            this.activeIndex = -1;
            this.expanded = count > 0;
            if (results.dataset.state === "prompt") {
                this.setStatus("");
            } else if (count === 0) {
                this.setStatus("No results");
            } else {
                this.setStatus(count + (count === 1 ? " person found" : " people found"));
            }
        },
    }));
});
