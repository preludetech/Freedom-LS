/**
 * Alpine.js CSP-compatible component registrations.
 *
 * The @alpinejs/csp build does not support inline JS expressions.
 * All Alpine components must be registered via Alpine.data().
 * Load this script BEFORE the Alpine CSP script.
 */

// Tell the server the viewer's time zone, so the text and periods it writes agree with
// the times localTime rewrites. base/viewer_zone.py reads it.
(() => {
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    if (!zone) return;
    const secure = window.location.protocol === "https:" ? "; Secure" : "";
    document.cookie = `fls_time_zone=${zone}; Path=/; Max-Age=31536000; SameSite=Lax${secure}`;
})();

// Allow HTMX to swap content on 422 responses (validation errors), on 403 and
// 404 fragments marked data-htmx-swap-error (an action the user's role no
// longer allows, or whose object has left the user's scope), and on any other
// 4xx/5xx response that contains an OOB toast fragment so server-rendered
// messages still surface on errors. An unmarked 403 or 404 is a full page and
// is never swapped in. What happens to it instead is the interface's call:
// the panel framework's script reloads the page, except inside
// data-htmx-no-reload, which a page whose forms the user may be filling in
// carries (the course player does).
//
// A 403 marked data-htmx-csrf-failure is the exception to swapping. When its
// data-csrf-retryable is "true", the page fetches a fresh token and sends the
// same request once more, so the person sees nothing. It shows the callout
// instead when the cause is one a retry cannot fix, when the request was
// already a retry, when the fresh token cannot be fetched, or when the person
// now signed in is not the one the page was rendered for: signing in or out in
// another tab changes the session, and a retry would act as someone else. The
// callout is placed in front of the requesting form, so typed values stay, and
// a repeat failure replaces the earlier callout. Focus is not moved; the
// callout's role="alert" announces it.
const CSRF_FAILURE_MARKER = "data-htmx-csrf-failure";
const CSRF_RETRY_HEADER = "X-FLS-CSRF-Retry";

function suppressSwap(event) {
    event.detail.shouldSwap = false;
    event.detail.isError = false;
    const config = event.detail.requestConfig;
    if (config) config.panelErrorShown = true;
    // The panel framework's own beforeSwap listener turns shouldSwap back on
    // for any marked 403 when it runs after this one.
    event.stopImmediatePropagation();
}

function showCsrfFailure(event, body) {
    // Swapping into the target would erase the form many requests target,
    // so the callout goes in front of the form and the form keeps its values.
    suppressSwap(event);
    placeCsrfCallout(event.detail.requestConfig, event.detail.elt, body);
}

function placeCsrfCallout(config, fallbackElt, body) {
    const template = document.createElement("template");
    template.innerHTML = body;
    // The response can also carry out-of-band toasts; only the callout is placed.
    const callout = template.content.querySelector(`[${CSRF_FAILURE_MARKER}]`);
    if (!callout) return;
    const elt = calloutAnchorSource(config, fallbackElt);
    if (!elt) {
        // The form and its target left the page while the token was fetched.
        const region = document.getElementById("main-content") || document.body;
        region.querySelectorAll(`:scope > [${CSRF_FAILURE_MARKER}]`).forEach((el) => el.remove());
        region.prepend(callout);
        return;
    }
    const anchor = elt.closest("form") || elt;
    // The callout takes height from a flex-sized scroll container beside the
    // form, which would slide its newest content out of view.
    const pinned = scrollContainersPinnedToBottom(anchor);
    removeCsrfCallout(elt);
    anchor.before(callout);
    pinned.forEach((el) => {
        el.scrollTop = el.scrollHeight - el.clientHeight;
    });
}

function calloutAnchorSource(config, fallbackElt) {
    // A poll or out-of-band swap can replace the form during the token fetch,
    // and a callout put in front of the detached form would never be seen.
    const candidates = [config && config.elt, fallbackElt, config && config.target];
    return candidates.find((el) => el && el.isConnected) || null;
}

function scrollContainersPinnedToBottom(anchor) {
    if (!anchor.parentElement) return [];
    // The ancestors, and everything inside the form's parent: the scroll
    // container is around the form or in a block stacked beside it.
    const candidates = [...anchor.parentElement.querySelectorAll("*")];
    for (let el = anchor.parentElement; el; el = el.parentElement) {
        candidates.push(el);
    }
    return [...new Set(candidates)].filter((el) => {
        if (el === anchor || el.scrollHeight <= el.clientHeight) return false;
        const overflowY = getComputedStyle(el).overflowY;
        if (overflowY !== "auto" && overflowY !== "scroll") return false;
        return el.scrollHeight - el.clientHeight - el.scrollTop <= 1;
    });
}

