// The site runs Alpine's CSP build, which cannot evaluate an inline dispatch
// expression, so each playground button describes its toast in data attributes.
document.addEventListener("alpine:init", () => {
    Alpine.data("toastRaiser", () => ({
        raise(event) {
            const {message, severity, persistent, assertive} = event.currentTarget.dataset;
            window.dispatchEvent(new CustomEvent("show-toast", {
                detail: {
                    message,
                    severity,
                    persistent: persistent !== undefined,
                    assertive: assertive !== undefined,
                },
            }));
        },
    }));
});
