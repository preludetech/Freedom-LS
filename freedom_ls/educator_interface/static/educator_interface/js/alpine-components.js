document.addEventListener("alpine:init", () => {
    // A setting that either follows a default or overrides it, as a row of
    // radios. The row's radios stay the form's real fields; this component only
    // chooses which parts to show. While the radio whose value is
    // data-inherit-value is checked the row shows its summary and an Override
    // button, which checks the first other radio; while another radio is checked
    // it shows those radios and a Use default button, which checks the inherit
    // radio again. Neither button submits anything. Before the component starts
    // the whole radio group shows, so the row also works without JavaScript.
    Alpine.data("inheritableSetting", () => ({
        enhanced: false,
        inheriting: true,

        init() {
            this.enhanced = true;
            this.sync();
        },

        _inheritRadio() {
            return this.$root.querySelector(
                'input[type="radio"][value="' + this.$root.dataset.inheritValue + '"]',
            );
        },

        sync() {
            this.inheriting = this._inheritRadio().checked;
        },

        override() {
            const radio = this.$root.querySelector(
                'input[type="radio"]:not([value="' + this.$root.dataset.inheritValue + '"])',
            );
            radio.checked = true;
            this.sync();
            // Focus only once Alpine has shown the radios; a hidden element cannot take focus.
            this.$nextTick(() => radio.focus());
        },

        useDefault() {
            const radio = this._inheritRadio();
            radio.checked = true;
            this.sync();
            // Focus only once Alpine has shown the Override button.
            this.$nextTick(() => this.$root.querySelector("[data-override]").focus());
        },

        get showsSummary() {
            return this.enhanced && this.inheriting;
        },

        get showsUseDefault() {
            return this.enhanced && !this.inheriting;
        },

        get showsChoices() {
            return !this.enhanced || !this.inheriting;
        },

        get showsInheritChoice() {
            return !this.enhanced;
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