function removeCsrfCallout(elt) {
    const previous = (elt.closest("form") || elt).previousElementSibling;
    if (previous && previous.hasAttribute(CSRF_FAILURE_MARKER)) previous.remove();
}

function useCsrfToken(token) {
    const headers = JSON.parse(document.body.getAttribute("hx-headers") || "{}");
    headers["X-CSRFToken"] = token;
    document.body.setAttribute("hx-headers", JSON.stringify(headers));
    // Django reads the form field before the header, so a stale hidden
    // field would fail the retry too.
    document
        .querySelectorAll('input[name="csrfmiddlewaretoken"]')
        .forEach((input) => {
            input.value = token;
        });
}

async function freshTokenForThisPage() {
    const url = document.body.dataset.csrfTokenUrl;
    if (!url) return null;
    try {
        const response = await fetch(url, {
            credentials: "same-origin",
            cache: "no-store",
        });
        if (!response.ok) return null;
        const data = await response.json();
        if (data.user !== (document.body.dataset.pageUser || "")) return null;
        return data.token || null;
    } catch (error) {
        // A network failure or a body that is not JSON: fall back to the callout.
        if (error instanceof TypeError || error instanceof SyntaxError) return null;
        throw error;
    }
}

function originalValues(config) {
    // htmx collects the form again for the retry, and by then it may have
    // forgotten which submit button was clicked, so the first request's own
    // values are sent. The token field is left out: the fresh one is in the form.
    const values = {};
    if (!config.formData) return values;
    for (const [name, value] of config.formData.entries()) {
        if (name === "csrfmiddlewaretoken") continue;
        if (name in values) {
            values[name] = [].concat(values[name], value);
        } else {
            values[name] = value;
        }
    }
    return values;
}

function retryAfterCsrfFailure(event, body) {
    suppressSwap(event);
    const config = event.detail.requestConfig;
    const fallbackElt = event.detail.elt;
    freshTokenForThisPage().then((token) => {
        if (!token || !config || !config.elt || !config.elt.isConnected) {
            placeCsrfCallout(config, fallbackElt, body);
            return;
        }
        useCsrfToken(token);
        removeCsrfCallout(config.elt);
        htmx.ajax(config.verb, config.path, {
            source: config.elt,
            // htmx swaps into a detached target without complaint, so a target
            // replaced during the token fetch is found again from the source.
            target: config.target && config.target.isConnected ? config.target : undefined,
            values: originalValues(config),
            // The person's own click, so an interface that reacts only to a
            // real user action (the panel framework's reload on a 403 or 404)
            // treats the retry as that click.
            event: config.triggeringEvent,
            headers: { [CSRF_RETRY_HEADER]: "1" },
        });
    });
}

function isCsrfRetry(event) {
    const config = event.detail.requestConfig;
    return Boolean(config && config.headers && config.headers[CSRF_RETRY_HEADER]);
}

document.addEventListener("htmx:beforeSwap", (event) => {
    const status = event.detail.xhr.status;
    const body = event.detail.xhr.responseText || "";
    if (status === 403 && body.includes(CSRF_FAILURE_MARKER)) {
        if (body.includes('data-csrf-retryable="true"') && !isCsrfRetry(event)) {
            retryAfterCsrfFailure(event, body);
        } else {
            showCsrfFailure(event, body);
        }
        return;
    }
    if (
        status === 422 ||
        ((status === 403 || status === 404) &&
            body.includes("data-htmx-swap-error"))
    ) {
        event.detail.shouldSwap = true;
        event.detail.isError = false;
        return;
    }
    if (status >= 400 && status < 600) {
        if (body.includes('hx-swap-oob="beforeend:#toast-region-')) {
            // Process the OOB toast fragment. Leave isError truthful so
            // any other listeners still see the actual error status.
            event.detail.shouldSwap = true;
        }
    }
});

/**
 * Places a fixed panel from its trigger's rect: right edge on the trigger's
 * right edge, 8px below it, clamped to the viewport. Flips above when only
 * that fits, and caps the height with a scroll when neither side fits.
 */
