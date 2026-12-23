/**
 * Alpine.js CSP-compatible component registrations for learner_interface.
 *
 * Load this script BEFORE the Alpine CSP script via the
 * alpine_components block.
 */

function clearFieldError(input, errorId) {
    document.getElementById(errorId)?.setAttribute("hidden", "");
    input.removeAttribute("aria-invalid");
    const describedBy = (input.getAttribute("aria-describedby") ?? "")
        .split(/\s+/)
        .filter((id) => id && id !== errorId);
    if (describedBy.length) input.setAttribute("aria-describedby", describedBy.join(" "));
    else input.removeAttribute("aria-describedby");
}

// Busy look shared by the player's steps, the declaration page and the exam runner.
// c-button shows its spinner and loading label for a [data-busy] control; aria-busy
// goes on the region the press is reloading, never on a container that holds
// buttons, so a busy region never makes every button in it spin. Nothing is
// disabled: a disabled submitter would drop out of the posted data.
function setControlBusy(control, region) {
    if (control) control.dataset.busy = "";
    region?.setAttribute("aria-busy", "true");
}

function clearControlsBusy(region) {
    for (const el of document.querySelectorAll("[data-busy]")) {
        el.removeAttribute("aria-disabled");
        delete el.dataset.busy;
    }
    region?.removeAttribute("aria-busy");
}

// How long a pressed control waits for its navigation. No event says the browser
// dropped one (the Stop button, a lost connection), so a page still here after this
// long takes presses again.
const LEAVE_TIMEOUT_MS = 10000;

function stopLeaving(owner, region) {
    clearTimeout(owner.leavingTimer);
    owner.leaving = false;
    clearControlsBusy(region);
}

// `onStay` runs when the page turns out not to have left.
function releaseIfStillHere(owner, region, onStay) {
    clearTimeout(owner.leavingTimer);
    owner.leavingTimer = setTimeout(() => {
        stopLeaving(owner, region);
        onStay?.();
    }, LEAVE_TIMEOUT_MS);
}

// A page that leaves on a press sends it once. The first press marks the control
// busy and sets `owner.leaving`; a repeat is cancelled until LEAVE_TIMEOUT_MS has
// passed.
function startLeaving(owner, event, control, region, onStay) {
    if (owner.leaving) {
        event.preventDefault();
        return;
    }
    owner.leaving = true;
    setControlBusy(control, region);
    releaseIfStillHere(owner, region, onStay);
}

// A page restored from the back/forward cache is the page the learner left
// mid-press: it shows no busy state and takes presses again.
function clearBusyWhenRestored(owner, region) {
    return (event) => {
        if (!event.persisted) return;
        stopLeaving(owner, region);
    };
}

