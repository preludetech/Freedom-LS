/**
 * Alpine.js CSP-compatible component registrations for comms.
 *
 * The @alpinejs/csp build does not support inline JS expressions.
 * All Alpine components must be registered via Alpine.data().
 * Load this script BEFORE the Alpine CSP script.
 */

// Tailwind's sm breakpoint: from here up the panels are placed beside their
// trigger, below it they fill the screen from their classes.
const SM_MIN_WIDTH = "(min-width: 640px)";

/**
 * Shared by the header bell and the header messages button: one disclosure
 * panel whose content loads each time it opens. Only one header panel is open
 * at a time: opening one announces itself on window and the other closes.
 *
 * The panel is a manual popover, so it paints in the browser's top layer above
 * the quick view, which the sticky header's stacking context could never
 * clear. Alpine's `open` drives it through showPopover() and hidePopover().
 * Not `auto`: its native Escape would also close the quick view. No x-show,
 * x-cloak or x-transition on the panel: a closed popover is already
 * display:none and the fade is CSS (.top-layer-popover).
 *
 * Components are built as Object.assign(headerPanel(name), {...}) so the
 * contentVisible getter stays a live getter (an object spread would evaluate
 * it once).
 */
function headerPanel(name) {
    // A closure, not reactive state: Alpine must not proxy the listener.
    let onOtherOpened = null;
    let onPanelToggle = null;
    let resizeObserver = null;
    return {
        open: false,
        loading: false,
        failed: false,
        initPanel() {
            const content = this.$refs.content;
            // Only the panel's own content load drives loading/failed. Events
            // bubbling from elements inside the content (row actions) must not
            // flip them: hiding the content for those would lose keyboard focus.
            const onPanelLoad = (handler) => (event) => {
                if (event.detail.elt === content) handler();
            };
            content.addEventListener("htmx:beforeRequest", onPanelLoad(() => {
                this.loading = true;
            }));
            content.addEventListener("htmx:afterSwap", onPanelLoad(() => {
                this.loading = false;
            }));
            // openPanel() places the panel before its rows load, so it is placed
            // again whenever its content changes size: without that, a panel
            // too tall for the screen is never capped to scroll.
            resizeObserver = new ResizeObserver(() => {
                if (this.open) this.positionPanel();
            });
            resizeObserver.observe(content);
            const onFailure = onPanelLoad(() => {
                this.loading = false;
                this.failed = true;
            });
            content.addEventListener("htmx:responseError", onFailure);
            content.addEventListener("htmx:sendError", onFailure);
            onOtherOpened = (event) => {
                if (event.detail !== name && this.open) this.close();
            };
            window.addEventListener("header-panel-opened", onOtherOpened);
            onPanelToggle = (event) => this.onPanelToggle(event);
            this.$refs.panel.addEventListener("toggle", onPanelToggle);
        },
        destroyPanel() {
            resizeObserver.disconnect();
            this.$refs.panel.removeEventListener("toggle", onPanelToggle);
            window.removeEventListener("header-panel-opened", onOtherOpened);
        },
        get contentVisible() {
            return !this.loading && !this.failed;
        },
        toggle() {
            if (this.open) {
                this.close();
            } else {
                this.openPanel();
            }
        },
        openPanel() {
            this.open = true;
            this.failed = false;
            // retry() calls this on a panel that is already showing.
            setPopoverOpen(this.$refs.panel, true);
            this.positionPanel();
            window.dispatchEvent(new CustomEvent("header-panel-opened", { detail: name }));
            this.$refs.content.dispatchEvent(new CustomEvent("refresh"));
        },
        close() {
            const focusWasInPanel = this.$refs.panel.contains(document.activeElement);
            const focusWasOnTrigger = document.activeElement === this.$refs.trigger;
            this.open = false;
            setPopoverOpen(this.$refs.panel, false);
            if (focusWasInPanel || focusWasOnTrigger) {
                this.$refs.trigger.focus();
            }
        },
        positionPanel() {
            const panel = this.$refs.panel;
            // Below sm the panel fills the screen from its classes; placement set at
            // a wider size would pin it into a corner.
            if (!window.matchMedia(SM_MIN_WIDTH).matches) {
                panel.style.cssText = "";
                return;
            }
            positionBelowTrigger(this.$refs.trigger, panel);
        },
        onResize() {
            if (this.open) this.positionPanel();
        },
        onPanelToggle(event) {
            // toggle fires after the fact; a close and quick reopen must not turn
            // open off over a panel that is showing again.
            if (event.newState === "closed" && !this.$refs.panel.matches(":popover-open")) {
                this.open = false;
            }
        },
        // Registered in the capture phase, and preventDefault marks the key as
        // used, so the quick view's own Escape listener leaves itself open.
        onEscape(event) {
            if (!this.open) return;
            event.preventDefault();
            this.close();
            this.$refs.trigger.focus();
        },
        // The trigger sits outside the panel, so a click on it counts as a
        // click away. While the panel is still fading out that would close it
        // again straight after the click reopened it; the trigger's own
        // toggle handles that click.
        closeOnClickAway(event) {
            if (this.$refs.trigger.contains(event.target)) return;
            this.close();
        },
        retry() {
            this.openPanel();
        },
    };
}