function positionBelowTrigger(trigger, panel) {
    const rect = trigger.getBoundingClientRect();
    const gap = 8;
    panel.style.maxHeight = "";
    panel.style.overflowY = "";
    // A panel laid out in flow (the framework's scope switcher inside
    // the phone navigation sheet) is placed by the page, not here.
    if (getComputedStyle(panel).position !== "fixed") return;
    const menuWidth = panel.offsetWidth || 160;
    const menuHeight = panel.offsetHeight;
    const spaceBelow = window.innerHeight - rect.bottom - 2 * gap;
    const spaceAbove = rect.top - 2 * gap;

    let x = rect.right - menuWidth;
    if (x + menuWidth > window.innerWidth) x = window.innerWidth - menuWidth - gap;
    if (x < gap) x = gap;

    // Below when it fits, above when only that fits; when neither
    // does, the roomier side gets a capped, scrolling panel so no
    // item ends up off-screen.
    let y;
    if (menuHeight <= spaceBelow || spaceBelow >= spaceAbove) {
        y = rect.bottom + gap;
        if (menuHeight > spaceBelow) {
            panel.style.maxHeight = spaceBelow + "px";
            panel.style.overflowY = "auto";
        }
    } else {
        const height = Math.min(menuHeight, spaceAbove);
        if (menuHeight > spaceAbove) {
            panel.style.maxHeight = spaceAbove + "px";
            panel.style.overflowY = "auto";
        }
        y = rect.top - height - gap;
    }

    panel.style.top = y + "px";
    panel.style.left = x + "px";
}

// Safari before 17 and Firefox before 125 have no Popover API.
const SUPPORTS_POPOVER = "popover" in HTMLElement.prototype;

/**
 * Shows or hides a popover only when its state differs: a second
 * showPopover() throws InvalidStateError. Does nothing for an element
 * without the popover attribute, so every dropdown can call it.
 *
 * Without the Popover API, `:popover-open` is a selector error, so the panel
 * carries data-popover-open instead and the .top-layer-popover fallback rules
 * in partials/header_bar.html show and hide it.
 */
function setPopoverOpen(panel, isOpen) {
    if (!panel.hasAttribute("popover")) return;
    if (!SUPPORTS_POPOVER) {
        panel.toggleAttribute("data-popover-open", isOpen);
        return;
    }
    if (panel.matches(":popover-open") === isOpen) return;
    if (isOpen) {
        panel.showPopover();
    } else {
        panel.hidePopover();
    }
}