document.addEventListener("alpine:init", () => {
    // Shared between examRunner (owns the beforeunload guard) and examRunnerForm
    // (owns submit). Set true when the user triggers a DELIBERATE in-runner
    // navigation (Next / Previous / Submit / exit) so the beforeunload warning
    // does not fire for it — the warning is only meant to catch accidental
    // leaves (closing the tab, typing a new URL).
    let runnerNavigating = false;

    function armUnloadGuard() {
        runnerNavigating = false;
    }

    const PRESENCE_EVENTS = [
        "pointermove",
        "pointerdown",
        "keydown",
        "wheel",
        "scroll",
        "touchstart",
    ];

    // POSTs to a same-origin URL with the CSRF token the page's <body hx-headers>
    // carries. These are not HTMX requests, so nothing adds the header for them.
    function postJson(url) {
        const headers = JSON.parse(document.body.getAttribute("hx-headers"));
        return fetch(url, {
            method: "POST",
            credentials: "same-origin",
            headers: { "X-CSRFToken": headers["X-CSRFToken"] },
        });
    }

    // m:ss, or h:mm:ss from an hour up. Shared by the countdowns that show a clock.
    function formatClock(seconds) {
        const h = Math.floor(seconds / 3600);
        const m = Math.floor((seconds % 3600) / 60);
        const s = String(seconds % 60).padStart(2, "0");
        if (h > 0) return `${h}:${String(m).padStart(2, "0")}:${s}`;
        return `${m}:${s}`;
    }

    // Set by examRunnerForm the first time the learner edits an answer on this
    // page. Without it the guard fires on a page nobody has touched, warning
    // about unsaved changes that do not exist. Only real interaction raises an
    // input/change event — answers the server pre-filled do not.
    let runnerDirty = false;

    // Revision feedback (learner_interface/partials/revision_feedback.html):
    // takes focus when it is swapped in, so a screen reader reads the result.
    Alpine.data("revisionFeedback", () => ({
        init() {
            this.$el.focus();
        },
    }));

    // Course part expand/collapse (learner_interface/partials/course_minimal_toc.html)
    Alpine.data("coursePart", () => ({
        expanded: false,
        storageKey: null,
        init() {
            // Capture the storage key while $el still refers to the root
            // component element. When toggleExpanded is invoked from the
            // button's x-on:click, $el resolves to the button instead.
            this.storageKey = this.$el.dataset.storageKey || null;
            if (this.storageKey) {
                this.expanded = localStorage.getItem(this.storageKey) === "true";
            }
            // Auto-expand the part that contains the current item, without
            // writing to localStorage — so a part the learner manually
            // collapsed elsewhere keeps its stored state, and this auto-expand
            // does not clobber their choices.
            if (this.$el.dataset.containsCurrent === "true") {
                this.openForCurrent();
            }
            // A page that lists every part open (the reference listing) opens
            // them on load, again without writing to localStorage.
            if (this.$el.dataset.startExpanded === "true") {
                this.expanded = true;
            }
            this.$watch("expanded", () => this._updateUI());
            this.$nextTick(() => this._updateUI());
        },
        // Opens the part because it holds the current item, without writing to
        // localStorage. Also the x-init of a part header a boosted step swaps in
        // out of band when the step enters this part.
        openForCurrent() {
            this.expanded = true;
            this._scrollCurrentIntoView();
        },
        _scrollCurrentIntoView() {
            this.$nextTick(() => {
                const current = this.$root.querySelector('[aria-current="page"]');
                if (current) current.scrollIntoView({ block: "nearest" });
            });
        },
        toggleExpanded() {
            this.expanded = !this.expanded;
            if (this.storageKey) {
                localStorage.setItem(this.storageKey, this.expanded);
            }
        },
        _updateUI() {
            const icon = this.$el.querySelector("[data-toggle-icon]");
            if (icon) icon.hidden = this.expanded;
        },
    }));

    // Course player content region (course_topic.html / course_form.html ...).
    //
    // On load, scroll the current row of the outline panel into view so the
    // learner can see where they are in a long course. Scoped to the outline's
    // own scroll container (block: "nearest"), so it nudges only that panel,
    // never the main content.
    //
    // It deliberately does NOT move focus to the heading: each player item is a
    // full page load, so the browser already lands at the top and assistive
    // tech reads from there. Programmatic heading focus added no real benefit
    // while forcing a visible focus ring and a scroll jump on every navigation.
    Alpine.data("coursePlayer", () => ({
        init() {
            this.$nextTick(() => {
                const current = document.querySelector(
                    '[aria-label="Course outline"] [aria-current="page"]',
                );
                if (current) current.scrollIntoView({ block: "nearest" });
            });
        },
    }));

    // playerSteps — lives on #player-status, which no boosted swap replaces.
    //
    // Busy state: a boosted request from a player control marks the control that
    // sent it busy (data-busy, aria-disabled) and #interface-main aria-busy, and
    // announces "Loading" through its own live-region text. c-button shows its
    // spinner and loading label from data-busy. Nothing is disabled: a disabled
    // submitter would drop out of the posted data, and the learning-time Next
    // keeps its own disabled state. htmx fires afterRequest for a success, an
    // error response, a network error, an abort and a timeout, so it is the one
    // event that clears the state. hx-sync="#player-status:drop" on the boost
    // wrapper sends nothing for a press made while a step is in flight.
    //
    // A step swaps the outline's rows in place, so by the time the request ends
    // the pressed element may have left the document, and htmx then fires
    // afterRequest on some other element. The request is matched by its XHR,
    // kept from the start, not by the element.
    //
    // Focus: after an outline link swaps the player, focuses #main-content so a
    // keyboard or screen-reader user lands on the new page. Previous, Next and
    // mark-complete keep the focus handling they already have; only a request
    // that began inside the outline moves it. Whether a player request began in the
    // outline is read when it starts, for the same reason, and its XHR is kept so
    // that no other request on the page (a badge poll) stands in for it.
    Alpine.data("playerSteps", () => ({
        outlineXhr: null,
        requestXhr: null,
        _inPlayerNav(elt) {
            return Boolean(elt && elt.closest && elt.closest('[hx-sync="#player-status:drop"]'));
        },
        _inOutline(elt) {
            return Boolean(elt.closest('#course-toc-region, nav[aria-label="Reference topics"]'));
        },
        markBusy(event) {
            if (!this._inPlayerNav(event.detail.elt)) return;
            this.outlineXhr = this._inOutline(event.detail.elt) ? event.detail.xhr : null;
            this.requestXhr = event.detail.xhr;
            // The control that sent the request: a form's submitter, else the element itself.
            const triggering = event.detail.requestConfig?.triggeringEvent;
            const control = triggering?.submitter ?? event.detail.elt;
            control.setAttribute("aria-disabled", "true");
            setControlBusy(control, document.getElementById("interface-main"));
            this.$el.textContent = "Loading";
        },
        clearBusy(event) {
            if (!this.requestXhr || event.detail.xhr !== this.requestXhr) return;
            this.requestXhr = null;
            clearControlsBusy(document.getElementById("interface-main"));
            this.$el.textContent = "";
        },
        focusMainAfterOutlineStep(event) {
            if (!this.outlineXhr || event.detail.xhr !== this.outlineXhr) return;
            this.outlineXhr = null;
            const main = document.getElementById("main-content");
            if (main) main.focus({ preventScroll: true });
        },
    }));

    // -------------------------------------------------------------------------
    // Exam runner components
    // -------------------------------------------------------------------------

    // examRunner — root component for the exam runner page.
    //
    // Responsibilities:
    //   - Adds a best-effort `beforeunload` warning while the runner is active
    //     (desktop only; mobile browsers do not reliably fire this event).
    //     IMPORTANT: never call Django endpoints from beforeunload — only
    //     e.preventDefault(). Server-side cleanup at next visit is the real
    //     safety net.
    //   - Focuses the page heading ([data-runner-page-heading]) on load so
    //     screen readers announce page context immediately after navigation.
    Alpine.data("examRunner", () => ({
        _unloadHandler: null,
        _navHandler: null,
        init() {
            // Warn only on accidental leaves that would lose work — skip
            // deliberate in-runner navigation, which sets runnerNavigating (see
            // below + submit()), and skip a page the learner has not edited.
            this._unloadHandler = (e) => {
                if (runnerNavigating || !runnerDirty) return;
                e.preventDefault();
            };
            window.addEventListener("beforeunload", this._unloadHandler);

            // Mark deliberate in-runner navigations so the beforeunload guard
            // does not fire for them. Capture phase so the flag is set before
            // the navigation begins. Covers Next, Leave and submit and Leave and
            // save (form submits) and Previous (an anchor click).
            // The programmatic Submit path goes through examRunnerForm.submit(),
            // which sets the flag directly (form.submit() fires no submit event).
            this._navHandler = (e) => {
                if (e.type === "submit") {
                    runnerNavigating = true;
                    return;
                }
                if (e.target.closest && e.target.closest("a[href]")) {
                    runnerNavigating = true;
                }
            };
            document.addEventListener("submit", this._navHandler, true);
            document.addEventListener("click", this._navHandler, true);

            // Focus the page heading for screen reader context on page load.
            this.$nextTick(() => {
                const heading = document.querySelector("[data-runner-page-heading]");
                if (heading) heading.focus();
            });
        },
        destroy() {
            if (this._unloadHandler) {
                window.removeEventListener("beforeunload", this._unloadHandler);
                this._unloadHandler = null;
            }
            if (this._navHandler) {
                document.removeEventListener("submit", this._navHandler, true);
                document.removeEventListener("click", this._navHandler, true);
                this._navHandler = null;
            }
            runnerNavigating = false;
            runnerDirty = false;
        },
    }));

    // confirmDialog — shared focus-trap factory backing the exit and submit
    // dialogs. Both examExitDialog and examRunnerForm delegate to this
    // pattern: open state, focus trap, focus return to trigger, Escape-to-close.
    //
    // Template usage:
    //   x-data="examExitDialog"  or  x-data="examRunnerForm"
    //
    // Public API shared by both:
    //   open          — boolean; bind x-show on dialog panel, x-cloak on panel
    //   _triggerEl    — element that opened the dialog; focus returns here on close
    //   _focusTrap    — internal keydown handler; cleaned up on close/destroy
    //
    // Internal helper (inlined into each concrete component below).
    function makeConfirmDialog(extraProps) {
        return () => ({
            open: false,
            _triggerEl: null,
            _focusTrap: null,
            _trapEl: null,

            _openDialog(triggerEl) {
                this._triggerEl = triggerEl || null;
                this.open = true;
                this.$nextTick(() => {
                    // Scope focus to the dialog panel, not the whole component.
                    // examRunnerForm wraps the entire runner, so trapping on
                    // $el would span every runner control; the panel ref keeps
                    // the trap inside the open dialog. Falls back to $el for any
                    // dialog without the ref.
                    const panel = this.$refs.dialogPanel || this.$el;
                    this._trapEl = panel;
                    const focusable = Array.from(
                        panel.querySelectorAll(
                            'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
                        )
                    );
                    if (focusable.length) focusable[0].focus();
                    this._focusTrap = (e) => {
                        if (e.key !== "Tab") return;
                        const first = focusable[0];
                        const last = focusable[focusable.length - 1];
                        if (e.shiftKey && document.activeElement === first) {
                            e.preventDefault();
                            last.focus();
                        } else if (!e.shiftKey && document.activeElement === last) {
                            e.preventDefault();
                            first.focus();
                        }
                    };
                    panel.addEventListener("keydown", this._focusTrap);
                });
            },

            _closeDialog() {
                this.open = false;
                if (this._focusTrap) {
                    (this._trapEl || this.$el).removeEventListener(
                        "keydown",
                        this._focusTrap
                    );
                    this._focusTrap = null;
                    this._trapEl = null;
                }
                if (this._triggerEl) {
                    this._triggerEl.focus();
                    this._triggerEl = null;
                }
            },

            destroy() {
                this._closeDialog();
            },

            ...extraProps,
        });
    }

    // examExitDialog — exit confirmation dialog (top-bar X button).
    //
    // Template wires:
    //   x-data="examExitDialog" on the wrapper that contains the trigger + panel
    //   x-on:click="showExit"   on the exit (X) button; pass $el as the trigger
    //   x-on:click="dismiss"    on the "Keep going" / cancel button
    //   x-on:keydown.escape.window="dismiss"  on the dialog panel
    //   x-show="open"  x-cloak  on the dialog panel
    //
    // The confirm actions need no Alpine method. "Leave and save" and "Leave and
    // submit" are submit buttons associated to the runner page form via
    // form="runner-page-form" and retargeted with formaction, so the page's
    // answers are posted with the exit rather than discarded.
    Alpine.data("examExitDialog", makeConfirmDialog({
        showExit(triggerEl) {
            this._openDialog(triggerEl);
        },
        dismiss() {
            this._closeDialog();
        },
    }));

    // examRunnerForm — wraps the whole runner body on every page. It owns two
    // things:
    //   1. A live "answered" tally (answeredCount) shown in the top bar and the
    //      submit modal. Persisted answers on OTHER pages come from the server as
    //      data-answered-base; answers on the CURRENT page are counted live from
    //      the DOM and added on every input/change.
    //   2. The final-page review/submit confirmation dialog (built on the shared
    //      makeConfirmDialog focus-trap pattern). The dialog panel is only
    //      rendered on the final page, but the component wraps every page so the
    //      top-bar tally is live everywhere.
    //
    // Template wires:
    //   x-data="examRunnerForm"  data-answered-base="{N}"  on the runner wrapper
    //   x-text="answeredCount"   on the top-bar count and the modal count
    //   x-ref="pageForm"         on the <form> holding this page's questions
    //   x-on:click="openSubmitDialog"  on the final-page "Next" button
    //   x-ref="nextButton"       on the footer "Next" button, every page
    //   x-on:click.prevent="pressNext"  on the hidden first submit button Enter clicks
    //   x-on:click="closeSubmitDialog" on "Go back and review" / close
    //   x-on:keydown.escape.window="closeSubmitDialog"  on the dialog panel
    //   x-show="open"  x-cloak  on the dialog panel
    //   x-on:click="submit($refs.pageForm)"  x-bind:disabled="submitting"  on Submit
    //   x-ref="submitButton"     on Submit (marked busy where it calls form.submit())
    //   x-on:click="markBusy"    on Previous and each page dot
    Alpine.data("examRunnerForm", makeConfirmDialog({
        submitting: false,
        leaving: false,
        leavingTimer: null,
        answeredCount: 0,
        _answeredBase: 0,
        _formEl: null,
        _recompute: null,
        _onEdit: null,
        _onPageShow: null,
        _onSubmit: null,

        init() {
            const base = parseInt(this.$el.dataset.answeredBase || "0", 10);
            this._answeredBase = Number.isNaN(base) ? 0 : base;
            this._formEl = this.$refs.pageForm || null;
            this._recompute = () => {
                this.answeredCount = this._answeredBase + this._countAnsweredOnPage();
            };
            this._recompute();
            // Separate from _recompute, which also runs on load and would arm
            // the unsaved-changes guard before the learner has done anything.
            this._onEdit = () => {
                runnerDirty = true;
            };
            // Intermediate pages advance through a native submit button, which the
            // browser validates — except for checkbox groups, which it cannot.
            this._onSubmit = (event) => {
                // "Leave and submit" submits this same form, retargeted at the
                // exit endpoint and carrying formnovalidate. Leaving scores the
                // attempt as it stands, so the required-checkbox gate — the JS
                // stand-in for validation HTML cannot express — must let it past.
                if (!event.submitter?.formNoValidate && this._revealMissingCheckboxGroups()) {
                    event.preventDefault();
                    // The examRunner listener runs in the capture phase, so it has
                    // already flagged this as a deliberate navigation. Nothing is
                    // navigating, so re-arm the unsaved-changes guard.
                    runnerNavigating = false;
                    return;
                }
                // Busy is set on the submit event, not on the click: a click the
                // browser's own validation or the checkbox gate above stops would
                // leave the button busy with nothing navigating.
                startLeaving(this, event, event.submitter, this._formEl, armUnloadGuard);
            };
            if (this._formEl) {
                this._formEl.addEventListener("input", this._recompute);
                this._formEl.addEventListener("change", this._recompute);
                this._formEl.addEventListener("input", this._onEdit);
                this._formEl.addEventListener("change", this._onEdit);
                this._formEl.addEventListener("submit", this._onSubmit);
            }

            // Re-enable the Submit button if the page is restored from the
            // bfcache (e.g. back button), which does not re-run init().
            // Without this the button could come back disabled from a prior
            // submit attempt. Also clear the nav flag so the beforeunload
            // guard is armed again on the restored page, and any busy look.
            const clearBusy = clearBusyWhenRestored(this, this._formEl);
            this._onPageShow = (event) => {
                this.submitting = false;
                runnerNavigating = false;
                clearBusy(event);
            };
            window.addEventListener("pageshow", this._onPageShow);
        },

        destroy() {
            if (this._formEl && this._recompute) {
                this._formEl.removeEventListener("input", this._recompute);
                this._formEl.removeEventListener("change", this._recompute);
                this._formEl.removeEventListener("input", this._onEdit);
                this._formEl.removeEventListener("change", this._onEdit);
                this._formEl.removeEventListener("submit", this._onSubmit);
            }
            if (this._onPageShow) {
                window.removeEventListener("pageshow", this._onPageShow);
                this._onPageShow = null;
            }
            clearTimeout(this.leavingTimer);
            this._closeDialog();
        },

        // Count questions on this page that have an answer. Inputs are grouped by
        // name (question_{id}) so a radio/checkbox option group counts once.
        _countAnsweredOnPage() {
            if (!this._formEl) return 0;
            const groups = {};
            this._formEl
                .querySelectorAll(
                    'input[name^="question_"], textarea[name^="question_"], select[name^="question_"]'
                )
                .forEach((el) => {
                    (groups[el.name] ||= []).push(el);
                });
            let count = 0;
            Object.values(groups).forEach((els) => {
                const answered = els.some((el) => {
                    if (el.type === "radio" || el.type === "checkbox") {
                        return el.checked;
                    }
                    return el.value.trim() !== "";
                });
                if (answered) count += 1;
            });
            return count;
        },

        // A required checkbox question is answered when at least one option in its
        // group is ticked. `required` on each input would demand ALL of them, so
        // the inputs carry data-required instead and the group is checked here.
        // Reveals the per-question message on every offending group, scrolls to
        // the first, and reports whether any group was missing.
        _revealMissingCheckboxGroups() {
            if (!this._formEl) return false;
            const groups = {};
            this._formEl
                .querySelectorAll('input[type="checkbox"][data-required]')
                .forEach((el) => {
                    (groups[el.name] ||= []).push(el);
                });
            const missing = Object.values(groups).filter(
                (els) => !els.some((el) => el.checked)
            );
            this._formEl
                .querySelectorAll("[data-checkbox-required-message]")
                .forEach((el) => { el.hidden = true; });
            missing.forEach((els) => {
                const message = els[0]
                    .closest("fieldset")
                    ?.querySelector("[data-checkbox-required-message]");
                if (message) message.hidden = false;
            });
            if (missing.length > 0) {
                missing[0][0].closest("fieldset")?.scrollIntoView({ block: "center" });
            }
            return missing.length > 0;
        },

        openSubmitDialog(triggerEl) {
            // Enforce required answers before opening the submit dialog, matching
            // the intermediate-page "Next" buttons (real type=submit, which the
            // browser validates). Validating here — while the form is still
            // visible — surfaces the browser's validation UI on the offending
            // field, instead of after the modal backdrop has covered it.
            // reportValidity() only blocks on fields marked `required`, so
            // optional/survey questions are unaffected. This is the only gate on
            // the dialog path: Submit calls formEl.submit(), which fires no
            // submit event and skips HTML validation entirely.
            const form = this.$refs.pageForm;
            if (form && typeof form.reportValidity === "function" && !form.reportValidity()) {
                return;
            }
            if (this._revealMissingCheckboxGroups()) {
                return;
            }
            this._openDialog(triggerEl);
        },
        closeSubmitDialog() {
            this._closeDialog();
        },
        pressNext() {
            this.$refs.nextButton.click();
        },

        // Previous and the page dots are links: the first press marks the link busy,
        // a repeat press is cancelled. Next and the Leave buttons are submit buttons
        // and are marked on the form's submit event. A press that opens the link in a
        // new tab or window, or downloads it, leaves this page usable.
        markBusy(event) {
            if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            startLeaving(this, event, event.currentTarget, this._formEl, armUnloadGuard);
        },

        // Guard against double-submit on slow networks.
        // formEl is the <form> element passed from the template via $refs.
        submit(formEl) {
            if (this.submitting) return;
            this.submitting = true;
            // Deliberate submit — suppress the beforeunload "Leave site?" prompt.
            // form.submit() fires no submit event, so the examRunner capture
            // listener cannot catch this path; set the flag directly.
            runnerNavigating = true;
            setControlBusy(this.$refs.submitButton, formEl);
            releaseIfStillHere(this, formEl, () => {
                this.submitting = false;
                armUnloadGuard();
            });
            formEl.submit();
        },
    }));

    // attemptCountdown — the wait before the next sitting at an attempt-limited quiz.
    //
    // Usage:
    //   x-data="attemptCountdown"  data-remaining-seconds="{N}"  data-button-id="{id}"
    //   on the form that holds the disabled button and the "Opens in" status. The
    //   button is found by id.
    //
    // The deadline is set once from the server's remaining seconds, never from a
    // clock time, so a browser clock that disagrees with the server cannot enable
    // the button early. The server checks every start again whatever this shows.
    Alpine.data("attemptCountdown", () => ({
        text: "",
        waiting: true,
        open: false,
        announcement: "",
        _deadline: 0,
        _buttonId: "",
        _interval: null,
        _onVisibility: null,
        init() {
            this._buttonId = this.$el.dataset.buttonId;
            this._deadline = Date.now() + Number(this.$el.dataset.remainingSeconds) * 1000;
            this._onVisibility = () => {
                if (!document.hidden) this.tick();
            };
            document.addEventListener("visibilitychange", this._onVisibility);
            this.tick();
            this._interval = setInterval(() => this.tick(), 1000);
        },
        tick() {
            const left = Math.max(0, Math.ceil((this._deadline - Date.now()) / 1000));
            this.text = formatClock(left);
            if (left === 0 && this.waiting) this._openUp();
        },
        _openUp() {
            this.waiting = false;
            this.open = true;
            clearInterval(this._interval);
            const button = document.getElementById(this._buttonId);
            if (button) {
                button.removeAttribute("disabled");
                // The wait is over, so its sentence must stop describing the button.
                button.removeAttribute("aria-describedby");
            }
            this.announcement = "You can try again now.";
        },
        destroy() {
            clearInterval(this._interval);
            document.removeEventListener("visibilitychange", this._onVisibility);
        },
    }));

    // examCountdown — the timed quiz's countdown, and the browser's submit at 0:00.
    //
    // Usage:
    //   x-data="examCountdown"  data-remaining-seconds="{N}"  data-time-up-url="{url}"
    //   on the top bar container. data-five-minute-text and data-one-minute-text
    //   turn on the 5 and 1 minute warnings: each is raised once as a persistent
    //   warning toast, the 1 minute one in the assertive region and in place of the
    //   5 minute one. data-sitting="{id}" and x-on:toast-closed.window="rememberClosed"
    //   keep a warning the learner closed from returning on the sitting's later pages.
    //
    // The server decides when time is up; this only posts the open page to the
    // time-up URL once the countdown reaches zero. A page restored from the
    // back/forward cache is reloaded so the server's clock is read again.
    Alpine.data("examCountdown", () => ({
        text: "",
        submitted: false,
        _fiveMinuteRaised: false,
        _oneMinuteRaised: false,
        _startRemaining: 0,
        _timeUpUrl: "",
        _perfStart: 0,
        _dateStart: 0,
        _interval: null,
        _onVisibility: null,
        _onPageShow: null,
        init() {
            this._startRemaining = Number(this.$el.dataset.remainingSeconds);
            this._timeUpUrl = this.$el.dataset.timeUpUrl;
            this._perfStart = performance.now();
            this._dateStart = Date.now();
            this._onVisibility = () => this.tick();
            this._onPageShow = (e) => {
                if (e.persisted) window.location.reload();
                else this.tick();
            };
            document.addEventListener("visibilitychange", this._onVisibility);
            window.addEventListener("pageshow", this._onPageShow);
            this.tick();
            this._interval = setInterval(() => this.tick(), 1000);
        },
        // The larger of the two clock deltas, so neither a changed device clock
        // nor a suspended tab hides lost time.
        remaining() {
            const elapsed = Math.max(
                performance.now() - this._perfStart,
                Date.now() - this._dateStart,
            ) / 1000;
            return Math.max(0, this._startRemaining - elapsed);
        },
        // One clock read decides both the text and the submit.
        tick() {
            const left = this.remaining();
            this.text = formatClock(Math.floor(left));
            this._warn(left);
            if (left <= 0 && !this.submitted) this.submitTimeUp();
        },
        // Each warning is raised once per page. A page resumed under a threshold
        // raises the warning on load, unless the learner closed it in this sitting.
        _warn(left) {
            if (left <= 300 && left > 60 && !this._fiveMinuteRaised) {
                this._fiveMinuteRaised = true;
                if (this.$root.dataset.fiveMinuteText) this._raiseWarning("fiveMinuteText", false);
            }
            if (left <= 60 && !this._oneMinuteRaised) {
                this._fiveMinuteRaised = true;
                this._oneMinuteRaised = true;
                if (this.$root.dataset.oneMinuteText) this._raiseWarning("oneMinuteText", true);
            }
        },
        // Deferred a tick so a warning raised on load finds the toast host listening.
        _raiseWarning(textKey, assertive) {
            if (this._closedWarnings().includes(textKey)) return;
            const message = this.$root.dataset[textKey];
            this.$nextTick(() => {
                window.dispatchEvent(new CustomEvent("show-toast", {
                    detail: {
                        message,
                        severity: "warning",
                        persistent: true,
                        assertive,
                        key: textKey,
                        replaces: textKey === "oneMinuteText" ? "fiveMinuteText" : undefined,
                    },
                }));
            });
        },
        // Only the latest sitting is kept, so the entry never grows.
        _closedWarnings() {
            let saved;
            try {
                saved = JSON.parse(localStorage.getItem("quiz-warnings-closed") || "{}");
            } catch {
                // Storage is blocked: warn again rather than stop the countdown.
                return [];
            }
            return saved.sitting === this.$root.dataset.sitting ? saved.closed : [];
        },
        rememberClosed(event) {
            const closed = [...this._closedWarnings(), event.detail.key];
            localStorage.setItem(
                "quiz-warnings-closed",
                JSON.stringify({sitting: this.$root.dataset.sitting, closed}),
            );
        },
        submitTimeUp() {
            this.submitted = true;
            // Stops the beforeunload guard; form.submit() fires no submit event,
            // so the required-answer check does not run either.
            runnerNavigating = true;
            const form = document.getElementById("runner-page-form");
            form.action = this._timeUpUrl;
            const flag = document.createElement("input");
            flag.type = "hidden";
            flag.name = "time_up";
            flag.value = "1";
            form.appendChild(flag);
            form.submit();
        },
        destroy() {
            clearInterval(this._interval);
            document.removeEventListener("visibilitychange", this._onVisibility);
            window.removeEventListener("pageshow", this._onPageShow);
        },
    }));

    // learningTimeLeft — the "Time left" status beside a topic's disabled forward button.
    //
    // Usage: x-data="learningTimeLeft"  data-seconds-left="{N}"  x-show="waiting"
    //   x-on:learning-time-tick.window="onTick($event.detail)"  with x-text="text" inside.
    //   The status sits in the player footer, outside the presenceClock root, so it
    //   hears the clock's learning-time-tick window event instead of sharing its scope.
    Alpine.data("learningTimeLeft", () => ({
        text: "",
        waiting: true,
        init() {
            this.text = formatClock(Number(this.$el.dataset.secondsLeft));
        },
        onTick(detail) {
            this.text = formatClock(detail.secondsLeft);
            this.waiting = detail.waiting;
        },
    }));

    // presenceClock — the page's presence rule: tells the server the learner is still
    // interacting, warns when the rule is about to lapse, and exits the learner when it does.
    //
    // Usage:
    //   x-data="presenceClock"  data-ping-url="{url}"
    //   rendered only on an enforced or recording page, so a boosted swap to any
    //   other page removes it and destroy() runs.
    //
    //   With data-timeout-seconds="{N}"  data-warning-seconds="{N}"  data-exit-url="{url}"
    //   the page has a presence rule: the template holds the dialog (x-ref="dialog")
    //   and binds text, leaving, counting, stillHere and onCancel. Without them the
    //   clock only pings: the page records learning time (data-recording).
    //
    //   With data-learning-seconds-left="{N}"  data-learning-required-seconds="{N}"
    //   data-learning-cap-seconds="{N}"  data-button-id="{id}"  data-button-label="{text}"
    //   the page also counts down the learning time a topic still needs. The template
    //   binds learningWaiting, learningLeftText, learningSpentText and
    //   learningAnnouncement, and the page footer's learningTimeLeft hears each tick
    //   as a learning-time-tick window event. The count runs only while the last interaction is
    //   within the cap, and the server's number from a ping is the truth: the button,
    //   found by id in the page footer, is enabled only when the server says 0.
    //
    // Trusted pointer, key, wheel, scroll and touch events each reset the clock and
    // ask for a ping. Pings are throttled leading and trailing over a window
    // of min(timeout / 4, 5 s): the server stamps its own time when a ping
    // arrives, so a wider window would let its clock run further ahead of the
    // learner's last interaction.
    //
    // The clock is elapsed time, not a tick count, and takes the larger of the
    // performance and wall clock deltas, so a suspended tab or a changed device
    // clock cannot hide lost time. The server decides: the exit URL answers with
    // the exit or with how many seconds the page really has left.
    Alpine.data("presenceClock", () => ({
        text: "",
        announcement: "",
        leaving: false,
        learningWaiting: false,
        learningLeftText: "",
        learningSpentText: "",
        learningAnnouncement: "",
        _hasTimeout: false,
        _recording: false,
        _learningLeft: 0,
        _learningRequired: 0,
        _learningCap: 0,
        _learningTimer: null,
        _learningTickedAt: null,
        _learningConfirming: false,
        _announced: false,
        _onBlur: null,
        _timeoutSeconds: 0,
        _warningSeconds: 0,
        _lastInteraction: null,
        _pingUrl: "",
        _exitUrl: "",
        _windowMs: 0,
        _windowTimer: null,
        _pending: false,
        _tickTimer: null,
        _returnFocus: null,
        _keyInProgress: false,
        _closeOnKeyup: null,
        _onInteraction: null,
        _onVisibility: null,
        _onPageShow: null,
        get counting() {
            return !this.leaving;
        },
        init() {
            const data = this.$el.dataset;
            this._hasTimeout = "timeoutSeconds" in data;
            this._recording = "recording" in data;
            this._timeoutSeconds = Number(data.timeoutSeconds);
            this._warningSeconds = Number(data.warningSeconds);
            this._pingUrl = data.pingUrl;
            this._exitUrl = data.exitUrl;
            this._windowMs = this._hasTimeout
                ? Math.min(this._timeoutSeconds / 4, 5) * 1000
                : 5000;
            this._lastInteraction = { perf: performance.now(), date: Date.now() };
            this._onInteraction = (event) => this._interact(event);
            for (const name of PRESENCE_EVENTS) {
                document.addEventListener(name, this._onInteraction, {
                    capture: true,
                    passive: true,
                });
            }
            this._onVisibility = () => this.tick();
            // A page restored from the back/forward cache asks the server again.
            this._onPageShow = (event) => {
                if (event.persisted) {
                    runnerNavigating = true;
                    window.location.reload();
                } else this.tick();
            };
            // A click into an iframe never reaches the document's listeners; the
            // window loses focus to the frame instead, and that counts once.
            this._onBlur = () => {
                if (document.activeElement && document.activeElement.tagName === "IFRAME") {
                    this._interact({ isTrusted: true });
                }
            };
            document.addEventListener("visibilitychange", this._onVisibility);
            window.addEventListener("pageshow", this._onPageShow);
            window.addEventListener("blur", this._onBlur);
            this.tick();
            if (this._hasTimeout) {
                this._tickTimer = setInterval(() => this.tick(), 1000);
            }
            if ("learningSecondsLeft" in data) {
                this._learningLeft = Number(data.learningSecondsLeft);
                this._learningRequired = Number(data.learningRequiredSeconds);
                this._learningCap = Number(data.learningCapSeconds);
                this._learningTickedAt = { perf: performance.now(), date: Date.now() };
                this.learningWaiting = true;
                this._refreshLearningTexts();
                this._learningTimer = setInterval(() => this._learningTick(), 1000);
            }
        },
        // One second of the learning-time count. Time counts only while the last
        // interaction is within the cap, and the same larger-of-two-clocks delta as
        // remaining() keeps a suspended tab from hiding lost time.
        _learningTick() {
            if (!this.learningWaiting) return;
            const elapsed =
                Math.max(
                    performance.now() - this._learningTickedAt.perf,
                    Date.now() - this._learningTickedAt.date,
                ) / 1000;
            this._learningTickedAt = { perf: performance.now(), date: Date.now() };
            const sinceInteraction =
                Math.max(
                    performance.now() - this._lastInteraction.perf,
                    Date.now() - this._lastInteraction.date,
                ) / 1000;
            if (sinceInteraction <= this._learningCap) {
                this._learningLeft -= elapsed;
            }
            this._refreshLearningTexts();
            // The server decides, so a count that reaches zero asks it once.
            // The ask is a check, not an interaction, so it opens no new window.
            if (this._learningLeft <= 0 && !this._learningConfirming) {
                this._learningConfirming = true;
                this._ping(true);
            }
        },
        _refreshLearningTexts() {
            const left = Math.max(0, Math.ceil(this._learningLeft));
            this.learningLeftText = this._formatLearningDuration(left);
            this.learningSpentText = this._formatLearningDuration(
                this._learningRequired - left,
            );
            window.dispatchEvent(
                new CustomEvent("learning-time-tick", {
                    detail: { secondsLeft: left, waiting: this.learningWaiting },
                }),
            );
        },
        // The server's number replaces the count; 0 or null (the minimum is gone)
        // opens the button. Once open, the count never runs again, so the
        // announcement is made once.
        _syncLearning(left) {
            this._learningConfirming = false;
            if (left !== null && left > 0) {
                this._learningLeft = left;
                this._refreshLearningTexts();
                return;
            }
            this.learningWaiting = false;
            window.dispatchEvent(
                new CustomEvent("learning-time-tick", {
                    detail: { secondsLeft: 0, waiting: false },
                }),
            );
            clearInterval(this._learningTimer);
            this._learningTimer = null;
            const button = document.getElementById(this.$el.dataset.buttonId);
            if (button) {
                button.removeAttribute("disabled");
                // The sentence is hidden now, so it must stop describing the button.
                button.removeAttribute("aria-describedby");
            }
            this.learningAnnouncement = `${this.$el.dataset.buttonLabel} is now available.`;
        },
        // Matches the server's learning_duration_text filter: seconds below a
        // minute, minutes and seconds from a minute up to an hour, hours and
        // minutes (no seconds) from an hour up.
        _formatLearningDuration(seconds) {
            const whole = seconds < 3600 ? seconds : seconds - (seconds % 60);
            const parts = [];
            for (const [value, unit] of [
                [Math.floor(whole / 3600), "hour"],
                [Math.floor((whole % 3600) / 60), "minute"],
                [whole % 60, "second"],
            ]) {
                if (value) parts.push(`${value} ${unit}${value === 1 ? "" : "s"}`);
            }
            return parts.join(" ") || "0 seconds";
        },
        remaining() {
            const elapsed =
                Math.max(
                    performance.now() - this._lastInteraction.perf,
                    Date.now() - this._lastInteraction.date,
                ) / 1000;
            return this._timeoutSeconds - elapsed;
        },
        // One clock read decides the text, the dialog and the exit.
        tick() {
            if (!this._hasTimeout || this.leaving) return;
            const left = this.remaining();
            this.text = formatClock(Math.max(0, Math.ceil(left)));
            if (left <= 0) {
                // A tab that comes back already past zero exits without a dialog.
                this._exit();
            } else if (left <= this._warningSeconds) {
                this._openDialog();
                this._announce(left);
            }
        },
        _interact(event) {
            if (!event.isTrusted || this.leaving) return;
            this._keyInProgress = event.type === "keydown";
            this._reset();
            this._keyInProgress = false;
        },
        // Restarts the clock. When the dialog was open the server may already be
        // close to its own lapse, so the ping goes at once, not on the throttle.
        _reset() {
            this._lastInteraction = { perf: performance.now(), date: Date.now() };
            this._announced = false;
            this.announcement = "";
            if (this._closeDialog()) this._ping();
            else this._requestPing();
        },
        stillHere() {
            if (!this.leaving) this._reset();
        },
        onCancel(event) {
            event.preventDefault();
            if (!this.leaving) this._reset();
        },
        _openDialog() {
            const dialog = this.$refs.dialog;
            if (dialog.open) return;
            this._returnFocus = document.activeElement;
            if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
            // The warning must not stack under an open sidebar sheet. The
            // non-modal desktop column is not a sheet and stays open.
            for (const panel of document.querySelectorAll("dialog.side-panel-dialog:modal")) {
                panel.close();
            }
            dialog.showModal();
        },
        // Said once, when twenty seconds remain; the timer text is not live.
        _announce(left) {
            if (this._announced || left > 20 || !this.$refs.dialog.open) return;
            this._announced = true;
            this.announcement = `We'll ${
                this.$el.dataset.exit === "logout"
                    ? "sign you out"
                    : "take you back to your dashboard"
            } in ${Math.ceil(left)} seconds unless you carry on.`;
        },
        _closeDialog() {
            const dialog = this.$refs.dialog;
            if (!dialog || !dialog.open) return false;
            if (this._keyInProgress) {
                // Closing moves focus back to the earlier element, and an Enter
                // key press still in flight would then click it. The dialog
                // closes when the key is released instead.
                if (!this._closeOnKeyup) {
                    this._closeOnKeyup = () => {
                        this._closeOnKeyup = null;
                        this._closeDialog();
                    };
                    document.addEventListener("keyup", this._closeOnKeyup, {
                        once: true,
                        capture: true,
                    });
                }
                return true;
            }
            dialog.close();
            if (this._returnFocus && this._returnFocus.isConnected) {
                this._returnFocus.focus();
            }
            this._returnFocus = null;
            return true;
        },
        _exit() {
            this.leaving = true;
            postJson(this._exitUrl)
                .then((response) => {
                    if (!response.ok) throw new Error("exit refused");
                    return response.json();
                })
                .then((body) => {
                    if (body.redirect) {
                        // A deliberate leave: no "Leave site?" prompt.
                        runnerNavigating = true;
                        window.location.assign(body.redirect);
                    } else if (body.seconds_left === null) {
                        this._closeDialog();
                        this.destroy();
                    } else {
                        this._rearm(body.seconds_left);
                    }
                })
                // The server decides, so a page that cannot reach it asks by reloading.
                .catch(() => {
                    runnerNavigating = true;
                    window.location.reload();
                });
        },
        // Sets the clock so remaining() is the server's number.
        _rearm(secondsLeft) {
            const elapsedMs = (this._timeoutSeconds - secondsLeft) * 1000;
            this._lastInteraction = {
                perf: performance.now() - elapsedMs,
                date: Date.now() - elapsedMs,
            };
            this.leaving = false;
            this._closeDialog();
            this.tick();
        },
        // The first interaction after a quiet window pings at once and opens the
        // window; interactions inside it set a flag, and a window that closes
        // with the flag set sends one more ping and opens a new window.
        _requestPing() {
            if (this._windowTimer !== null) {
                this._pending = true;
                return;
            }
            this._ping();
            this._windowTimer = setTimeout(() => {
                this._windowTimer = null;
                if (this._pending) {
                    this._pending = false;
                    this._requestPing();
                }
            }, this._windowMs);
        },
        _ping(check = false) {
            postJson(check ? `${this._pingUrl}?check=1` : this._pingUrl)
                .then((response) => response.json())
                .then((body) => {
                    if (body.redirect) {
                        // The server found the record already lapsed and exited.
                        runnerNavigating = true;
                        window.location.assign(body.redirect);
                    } else if (
                        body.seconds_left === null &&
                        body.learning_seconds_left === null &&
                        !this._recording
                    ) {
                        this._closeDialog();
                        this.destroy();
                    } else if (this.learningWaiting) {
                        this._syncLearning(body.learning_seconds_left);
                    }
                })
                .catch(() => {
                    this._learningConfirming = false;
                });
        },
        destroy() {
            for (const name of PRESENCE_EVENTS) {
                document.removeEventListener(name, this._onInteraction, {
                    capture: true,
                });
            }
            document.removeEventListener("visibilitychange", this._onVisibility);
            window.removeEventListener("pageshow", this._onPageShow);
            window.removeEventListener("blur", this._onBlur);
            clearInterval(this._tickTimer);
            clearInterval(this._learningTimer);
            clearTimeout(this._windowTimer);
            this._tickTimer = null;
            this._learningTimer = null;
            this._windowTimer = null;
            this._pending = false;
            const dialog = this.$refs && this.$refs.dialog;
            if (dialog && dialog.open) dialog.close();
        },
    }));

    // -------------------------------------------------------------------------
    // End exam runner components
    // -------------------------------------------------------------------------

    // Date eyebrow shown above the dashboard greeting
    // (learner_interface/dashboard.html). Formats today's date in the
    // browser's own locale and timezone, spelled out (e.g. "Friday, 30 May
    // 2026"). Refreshes when the tab regains visibility so a long-open tab
    // does not show a stale date.
    Alpine.data("dateEyebrow", () => ({
        formatted: "",
        _onVisibility: null,
        init() {
            this._format();
            this._onVisibility = () => {
                if (!document.hidden) this._format();
            };
            document.addEventListener("visibilitychange", this._onVisibility);
        },
        destroy() {
            if (this._onVisibility) {
                document.removeEventListener("visibilitychange", this._onVisibility);
            }
        },
        _format() {
            // undefined locale -> browser locale; no timeZone -> browser timezone.
            this.formatted = new Date().toLocaleDateString(undefined, {
                weekday: "long",
                day: "numeric",
                month: "long",
                year: "numeric",
            });
        },
    }));

    // Focus management for a paginated dashboard section
    // (learner_interface/partials/course_list.html). Registered on the section
    // wrapper, which sits outside the swapped element and so survives it;
    // htmx events bubble, so listening here catches the inner swap.
    //
    // Focus returns to the equivalent control in the newly rendered page. When
    // that control is now at a boundary it cannot hold focus, so focus falls
    // back to the section's heading rather than to <body>.
    Alpine.data("courseSectionPagination", () => ({
        pressed: null,
        _onBeforeRequest: null,
        _onAfterSwap: null,
        init() {
            this._onBeforeRequest = (e) => {
                this.pressed = e.detail.elt.dataset.direction ?? null;
            };
            this._onAfterSwap = () => {
                if (!this.pressed) return;
                const control = this.$el.querySelector(
                    `[data-direction="${this.pressed}"]`,
                );
                const target =
                    control && control.getAttribute("aria-disabled") !== "true"
                        ? control
                        : this.$el.querySelector("h2");
                target?.focus({ preventScroll: true });
                this.pressed = null;
            };
            this.$el.addEventListener("htmx:beforeRequest", this._onBeforeRequest);
            this.$el.addEventListener("htmx:afterSwap", this._onAfterSwap);
        },
        destroy() {
            this.$el.removeEventListener("htmx:beforeRequest", this._onBeforeRequest);
            this.$el.removeEventListener("htmx:afterSwap", this._onAfterSwap);
        },
    }));

    // The Back link on the course detail page. Stepping back through history
    // returns the learner to whichever page sent them here; the link's href is
    // the dashboard, used when there is no such page. document.referrer can be
    // stale after an htmx-boosted navigation, which is accepted.
    //
    // data-forward-path is the page this page's call to action leads to. A
    // learner returning from it, or from any page beneath it, has already been
    // here, so stepping back would only bounce them between the two pages;
    // the href takes them to the dashboard instead.
    //
    // A modified click or a non-primary button is the browser's own gesture
    // (open in a new tab, and so on) and is left alone.
    Alpine.data("historyBackLink", () => ({
        goBack(event) {
            if (event.defaultPrevented || event.button !== 0) return;
            if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
                return;
            }
            if (!this.cameFromAnotherPageHere()) return;
            event.preventDefault();
            history.back();
        },
        cameFromAnotherPageHere() {
            if (history.length <= 1 || !document.referrer) return false;
            const referrer = new URL(document.referrer, location.href);
            if (referrer.origin !== location.origin) return false;
            if (referrer.pathname === location.pathname) return false;
            const forwardPath = this.$el.dataset.forwardPath;
            return !(forwardPath && referrer.pathname.startsWith(forwardPath));
        },
    }));

    // Server-rendered declaration errors. A fixed field drops its error at once, so the
    // learner is not left reading a message that no longer applies. Emptying the field
    // again brings nothing back: the server says what is wrong on the next submit.
    //
    // The form posts natively, outside the player's boost, so the signing press marks
    // the Sign button busy here and a second press sends nothing.
    Alpine.data("declarationErrors", () => ({
        leaving: false,
        leavingTimer: null,
        _onPageShow: null,
        init() {
            this._onPageShow = clearBusyWhenRestored(
                this,
                document.getElementById("interface-main"),
            );
            window.addEventListener("pageshow", this._onPageShow);
        },
        destroy() {
            window.removeEventListener("pageshow", this._onPageShow);
            clearTimeout(this.leavingTimer);
        },
        markBusy(event) {
            startLeaving(this, event, event.submitter, document.getElementById("interface-main"));
        },
        clearAgreedError() {
            if (this.$el.checked) clearFieldError(this.$el, "agreed-error");
        },
        clearTypedNameError() {
            if (this.$el.value.trim() !== "") clearFieldError(this.$el, "typed_name-error");
        },
    }));

    // Sits inside the runner's sticky footer and measures the footer, its parent.
    // Toasts sit above it: the footer's height is published as
    // --toast-offset, which the toast container reads for its bottom edge. The
    // height the toasts take is published as --toast-room, which the runner body
    // reads for its bottom padding, so what a toast covers can be scrolled above it.
    // Leaving the runner removes both properties.
    Alpine.data("stickyFooterOffset", () => ({
        observer: null,
        init() {
            const footer = this.$el.parentElement;
            const toasts = document.getElementById("toast-container");
            const root = document.documentElement.style;
            const publish = () => {
                root.setProperty("--toast-offset", `${footer.offsetHeight}px`);
                if (!toasts) return;
                // An empty container still has its own padding, which covers nothing.
                const showing = [...toasts.querySelectorAll('[id^="toast-region-"]')].some(
                    (region) => region.offsetHeight > 0,
                );
                root.setProperty("--toast-room", `${showing ? toasts.offsetHeight : 0}px`);
            };
            publish();
            this.observer = new ResizeObserver(publish);
            this.observer.observe(footer);
            if (toasts) this.observer.observe(toasts);
        },
        destroy() {
            if (this.observer) this.observer.disconnect();
            document.documentElement.style.removeProperty("--toast-offset");
            document.documentElement.style.removeProperty("--toast-room");
        },
    }));
});
