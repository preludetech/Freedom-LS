/**
 * Alpine.js CSP-compatible component registrations for public profiles.
 *
 * The @alpinejs/csp build does not support inline JS expressions.
 * All Alpine components must be registered via Alpine.data().
 * Load this script BEFORE the Alpine CSP script.
 */

document.addEventListener("alpine:init", () => {
    // A checkbox that makes other controls of its form not apply, such as
    // "I work here now" for the end date. While it is ticked, the controls
    // named in data-clears (space separated) are cleared and disabled.
    Alpine.data("clearsFields", () => ({
        init() {
            this.sync();
        },
        sync() {
            const checkbox = this.$root;
            for (const name of checkbox.dataset.clears.split(" ")) {
                const control = checkbox.form.elements[name];
                control.disabled = checkbox.checked;
                if (checkbox.checked) control.value = "";
            }
        },
    }));
});