document.addEventListener("alpine:init", () => {
    // Sticky-header scroll state (partials/header_bar.html).
    //
    // Exposes a single boolean `scrolled` reflecting `window.scrollY > 0`,
    // which the template binds to `data-scrolled` so theme CSS can swap
    // surface treatments (stronger shadow in default, translucent frosted
    // glass in first_class) without per-theme template branches.
    //
    // Listener is passive and cheap. The change-detection guard means the
    // attribute only re-renders when the boolean state actually flips, so
    // no class thrash on every scroll tick.
    Alpine.data("headerScroll", () => ({
        scrolled: false,
        _onScroll: null,
        init() {
            this._onScroll = () => {
                const next = window.scrollY > 0;
                if (next !== this.scrolled) this.scrolled = next;
            };
            // Set initial state for back-button restore / mid-page loads.
            this._onScroll();
            window.addEventListener("scroll", this._onScroll, { passive: true });
        },
        destroy() {
            if (this._onScroll) {
                window.removeEventListener("scroll", this._onScroll);
                this._onScroll = null;
            }
        },
    }));

    // Hands a click to the stretched title link of the surrounding card or row
    // (cotton/organisation-byline.html). The organisation name sits above that
    // link so its title tooltip can show, which would otherwise swallow the
    // click.
    Alpine.data("stretchedLinkProxy", () => ({
        open() {
            const link = this.$el.closest("article")?.querySelector("a");
            if (link) link.click();
        },
    }));

    // Dropdown menu component (cotton/dropdown-menu.html)
    Alpine.data("dropdownMenu", () => ({
        open: false,
        scrollYAtOpen: 0,
        boxesAtOpen: [],
        toggle(event) {
            if (this.open) {
                this.close();
                return;
            }
            this.openMenu();
            // A click synthesised by Enter or Space carries detail 0. Only a
            // keyboard open moves focus into the menu; a pointer open leaves
            // focus on the trigger so the pointer stays in charge.
            if (event && event.detail === 0) {
                this.focusInitialItem();
            }
        },
        openFromTrigger() {
            this.openMenu();
            this.focusInitialItem();
        },
        // A popover panel is shown and placed in one step, so it never paints
        // at the browser's default position. For a panel without the popover
        // attribute setPopoverOpen does nothing and the watcher's next-tick
        // positionMenu() places it once x-show has revealed it.
        openMenu() {
            this.open = true;
            setPopoverOpen(this.$refs.menuPanel, true);
            this.positionMenu();
        },
        close() {
            this.open = false;
            setPopoverOpen(this.$refs.menuPanel, false);
        },
        // The panel can already be showing when the click that opened it
        // reaches the document: a popover panel always is, and a default one
        // is until its leave transition ends. The trigger's own click would
        // then count as a click away and close the menu it had just opened.
        closeOnClickAway(event) {
            if (this.$refs.menuButton.contains(event.target)) return;
            this.close();
        },
        // A scroll event is delivered a frame after the scroll itself, so a
        // trigger the browser scrolled into view for the click would close
        // the menu it had just opened. Only a scroll that moves the page, or
        // a box around the button, away from where it was at open closes the
        // menu. The menu's own panel is not around the button. A panel laid
        // out in flow scrolls with its button, so a box never parts the two.
        closeOnScroll(event) {
            const moved =
                event.target instanceof Element
                    ? getComputedStyle(this.$refs.menuPanel).position === "fixed" &&
                      this.boxesAtOpen.some(
                          ({ box, top, left }) =>
                              box === event.target &&
                              (box.scrollTop !== top || box.scrollLeft !== left)
                      )
                    : window.scrollY !== this.scrollYAtOpen;
            if (moved) this.close();
        },
        rememberScroll() {
            this.scrollYAtOpen = window.scrollY;
            this.boxesAtOpen = [];
            let box = this.$refs.menuButton.parentElement;
            for (; box; box = box.parentElement) {
                this.boxesAtOpen.push({ box, top: box.scrollTop, left: box.scrollLeft });
            }
        },
        // Menu items keep their natural tab stop, so Tab still walks the menu
        // in DOM order; the arrow keys are an addition to that, not a
        // replacement for it.
        menuItems() {
            const panel = this.$refs.menuPanel;
            if (!panel) return [];
            const items = panel.querySelectorAll(
                '[role="menuitem"], [role="menuitemradio"], [role="menuitemcheckbox"]'
            );
            return Array.from(items).filter((item) => !item.disabled);
        },
        focusInitialItem() {
            const items = this.menuItems();
            if (items.length === 0) return;
            const checked = items.find(
                (item) => item.getAttribute("aria-checked") === "true"
            );
            const trigger = this.$refs.menuButton;
            // x-show only reveals a default panel on the next tick, and a
            // hidden element cannot take focus. By then the user may already have tabbed on,
            // so only take focus if it is still sitting on the trigger.
            this.$nextTick(() => {
                if (document.activeElement !== trigger) return;
                (checked || items[0]).focus();
            });
        },
        focusFirstItem() {
            const items = this.menuItems();
            if (items.length > 0) items[0].focus();
        },
        focusLastItem() {
            const items = this.menuItems();
            if (items.length > 0) items[items.length - 1].focus();
        },
        focusNextItem() {
            this.moveFocus(1);
        },
        focusPreviousItem() {
            this.moveFocus(-1);
        },
        moveFocus(step) {
            const items = this.menuItems();
            if (items.length === 0) return;
            const current = items.indexOf(document.activeElement);
            if (current === -1) {
                // Focus is still on the trigger: enter the menu from the end
                // the arrow points at.
                (step > 0 ? items[0] : items[items.length - 1]).focus();
                return;
            }
            items[(current + step + items.length) % items.length].focus();
        },
        // preventDefault() marks this Escape as consumed so any other
        // layer listening for it (e.g. panel_framework's quick-view
        // drawer) knows not to treat the same keypress as its own
        // dismissal. Capture-phase registration (see the dropdown menu template)
        // runs this before any bubble-phase listener gets to inspect
        // event.defaultPrevented.
        onEscape(event) {
            if (!this.open) return;
            this.close();
            if (event) event.preventDefault();
            if (this.$refs.menuButton) {
                this.$refs.menuButton.focus();
            }
        },
        positionMenu() {
            if (this.open) positionBelowTrigger(this.$refs.menuButton, this.$refs.menuPanel);
        },
        init() {
            // The panel is still display:none when the watcher fires, so it has no
            // height to flip against until the next tick.
            this.$watch("open", (isOpen) => {
                if (isOpen) this.rememberScroll();
                this.$nextTick(() => this.positionMenu());
            });
            // Options that hx-get into a target outside this dropdown (e.g.
            // the framework's scope switcher, whose options swap #main-content
            // while the dropdown itself lives in the sidebar) leave the
            // panel visually open after the swap — nothing else closes it.
            // Every other dropdown option navigates away or reloads the
            // page, so this is a no-op for them.
            this.$el.addEventListener("htmx:afterRequest", () => {
                this.close();
            });
        },
    }));

    // Toast component (partials/_toast.html).
    //
    // Per-severity timing:
    //   success / info / debug -> 5000 ms
    //   warning                -> 7000 ms
    //   error                  -> no auto-dismiss
    //   any, with data-persistent -> no auto-dismiss
    //
    // The dismiss timer pauses on hover, on keyboard focus inside the toast,
    // and while the window has lost focus. Pause/resume preserves the
    // remaining time rather than restarting the timer from zero.
    //
    // Soft cap: at most 5 visible toasts per ARIA region. When this toast is
    // the 6th in the polite region, the oldest one there is dismissed. If 5
    // toasts are already visible in the assertive region and this toast is
    // bound for the polite one, this toast is dropped silently. A persistent
    // toast counts toward the cap like any other.
    // Raises a toast from page JS: window.dispatchEvent(new CustomEvent("show-toast",
    //   {detail: {message, severity, persistent, assertive, key, replaces}})).
    // The card is the server toast's own template; the text is set as text, never as
    // HTML; assertive sends it to the assertive region whatever its severity.
    // key names the toast: when the person closes it, the toast sends a toast-closed
    // window event with {key}. replaces is the key of a toast this one takes over from.
    // The id is a count, because crypto.randomUUID is missing on plain http sites.
    let raisedToasts = 0;
    Alpine.data("toastHost", () => ({
        raise(event) {
            const {message, severity = "info", persistent = false, assertive = false, key, replaces} = event.detail || {};
            const template = this.$root.querySelector(`template[data-toast-template="${severity}"]`);
            if (!template || !message) return;
            const card = template.content.firstElementChild.cloneNode(true);
            if (replaces) {
                for (const old of this.$root.querySelectorAll("[data-toast-key]")) {
                    if (old.dataset.toastKey === replaces) window.Alpine.$data(old).dismiss();
                }
            }
            raisedToasts += 1;
            card.id = `toast-raised-${raisedToasts}`;
            card.querySelector("[data-toast-text]").textContent = message;
            if (persistent) card.dataset.persistent = "";
            if (key) card.dataset.toastKey = key;
            const region = assertive ? "assertive" : template.dataset.region;
            document.getElementById(`toast-region-${region}`).appendChild(card);
        },
    }));

    Alpine.data("toast", () => ({
        show: true,
        _timeoutId: null,
        _remainingMs: 0,
        _startedAt: 0,
        _paused: false,
        _windowBlurHandler: null,
        _windowFocusHandler: null,

        init() {
            const severity = this.$el.dataset.severity || "info";
            const persistent = "persistent" in this.$el.dataset;

            // Soft-cap eviction must run before we install timers / show.
            if (this._enforceCap()) {
                // This toast was dropped (the assertive region is full).
                return;
            }

            const duration = this._durationFor(severity, persistent);
            if (duration === null) {
                // No timer, no window listeners.
                return;
            }
            this._remainingMs = duration;
            this._start();

            this._windowBlurHandler = () => this._pause();
            this._windowFocusHandler = () => this._resume();
            window.addEventListener("blur", this._windowBlurHandler);
            window.addEventListener("focus", this._windowFocusHandler);
        },

        destroy() {
            if (this._timeoutId !== null) {
                clearTimeout(this._timeoutId);
                this._timeoutId = null;
            }
            if (this._windowBlurHandler) {
                window.removeEventListener("blur", this._windowBlurHandler);
                this._windowBlurHandler = null;
            }
            if (this._windowFocusHandler) {
                window.removeEventListener("focus", this._windowFocusHandler);
                this._windowFocusHandler = null;
            }
        },

        onMouseEnter() {
            this._pause();
        },
        onMouseLeave() {
            this._resume();
        },
        onFocusIn() {
            this._pause();
        },
        onFocusOut() {
            // Resume only if focus actually left this toast.
            if (!this.$el.contains(document.activeElement)) {
                this._resume();
            }
        },
        onKeydown(event) {
            if (event.key === "Escape" && this.$el.contains(document.activeElement)) {
                this.close();
            }
        },

        // The person closed it, unlike a timer, the cap or a replacement.
        close() {
            const key = this.$root.dataset.toastKey;
            if (key) window.dispatchEvent(new CustomEvent("toast-closed", {detail: {key}}));
            this.dismiss();
        },
        dismiss() {
            if (this._timeoutId !== null) {
                clearTimeout(this._timeoutId);
                this._timeoutId = null;
            }
            this.show = false;
            // Wait for the leave transition (~150ms) then remove from the DOM
            // so the live regions stay tidy and the cap accounting is accurate.
            // Use $root (not $el) so the toast root is removed even when
            // dismiss() fires from a click on the close button — Alpine binds
            // $el to the listener's element, but $root always points at the
            // x-data root.
            const root = this.$root;
            setTimeout(() => {
                if (root && root.parentNode) {
                    root.remove();
                }
            }, 200);
        },

        _durationFor(severity, persistent) {
            if (persistent) return null;
            if (severity === "warning") return 7000;
            if (severity === "error") return null;
            return 5000;
        },

        _start() {
            this._startedAt = Date.now();
            this._paused = false;
            this._timeoutId = setTimeout(() => this.dismiss(), this._remainingMs);
        },

        _pause() {
            if (this._paused || this._timeoutId === null) return;
            this._paused = true;
            clearTimeout(this._timeoutId);
            this._timeoutId = null;
            this._remainingMs -= Date.now() - this._startedAt;
            if (this._remainingMs < 0) this._remainingMs = 0;
        },

        _resume() {
            if (!this._paused) return;
            if (this._remainingMs <= 0) {
                this.dismiss();
                return;
            }
            this._start();
        },

        // Enforce the soft cap. Returns true if this toast was dropped.
        _enforceCap() {
            const region = this.$el.parentElement;
            const assertive = document.getElementById("toast-region-assertive");
            const inAssertive = region === assertive;

            // A toast bound for the polite region is dropped when the
            // assertive region already holds 5.
            if (!inAssertive && assertive && assertive.children.length >= 5) {
                this.show = false;
                if (this.$el && this.$el.parentNode) {
                    this.$el.remove();
                }
                return true;
            }

            // Cap each region at 5. If this toast puts its region over the cap,
            // evict the oldest one there. Children are appended in DOM order;
            // oldest is the first child, which is also visually furthest from
            // the viewport edge under flex-col (newest at the bottom).
            if (!inAssertive && region) {
                const siblings = Array.from(region.children);
                while (siblings.length > 5) {
                    const oldest = siblings.shift();
                    if (!oldest || oldest === this.$el) continue;
                    this._dismissSibling(oldest);
                }
            }
            return false;
        },

        _dismissSibling(el) {
            // Try to invoke the sibling toast's dismiss() so its timer is
            // cleared and its leave transition runs. Fall back to direct
            // removal if Alpine isn't available on the element.
            const data = window.Alpine && window.Alpine.$data ? window.Alpine.$data(el) : null;
            if (data && typeof data.dismiss === "function") {
                data.dismiss();
                return;
            }
            el.remove();
        },
    }));

    // Debug branch badge (_base.html)
    Alpine.data("debugBadge", () => ({
        expanded: true,
        init() {
            this.expanded =
                localStorage.getItem("debug-branch-expanded") !== "false";
            this.$watch("expanded", () => this._applyStyle());
            this.$nextTick(() => this._applyStyle());
        },
        toggle() {
            this.expanded = !this.expanded;
            localStorage.setItem("debug-branch-expanded", this.expanded);
        },
        _applyStyle() {
            const el = this.$el;
            if (this.expanded) {
                el.style.padding = "4px 10px";
                el.style.borderRadius = "9999px";
                el.style.width = "";
                el.style.height = "";
            } else {
                el.style.padding = "";
                el.style.width = "16px";
                el.style.height = "16px";
                el.style.borderRadius = "50%";
            }
        },
    }));

    // Rewrites a <time> element into the viewer's own zone, as "3 Nov 2026, 07:37"
    // whatever the browser's locale. The server text stays in place when the
    // instant does not parse.
    Alpine.data("localTime", () => ({
        init() {
            const instant = new Date(this.$el.getAttribute("datetime"));
            if (Number.isNaN(instant.getTime())) return;
            const showZone = this.$el.dataset.showZone === "true";
            // A deadline set as a date alone is a calendar date, not a moment: it is
            // written as that date in every zone, never converted into the viewer's.
            const calendarDate = this.$el.dataset.date;
            if (calendarDate) {
                const [year, month, day] = calendarDate.split("-").map(Number);
                const monthName = new Date(Date.UTC(year, month - 1, day)).toLocaleDateString(
                    "en-US",
                    { month: "short", timeZone: "UTC" },
                );
                const now = new Date();
                const isToday =
                    now.getFullYear() === year &&
                    now.getMonth() === month - 1 &&
                    now.getDate() === day;
                let text = `${day} ${monthName}`;
                if (this.$el.dataset.format !== "short" || now.getFullYear() !== year) {
                    text += ` ${year}`;
                }
                this.$el.textContent =
                    this.$el.dataset.format === "short" && isToday ? "Today" : text;
                return;
            }
            // en-US parts in a fixed order, so every browser locale reads "3 Nov 2026, 07:37".
            const parts = (options) => {
                const found = {};
                for (const part of new Intl.DateTimeFormat("en-US", options).formatToParts(instant)) {
                    found[part.type] = part.value;
                }
                return found;
            };
            // <c-date> for a moment: the viewer's own date, with no time.
            if (this.$el.dataset.format === "date" || this.$el.dataset.format === "day") {
                const date = parts({ day: "numeric", month: "short", year: "numeric" });
                const isThisYear = instant.getFullYear() === new Date().getFullYear();
                const dayText = `${date.day} ${date.month}`;
                this.$el.textContent =
                    this.$el.dataset.format === "day" && isThisYear
                        ? dayText
                        : `${dayText} ${date.year}`;
                return;
            }
            const timeOptions = { hour: "2-digit", minute: "2-digit", hourCycle: "h23" };
            if (showZone) timeOptions.timeZoneName = "short";
            const timeText = () => {
                const time = parts(timeOptions);
                return `${time.hour}:${time.minute}` + (showZone ? ` ${time.timeZoneName}` : "");
            };
            if (this.$el.dataset.format !== "short") {
                const date = parts({ day: "numeric", month: "short", year: "numeric" });
                const dateText = `${date.day} ${date.month} ${date.year},`;
                // <c-datetime> holds the two in elements of their own, to wrap between them.
                const datePart = this.$el.querySelector("[data-local-date]");
                const timePart = this.$el.querySelector("[data-local-time]");
                if (datePart && timePart) {
                    datePart.textContent = dateText;
                    timePart.textContent = timeText();
                    return;
                }
                this.$el.textContent = `${dateText} ${timeText()}`;
                return;
            }
            // A short date is "Today" on the viewer's own date, and names its year only
            // when it is not the viewer's current year. A deadline with a set time
            // (data-timed) adds it; one given as a date alone shows no time.
            const now = new Date();
            const date = parts({ day: "numeric", month: "short", year: "numeric" });
            let text = `${date.day} ${date.month}`;
            if (instant.getFullYear() !== now.getFullYear()) text += ` ${date.year}`;
            if (instant.toDateString() === now.toDateString()) text = "Today";
            if (this.$el.dataset.timed === "true") text += `, ${timeText()}`;
            this.$el.textContent = text;
        },
    }));

    // Drop zone around a native file input. The label stays a working label
    // for the input, so clicking it or tabbing to the input and pressing
    // Enter opens the picker without any of this. Dragging adds the drop
    // path: the dropped file is handed to the input through a DataTransfer,
    // so the form submits it like a picked one.
    Alpine.data("fileDropZone", () => ({
        dragging: false,
        fileName: "",
        fileSize: "",
        init() {
            this.readInput();
        },
        input() {
            return this.$el.querySelector('input[type="file"]');
        },
        enter() {
            this.dragging = true;
        },
        // dragleave fires when the pointer crosses into a child of the label
        // too; only a leave to outside the label ends the drag-over state.
        leave(event) {
            if (!event.currentTarget.contains(event.relatedTarget)) this.dragging = false;
        },
        drop(event) {
            this.dragging = false;
            const files = event.dataTransfer && event.dataTransfer.files;
            if (!files || files.length === 0) return;
            const transfer = new DataTransfer();
            transfer.items.add(files[0]);
            const input = this.input();
            input.files = transfer.files;
            input.dispatchEvent(new Event("change", { bubbles: true }));
        },
        readInput() {
            const file = this.input().files[0];
            this.fileName = file ? file.name : "";
            this.fileSize = file ? this.formatSize(file.size) : "";
        },
        formatSize(bytes) {
            let size = bytes;
            for (const unit of ["bytes", "KB", "MB"]) {
                if (size < 1024 || unit === "MB") {
                    return unit === "bytes" ? `${size} ${unit}` : `${size.toFixed(1)} ${unit}`;
                }
                size /= 1024;
            }
        },
        hasFile() {
            return this.fileName !== "";
        },
        showPrompt() {
            return !this.dragging && !this.hasFile();
        },
        showFile() {
            return !this.dragging && this.hasFile();
        },
        zoneClass() {
            return this.dragging
                ? "border-solid border-primary bg-surface"
                : "border-dashed border-border bg-surface-2";
        },
    }));

    // A password input with a button that shows and hides the typed text.
    // The button's copy sits in data-* attributes on the root element.
    // A mouse or touch click leaves focus and the caret in the input; only
    // the keyboard moves focus to the button.
    Alpine.data("showHidePassword", () => ({
        visible: false,
        // The live region stays empty until the user acts, so loading the page
        // announces nothing.
        toggled: false,

        init() {
            // Inside a getter, $el is the element the directive sits on, so the
            // copy is read once here from the root.
            this._copy = this.$root.dataset;
            this._form = this.$root.closest("form");
            this._mask = () => this.mask();
            // Back/forward cache restores the page as it was left, shown
            // password included.
            this._onPageShow = (event) => {
                if (event.persisted) this.mask();
            };
            if (this._form) this._form.addEventListener("submit", this._mask);
            window.addEventListener("pageshow", this._onPageShow);
        },

        destroy() {
            if (this._form) this._form.removeEventListener("submit", this._mask);
            window.removeEventListener("pageshow", this._onPageShow);
        },

        // Changing an input's type resets its caret, so the type is set
        // directly and the selection put back in the same task: a deferred
        // restore would pull the caret back after keystrokes typed in between.
        toggle() {
            const input = this.$refs.input;
            const { selectionStart, selectionEnd, selectionDirection } = input;
            this.visible = !this.visible;
            this.toggled = true;
            input.type = this.visible ? "text" : "password";
            if (selectionStart === null || selectionEnd === null) return;
            // The browser rebuilds the field's inner editor at the next layout
            // and drops the selection then, so layout is forced before the
            // selection is put back.
            input.getBoundingClientRect();
            input.setSelectionRange(selectionStart, selectionEnd, selectionDirection ?? undefined);
        },

        // Sets the type straight away as well as through the binding: Alpine
        // applies bindings on a later tick, and the browser reads the field for
        // password saving as the form submits.
        mask() {
            this.visible = false;
            this.$refs.input.type = "password";
        },

        get masked() {
            return !this.visible;
        },
        get inputType() {
            return this.visible ? "text" : "password";
        },
        get buttonLabel() {
            return this.visible ? this._copy.hideLabel : this._copy.showLabel;
        },
        get liveText() {
            if (!this.toggled) return "";
            return this.visible ? this._copy.shownText : this._copy.hiddenText;
        },
    }));

    // A page's Back link. Stepping back through history returns the learner to
    // whichever page sent them here; the link's href is the dashboard, used when
    // there is no such page. document.referrer can be stale after an htmx-boosted
    // navigation, which is accepted.
    //
    // data-forward-path is the page this page's call to action leads to. A
    // learner returning from it, or from any page beneath it, has already been
    // here, so stepping back would only bounce them between the two pages;
    // the href takes them to the dashboard instead. The same goes for a page
    // that sends them straight back here, such as the login page once they are
    // signed in, so the attribute takes several paths, separated by spaces.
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
            const bouncingPaths = (this.$el.dataset.forwardPath || "").split(" ").filter(Boolean);
            return !bouncingPaths.some((path) => referrer.pathname.startsWith(path));
        },
    }));
});
