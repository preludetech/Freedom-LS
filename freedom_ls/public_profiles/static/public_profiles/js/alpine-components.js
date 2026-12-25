/**
 * Alpine.js CSP-compatible component registrations for public profiles.
 *
 * The @alpinejs/csp build does not support inline JS expressions.
 * All Alpine components must be registered via Alpine.data().
 * Load this script BEFORE the Alpine CSP script.
 */

document.addEventListener("alpine:init", () => {
    // The "I work here now" checkbox. A current job has no end date, so while
    // it is ticked the selects of the date named in data-end-date are cleared
    // and disabled.
    Alpine.data("currentJobToggle", () => ({
        init() {
            this.sync();
        },
        sync() {
            const checkbox = this.$root;
            const name = checkbox.dataset.endDate;
            // A MultiWidget names its selects name_0 and name_1.
            for (const part of [0, 1]) {
                const select = checkbox.form.elements[`${name}_${part}`];
                select.disabled = checkbox.checked;
                if (checkbox.checked) select.value = "";
            }
        },
    }));
});