/** Which line of comms/partials/request_error.html a failed htmx request gets. */
function failureCause(event) {
    // A dropped connection and a timeout have no status.
    const status = event.detail.xhr.status;
    if (status === 0) return "connection";
    return status === 403 || status === 404 ? "missing" : "server";
}

/** Per person, so the next one to sign in in this tab never sees the search. */
function keptSearchKey() {
    return "recipient-search:" + (document.body.dataset.pageUser || "");
}

document.addEventListener("alpine:init", () => {
    // Header bell (comms/partials/notification_bell.html).
    //
    // Its badge poll timer comes from visibilityPoller. The panel loads from
    // notification_panel each time it opens (headerPanel.openPanel), not once
    // up front, so the eight rows and the unread count are never stale.
    Alpine.data("notificationBell", () => {
        // A closure, not reactive state: Alpine must not proxy the timer object.
        let poller = null;
        return Object.assign(headerPanel("notifications"), {
            init() {
                poller = visibilityPoller(Number(this.$el.dataset.pollSeconds), this.$refs.badge);
                this.initPanel();
            },
            destroy() {
                poller.destroy();
                this.destroyPanel();
            },
        });
    });

    // Header messages button (comms/partials/messages_button.html).
    //
    // The panel loads the newest conversations each time it opens. A reply
    // landing while it is open refreshes its rows; closed, the next open
    // loads afresh anyway.
    Alpine.data("messagesPanel", () => {
        let onConversationChanged = null;
        return Object.assign(headerPanel("messages"), {
            init() {
                this.initPanel();
                onConversationChanged = () => {
                    if (this.open) this.$refs.content.dispatchEvent(new CustomEvent("refresh"));
                };
                document.body.addEventListener("conversationChanged", onConversationChanged);
            },
            destroy() {
                document.body.removeEventListener("conversationChanged", onConversationChanged);
                this.destroyPanel();
            },
        });
    });

    // The composer form (comms/partials/composer.html).
    //
    // Keeps the hidden "draft" flag at 1 while the box holds text. The thread
    // poll sends the flag so it never swaps out a form with unsent text.
    //
    // Also counts the characters left once the text nears the limit, submits
    // on Ctrl/Cmd+Enter, and offers a retry when the request never reached the
    // server (a refusal is a server reply and shows the server's own alert).
    Alpine.data("messageComposer", () => ({
        maxLength: 0,
        counterFrom: 0,
        length: 0,
        failed: false,
        // Why the server refused the send, as failureCause names it.
        cause: "",
        hint: "Ctrl+Enter to send",
        init() {
            this.maxLength = Number(this.$root.dataset.maxLength);
            this.counterFrom = Number(this.$root.dataset.counterFrom);
            if (/Mac|iPhone|iPad/.test(navigator.platform)) {
                this.hint = "⌘+Enter to send";
            }
            this.onInput();
        },
        get notFound() {
            return this.cause === "missing";
        },
        get ourFault() {
            return this.cause === "server";
        },
        get remaining() {
            return Math.abs(this.maxLength - this.length);
        },
        get over() {
            return this.length > this.maxLength;
        },
        get showCounter() {
            return this.length >= this.counterFrom;
        },
        get counterText() {
            if (this.over) {
                return this.remaining + " over the limit";
            }
            return this.remaining + (this.remaining === 1 ? " character left" : " characters left");
        },
        get counterClass() {
            return this.over ? "text-error" : "text-muted";
        },
        onInput() {
            const text = this.$refs.body.value;
            this.length = text.length;
            this.$refs.draft.value = text === "" ? "0" : "1";
        },
        onKeydown(event) {
            if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
                event.preventDefault();
                this.$root.requestSubmit();
            }
        },
        onFailed() {
            this.failed = true;
        },
        onRefused(event) {
            this.cause = failureCause(event);
        },
        onBeforeRequest() {
            this.failed = false;
            this.cause = "";
        },
        retry() {
            htmx.trigger(this.$root, "submit");
        },
        // The form keeps its id, so htmx restores focus itself when a swap
        // replaces it; this covers the out-of-band replacement, which it skips.
        onAfterSettle() {
            if (document.activeElement !== this.$refs.body) {
                this.$refs.body.focus();
            }
        },
    }));

    // The messages page's #thread-pane (comms/thread.html).
    //
    // Sets --thread-top to the site header's height, which the thread subtracts
    // from the viewport so the page itself does not scroll. The header's height
    // changes across breakpoints, so the measurement repeats on window resize
    // (bound with x-on:resize.window on the pane).
    Alpine.data("threadPane", () => ({
        init() {
            this.measure();
        },
        measure() {
            const header = document.querySelector("header.header");
            const top = header ? header.getBoundingClientRect().height : 0;
            this.$el.style.setProperty("--thread-top", top + "px");
        },
    }));

    // A dialog the server rendered open is not modal: Esc, focus and the backdrop
    // work only once showModal() has run. Closing it first has the framework's
    // appModal free the header and footer and drop data-server-open, which it does
    // on "close" only while that attribute is there.
    Alpine.data("openServerDialog", () => ({
        init() {
            this.$nextTick(() => {
                const dialog = this.$root.querySelector("dialog[data-server-open]");
                if (!dialog) return;
                const reopen = () => {
                    // The page's own content is not part of the framework's shell.
                    document
                        .querySelector("[data-server-inert]")
                        ?.removeAttribute("inert");
                    // The browser gives focus back to this button when the dialog closes.
                    document.getElementById("new-message-button")?.focus();
                    dialog.showModal();
                };
                dialog.addEventListener("close", reopen, { once: true });
                dialog.close();
            });
        },
    }));

    // Says why a request made inside the element failed, until the next one
    // (comms/partials/request_error.html).
    Alpine.data("failedRequest", () => ({
        cause: "",
        get noConnection() {
            return this.cause === "connection";
        },
        get notFound() {
            return this.cause === "missing";
        },
        get ourFault() {
            return this.cause === "server";
        },
        onFailed(event) {
            this.cause = failureCause(event);
        },
        onBeforeRequest() {
            this.cause = "";
        },
    }));

    // Keeps the typed recipient search in the browser tab, never in an address,
    // so "New message" can reopen with it. On the picker, keep stores the search
    // when a person is selected. On the button, addKept sends it with the request
    // for the dialog, and data-forget drops it.
    Alpine.data("keptRecipientSearch", () => ({
        init() {
            if ("forget" in this.$el.dataset) sessionStorage.removeItem(keptSearchKey());
        },
        keep(event) {
            if (!event.target.closest("a")) return;
            const field = this.$root.querySelector("#recipient-q");
            sessionStorage.setItem(keptSearchKey(), field.value.trim());
        },
        addKept(event) {
            const term = sessionStorage.getItem(keptSearchKey());
            if (term) event.detail.parameters.q = term;
        },
    }));

    // The conversation header's "+N" button: it gives way to the other cohort
    // chips, and focus moves to the first of them.
    Alpine.data("moreCohorts", () => ({
        shown: false,
        get collapsed() {
            return !this.shown;
        },
        showAll() {
            this.shown = true;
            this.$nextTick(() => this.$refs.firstMore.focus());
        },
    }));

    // The thread pane (comms/partials/thread.html).
    //
    // Keeps the composer in view with the log as the only scrolling part, and
    // opens the log at its newest message.
    //
    // Entries appended by a send or a poll follow the reader only when they
    // were already at the bottom or the entry is their own send; otherwise a
    // "New messages" button counts what arrived below.
    //
    // A line appearing under the message box takes height from the log. A reader
    // at the bottom is kept there; one who has scrolled up is not moved.
    Alpine.data("conversationThread", () => {
        // A closure, not reactive state: Alpine must not proxy the observer.
        let resizeObserver = null;
        return {
            // The log's scroll position just before earlier messages are
            // prepended, or null when no prepend is in flight.
            beforePrepend: null,
            // The log's last entry just before an append, or undefined when no
            // append is in flight (null is an empty log).
            beforeAppend: undefined,
            atBottom: true,
            newCount: 0,
            reduceMotion: false,
            init() {
                this.reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
                this.scrollToLatest();
                resizeObserver = new ResizeObserver(() => {
                    if (this.atBottom) this.scrollToLatest();
                });
                resizeObserver.observe(this.$refs.log);
                if ("justRead" in this.$el.dataset) {
                    this.$dispatch("conversationChanged");
                }
            },
            destroy() {
                resizeObserver.disconnect();
            },
            get hasNew() {
                return this.newCount > 0;
            },
            onScroll() {
                const log = this.$refs.log;
                this.atBottom = log.scrollHeight - log.scrollTop - log.clientHeight <= 48;
                if (this.atBottom) {
                    this.newCount = 0;
                }
            },
            showNew() {
                this.scrollToLatest(true);
                this.newCount = 0;
            },
            // Only a swap triggered from the load-earlier control prepends; sends
            // and polls append and should not move the reader.
            rememberScroll(event) {
                const log = this.$refs.log;
                if (event.detail.target !== log) {
                    return;
                }
                if (!event.detail.requestConfig.elt.closest("[data-thread-older]")) {
                    this.beforeAppend = log.lastElementChild;
                    return;
                }
                this.beforePrepend = {
                    height: log.scrollHeight,
                    top: log.scrollTop,
                    logTop: log.getBoundingClientRect().top,
                };
            },
            // Entries after the one that ended the log before the swap are new.
            // Follow them when the reader was at the bottom or sent one; else
            // count the others from the sender as unseen.
            followAppended() {
                if (this.beforeAppend === undefined) {
                    return;
                }
                const log = this.$refs.log;
                let entry = this.beforeAppend
                    ? this.beforeAppend.nextElementSibling
                    : log.firstElementChild;
                this.beforeAppend = undefined;
                let own = false;
                let incoming = 0;
                for (; entry; entry = entry.nextElementSibling) {
                    if (entry.hasAttribute("data-own")) {
                        own = true;
                    } else {
                        incoming += 1;
                    }
                }
                if (this.atBottom || own) {
                    this.scrollToLatest(true);
                } else {
                    this.newCount += incoming;
                }
            },
            // Prepended entries push the reader's place down by their height, so
            // the scroll offset grows by the same amount to keep it still. The
            // log's own top edge can move too, when the load-earlier control above
            // it disappears on the last page, and the offset follows that as well.
            keepScrollAfterPrepend() {
                this.followAppended();
                if (this.beforePrepend === null) {
                    return;
                }
                const log = this.$refs.log;
                log.scrollTop =
                    this.beforePrepend.top +
                    (log.scrollHeight - this.beforePrepend.height) +
                    (log.getBoundingClientRect().top - this.beforePrepend.logTop);
                this.beforePrepend = null;
            },
            // The first scroll on load is instant; later ones glide unless the
            // reader asked for reduced motion.
            scrollToLatest(animate = false) {
                const log = this.$refs.log;
                log.scrollTo({
                    top: log.scrollHeight,
                    behavior: animate && !this.reduceMotion ? "smooth" : "auto",
                });
            },
        };
    });
});
