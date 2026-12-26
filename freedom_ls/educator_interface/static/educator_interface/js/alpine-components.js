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

    // A row of the learner's other educator conversations, which opens the
    // conversation under itself. Closing discards it, so opening fetches it
    // again. The region is not hidden while empty: the thread scrolls its log to
    // the newest message as it starts.
    Alpine.data("otherEducatorConversation", () => ({
        open: false,
        loading: false,
        failed: false,
        // Declared here so each row keeps its own: Alpine writes an undeclared
        // name to the outermost scope.
        _region: null,
        _onBeforeSwap: null,
        _onAfterRequest: null,
        get idle() {
            return !this.loading;
        },
        init() {
            this._region = this.$refs.region;
            // The thread's own requests (load earlier) bubble through the
            // region too, so both listeners check whose request it is.
            this._onBeforeSwap = (event) => {
                if (event.target !== this._region || event.detail.xhr.status === 200) {
                    return;
                }
                // The handlers on document would swap a refusal's dialog markup
                // into the row or open it as a dialog.
                event.stopPropagation();
                event.detail.shouldSwap = false;
                event.detail.isError = false;
            };
            // Fires for success, server errors, network errors and timeouts.
            this._onAfterRequest = (event) => {
                if (event.detail.elt !== this._region) {
                    return;
                }
                this.loading = false;
                this.open = event.detail.xhr.status === 200;
                this.failed = !this.open;
            };
            this._region.addEventListener("htmx:beforeSwap", this._onBeforeSwap);
            this._region.addEventListener("htmx:afterRequest", this._onAfterRequest);
        },
        destroy() {
            this._region.removeEventListener("htmx:beforeSwap", this._onBeforeSwap);
            this._region.removeEventListener("htmx:afterRequest", this._onAfterRequest);
        },
        toggle() {
            if (this.loading) {
                return;
            }
            if (this.open) {
                this._region.replaceChildren();
                this.open = false;
                return;
            }
            this.failed = false;
            this.loading = true;
            window.htmx.trigger(this._region, "openConversation");
        },
    }));

    // The cohort rows of the Edit roles dialog. Add cohort searches the cohorts
    // sent as JSON and adds a row set to Cohort viewer; names are written with
    // x-text only. A ticked organisation role that includes another role, or
    // Cohort admin, says so.
    Alpine.data("roleScreen", () => ({
        added: [],
        listed: [],
        cohorts: [],
        inclusion: { includers: {}, cohort_admin_includers: [] },
        ticked: [],
        searching: false,
        query: "",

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
            this.listed = Array.from(
                this.$root.querySelectorAll('[data-cohort-row] input[name="cohort"]'),
            ).map((input) => input.value);
            this.syncTicked();
        },

        toggleSearch() {
            this.searching = !this.searching;
            if (this.searching) {
                this.$nextTick(() => this.$refs.search.focus());
            }
        },

        addCohort(cohort) {
            this.added.push({ pk: cohort.pk, name: cohort.name });
            this.listed.push(cohort.pk);
            this.query = "";
            this.searching = false;
            // The pressed button goes with the search, so move on to the new
            // row's role choice, which exists after the next tick.
            this.$nextTick(() => document.getElementById("cohort-role-" + cohort.pk).focus());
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

    // The text of a content preview, indexed so a quote can be found in it.
    // White space is left out of the index: the browser, the markup and an
    // edit to the source all vary it without changing the words. `gaps` says
    // where a space belongs when text is read back out. An equation holds its
    // text three times over (cotton/equation.html): only the copy on screen counts.
    const COMMENT_BLOCKS =
        "p, li, h1, h2, h3, h4, h5, h6, td, th, dt, dd, pre, blockquote, figcaption, " +
        "label, button, section, div";
    const UNREAD_TEXT =
        "script, style, noscript, template, svg, textarea, " +
        "[role='math'] > [hidden], .katex-mathml";
    const QUOTE_CONTEXT = 64;

    function indexText(root) {
        const text = [];
        const nodes = [];
        const offsets = [];
        const gaps = [];
        const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, (node) =>
            node.parentElement.closest(UNREAD_TEXT)
                ? NodeFilter.FILTER_REJECT
                : NodeFilter.FILTER_ACCEPT,
        );
        let gap = false;
        let block = null;
        while (walker.nextNode()) {
            const node = walker.currentNode;
            const itsBlock = node.parentElement.closest(COMMENT_BLOCKS);
            if (itsBlock !== block) gap = true;
            block = itsBlock;
            for (let offset = 0; offset < node.data.length; offset += 1) {
                if (/\s/.test(node.data[offset])) {
                    gap = true;
                    continue;
                }
                text.push(node.data[offset]);
                nodes.push(node);
                offsets.push(offset);
                gaps.push(gap);
                gap = false;
            }
        }
        return { solid: text.join(""), text, nodes, offsets, gaps };
    }

    function readIndex(index, start, end) {
        let read = "";
        for (let i = start; i < end; i += 1) {
            read += (index.gaps[i] && i > start ? " " : "") + index.text[i];
        }
        return read;
    }

    function indexRange(index, start, end) {
        const range = document.createRange();
        range.setStart(index.nodes[start], index.offsets[start]);
        range.setEnd(index.nodes[end - 1], index.offsets[end - 1] + 1);
        return range;
    }

    // The first indexed character at or after the start of `range`, or, with
    // `past` set, at or after its end.
    function boundaryIndex(index, range, past) {
        let low = 0;
        let high = index.nodes.length;
        while (low < high) {
            const middle = (low + high) >> 1;
            const side = range.comparePoint(index.nodes[middle], index.offsets[middle]);
            // A point at the range's end counts as inside it, yet the character
            // that follows the point is not.
            const atEnd =
                index.nodes[middle] === range.endContainer &&
                index.offsets[middle] === range.endOffset;
            const before = past ? side <= 0 && !atEnd : side < 0;
            if (before) low = middle + 1;
            else high = middle;
        }
        return low;
    }

    // What a comment on `range` stores, or null when it holds no text.
    function quoteOf(index, range) {
        const start = boundaryIndex(index, range, false);
        const end = boundaryIndex(index, range, true);
        if (end <= start) return null;
        const before = readIndex(index, Math.max(0, start - QUOTE_CONTEXT), start);
        const after = readIndex(index, end, Math.min(index.text.length, end + QUOTE_CONTEXT));
        return {
            quote: readIndex(index, start, end),
            prefix: before.slice(-QUOTE_CONTEXT),
            suffix: after.slice(0, QUOTE_CONTEXT),
        };
    }

    // How many characters two strings share, counted from the start of both or,
    // with `fromEnd`, from the end.
    function sharedLength(a, b, fromEnd) {
        const limit = Math.min(a.length, b.length);
        let count = 0;
        while (
            count < limit &&
            (fromEnd ? a.at(-1 - count) === b.at(-1 - count) : a[count] === b[count])
        ) {
            count += 1;
        }
        return count;
    }

    // The range of a stored quote, or null when the text no longer has it. Of
    // several matches, the one whose surrounding text is most like the stored
    // text wins.
    function findQuote(index, stored) {
        const solid = (value) => value.replace(/\s+/g, "");
        const quote = solid(stored.quote);
        if (!quote) return null;
        const prefix = solid(stored.prefix);
        const suffix = solid(stored.suffix);
        let best = null;
        for (
            let at = index.solid.indexOf(quote);
            at !== -1;
            at = index.solid.indexOf(quote, at + 1)
        ) {
            const end = at + quote.length;
            const before = index.solid.slice(Math.max(0, at - prefix.length), at);
            const after = index.solid.slice(end, end + suffix.length);
            const score = sharedLength(before, prefix, true) + sharedLength(after, suffix, false);
            if (best === null || score > best.score) best = { at, end, score };
        }
        return best && indexRange(index, best.at, best.end);
    }

    // Where a range shows on screen: its first line, or the nearest shown
    // ancestor for text inside a closed widget.
    function rangeTop(range) {
        const rect = Array.from(range.getClientRects()).find((box) => box.height > 0);
        if (rect) return rect.top;
        let element = range.startContainer.parentElement;
        while (element && element.getClientRects().length === 0) element = element.parentElement;
        return element ? element.getBoundingClientRect().top : 0;
    }

    // A browser without the Custom Highlight API shows each comment's quote in
    // the comment instead.
    const canHighlight = Boolean(window.CSS && CSS.highlights);

    function setHighlight(name, ranges) {
        if (!canHighlight) return;
        if (ranges.length === 0) CSS.highlights.delete(name);
        else CSS.highlights.set(name, new Highlight(...ranges));
    }

    // On a form whose text is kept nowhere until it is sent: leaving the page
    // with text in it asks first.
    Alpine.data("unsentText", () => ({
        _guard: null,
        init() {
            const form = this.$el;
            this._guard = (event) => {
                const field = form.querySelector("textarea");
                if (field && field.value.trim() !== "") event.preventDefault();
            };
            window.addEventListener("beforeunload", this._guard);
        },
        destroy() {
            window.removeEventListener("beforeunload", this._guard);
        },
    }));

    // A content preview with its comments (partials/content_with_comments.html).
    // It turns a selection into a comment's quote, highlights commented text and
    // places each comment level with its text. The column is swapped by htmx
    // after a save, so nothing in it is held on to: `_readColumn` reads it anew.
    Alpine.data("contentComments", () => ({
        _root: null,
        _content: null,
        _column: null,
        _button: null,
        _items: [],
        _draftRange: null,
        _selected: null,
        _active: null,
        _linked: null,
        _guarded: null,
        _wide: null,
        _observer: null,
        _listeners: null,
        _selectionTimer: null,
        _frame: null,
        showResolved: false,

        init() {
            this._root = this.$el;
            this._content = this._root.querySelector("[data-comment-content]");
            this._column = this._root.querySelector("#content-comments");
            this._button = this._root.querySelector("[data-comment-selection]");
            this._root.setAttribute("data-ready", "");
            this._wide = window.matchMedia("(min-width: 1024px)");
            this._observer = new ResizeObserver(() => this._place());
            this._listeners = new AbortController();
            const signal = this._listeners.signal;
            const listen = (target, type, handler) =>
                target.addEventListener(type, handler, { signal });

            listen(document, "selectionchange", () => this._noteSelection());
            listen(this._content, "click", (event) => this._pickHighlight(event));
            // Pressing the button must not clear the selection it is for.
            listen(this._button, "pointerdown", (event) => event.preventDefault());
            listen(this._button, "mousedown", (event) => event.preventDefault());
            listen(this._button, "click", () => this._startComment(this._selected));
            listen(this._column, "mousedown", (event) => {
                if (event.target.closest("[data-comment-page]")) event.preventDefault();
            });
            listen(this._column, "click", (event) => this._onColumnClick(event));
            listen(this._column, "change", (event) => {
                if (event.target.matches("[data-show-resolved-toggle]")) {
                    this.toggleResolved(event.target.checked);
                }
            });
            listen(this._column, "focusin", (event) => {
                // A press focuses before it clicks, and activating moves the comment:
                // the click would miss. `_onColumnClick` activates for the mouse.
                const comment = event.target.closest("[data-comment]");
                if (comment && event.target.matches(":focus-visible")) this._activate(comment);
            });
            listen(this._column, "keydown", (event) => this._onColumnKeydown(event));
            listen(document, "htmx:confirm", (event) => this._guardLeaving(event));
            // On the column, so its own focus comes before the panel framework's, which
            // would scroll the content to the column's heading.
            listen(this._column, "htmx:afterSwap", (event) => {
                if (event.detail.target === this._column) this._onColumnSwap();
            });
            // Registered after the panel framework's own listener, which would swap
            // the "no longer available" dialog into the column, over the typed text.
            listen(document, "htmx:beforeSwap", (event) => {
                this._refuseUnavailable(event);
                this._holdHeight(event);
            });
            // From the first thing the person does, where to look is up to them.
            ["wheel", "touchstart", "pointerdown", "keydown"].forEach((type) =>
                listen(document, type, () => {
                    this._linked = null;
                }),
            );
            this._observer.observe(this._content);
            // Widgets inside the content start after this and may rewrite their text.
            this.$nextTick(() => {
                if (signal.aborted) return;
                this._linked = this._column.querySelector("[data-comment-linked]");
                this._readColumn();
                if (!this._linked) return;
                this._activate(this._linked);
                this._linked.focus({ preventScroll: true });
            });
        },

        destroy() {
            this._listeners.abort();
            this._observer.disconnect();
            clearTimeout(this._selectionTimer);
            cancelAnimationFrame(this._frame);
            setHighlight("content-comment", []);
            setHighlight("content-comment-active", []);
        },

        _list() {
            return this._column.querySelector("[data-comment-list]");
        },
        _box() {
            return this._column.querySelector("[data-comment-box]");
        },

        // Shows or hides the resolved comments for the tick box's state, which the
        // server renders into the column and which every post carries back. A
        // refused reply to a resolved comment stays shown, so its error can be
        // read. Without JavaScript nothing is hidden and the tick box stays hidden.
        _applyResolved() {
            const list = this._list();
            this.showResolved = list.dataset.showResolved === "1";
            const box = this._column.querySelector("[data-show-resolved-box]");
            if (box) {
                box.hidden = false;
                box.querySelector("[data-show-resolved-toggle]").checked = this.showResolved;
            }
            this._column.querySelectorAll("[data-show-resolved-input]").forEach((input) => {
                input.value = this.showResolved ? "1" : "";
            });
            let shown = 0;
            list.querySelectorAll("[data-comment]").forEach((element) => {
                const keep =
                    this.showResolved ||
                    !element.hasAttribute("data-comment-resolved") ||
                    Boolean(element.querySelector("[aria-invalid='true']"));
                element.hidden = !keep;
                if (keep) shown += 1;
            });
            const none = list.querySelector("[data-no-open-comments]");
            if (none) none.hidden = shown > 0;
        },

        toggleResolved(shown) {
            this.showResolved = shown;
            this._list().dataset.showResolved = shown ? "1" : "";
            this._readColumn();
        },

        // Finds every comment's text again and orders the comments by it, with
        // those that have no place in the text first. They go last when a link
        // opened the preview at a comment on some text: piled above it, they
        // would push it away from what it is about.
        _readColumn() {
            this._applyResolved();
            const index = indexText(this._content);
            const list = this._list();
            // Hidden comments are ordered too: the list's order breaks ties on the
            // next read, so it has to stay the server's order for all of them.
            const comments = Array.from(list.querySelectorAll("[data-comment]"), (element) => ({
                element,
                range: findQuote(index, {
                    quote: element.dataset.quote,
                    prefix: element.dataset.quotePrefix,
                    suffix: element.dataset.quoteSuffix,
                }),
            }));
            const linked = comments.find(
                ({ element }) => !element.hidden && element.hasAttribute("data-comment-linked"),
            );
            const placeless = linked && linked.range ? 1 : -1;
            comments.sort((a, b) => {
                if (!a.range || !b.range) {
                    return placeless * (Number(Boolean(b.range)) - Number(Boolean(a.range)));
                }
                return a.range.compareBoundaryPoints(Range.START_TO_START, b.range);
            });
            this._items = comments.filter(({ element }) => !element.hidden);
            comments.forEach(({ element, range }) => {
                list.append(element);
                const quote = element.querySelector("[data-comment-quote]");
                if (quote) quote.classList.toggle("lg:sr-only", Boolean(range) && canHighlight);
                this._observer.observe(element);
            });
            const box = this._box();
            this._observer.observe(box);
            if (!box.hidden) {
                this._draftRange = findQuote(index, {
                    quote: box.elements.quote.value,
                    prefix: box.elements.quote_prefix.value,
                    suffix: box.elements.quote_suffix.value,
                });
                this._showQuotePreview();
            }
            list.setAttribute("data-placed", "");
            this._draw();
            this._place();
        },

        _onColumnSwap() {
            this._active = null;
            this._guarded = null;
            this._draftRange = null;
            this._readColumn();
            const added = this._column.querySelector("[data-comment-added]");
            this._root.querySelector("[data-comment-status]").textContent = added ? "Saved." : "";
            if (added) {
                this._activate(added);
                added.focus({ preventScroll: this._wide.matches });
                return;
            }
            const refused = this._column.querySelector("[aria-invalid='true']");
            if (!refused) return;
            this._keepUnsaved(refused.form);
            refused.focus({ preventScroll: true });
        },

        // Right after this event the dialog takes what the forms hold as saved. A
        // refused form's text is not, so its fields are empty for that moment.
        _keepUnsaved(form) {
            const typed = this._fields(form).map((field) => [field, field.value, field.checked]);
            this._clear(form);
            queueMicrotask(() => {
                typed.forEach(([field, value, checked]) => {
                    if (field.type === "checkbox") field.checked = checked;
                    else field.value = value;
                });
                if (this._draft()) this._announceEdit(form);
            });
        },

        // A swapped-in column has no height until its comments are placed. A
        // preview scrolled further than its content reaches would jump to the
        // top in between, so the column keeps its height until then.
        _holdHeight(event) {
            const { target, shouldSwap } = event.detail;
            if (target !== this._column || !shouldSwap) return;
            this._column.style.minHeight = `${this._column.offsetHeight}px`;
        },

        // Shows the form's own error, with the text still in it, when what is
        // commented on is gone.
        _refuseUnavailable(event) {
            const { target, xhr, requestConfig } = event.detail;
            if (target !== this._column || ![403, 404].includes(xhr.status)) return;
            event.detail.shouldSwap = false;
            event.detail.isError = true;
            requestConfig.panelErrorShown = false;
        },

        _draw() {
            const active = this._items.find(({ element }) => element === this._active);
            const strong = [active && active.range, this._draftRange].filter(Boolean);
            const soft = this._items
                .map(({ range }) => range)
                .filter((range) => range && !strong.includes(range));
            setHighlight("content-comment", soft);
            setHighlight("content-comment-active", strong);
        },

        _activate(comment) {
            if (this._active === comment) return;
            if (this._active) this._active.removeAttribute("data-active");
            this._active = comment;
            if (comment) comment.setAttribute("data-active", "");
            this._draw();
            this._place();
        },

        // Keeps the comment a link opened the preview at in view while the page
        // settles: the comments slide into place, and a picture that loads moves
        // them. One too tall to centre shows from its top.
        async _showLinked() {
            const comment = this._linked;
            const slides = comment.getAnimations().map((slide) => slide.finished);
            await Promise.allSettled(slides);
            if (this._linked !== comment || !comment.isConnected) return;
            const tall = comment.offsetHeight > window.innerHeight / 2;
            comment.scrollIntoView({ block: tall ? "start" : "center" });
        },

        // Places the open box and the comments down the column, each level with
        // its text. The one being read or written moves those before it up, as far
        // as the top of the column: none may go where it cannot be scrolled to.
        _place() {
            cancelAnimationFrame(this._frame);
            this._frame = requestAnimationFrame(() => {
                this._placeNow();
                this._column.style.minHeight = "";
                if (this._linked) this._showLinked();
            });
        },
        _placeNow() {
            const list = this._list();
            if (!list || list.getClientRects().length === 0) return;
            if (!this._wide.matches) {
                list.style.minHeight = "";
                return;
            }
            const gap = 12;
            const origin = list.getBoundingClientRect().top;
            const box = this._box();
            const wanted = (range) => (range ? Math.max(0, rangeTop(range) - origin) : 0);
            const places = this._items.map(({ element, range }) => ({
                element,
                top: wanted(range),
            }));
            if (!box.hidden) {
                const top = wanted(this._draftRange);
                const at = places.findIndex((place) => place.top >= top);
                places.splice(at === -1 ? places.length : at, 0, { element: box, top });
            }
            const height = (place) => place.element.offsetHeight + gap;
            const active = this._items.find(({ element }) => element === this._active);
            const lead = box.hidden
                ? active && active.range && active.element
                : this._draftRange && box;
            const leadAt = places.findIndex((place) => place.element === lead);
            for (let i = leadAt - 1; i >= 0; i -= 1) {
                const room = places[i + 1].top - height(places[i]);
                places[i].top = Math.max(0, Math.min(places[i].top, room));
            }
            for (let i = 1; i < places.length; i += 1) {
                const above = places[i - 1];
                places[i].top = Math.max(places[i].top, above.top + height(above));
            }
            places.forEach(({ element, top }) =>
                element.style.setProperty("--comment-top", `${Math.round(top)}px`),
            );
            const last = places.at(-1);
            list.style.minHeight = last ? `${Math.round(last.top + height(last))}px` : "";
        },

        // ── Selecting text ────────────────────────────────────────────────
        _currentSelection() {
            const selection = document.getSelection();
            if (!selection || selection.isCollapsed || selection.rangeCount === 0) return null;
            const range = selection.getRangeAt(0).cloneRange();
            if (!range.intersectsNode(this._content)) return null;
            // A triple click ends its selection at the start of the next block,
            // which for the last paragraph lies outside the content.
            const content = document.createRange();
            content.selectNodeContents(this._content);
            if (range.compareBoundaryPoints(Range.START_TO_START, content) < 0) {
                range.setStart(content.startContainer, content.startOffset);
            }
            if (range.compareBoundaryPoints(Range.END_TO_END, content) > 0) {
                range.setEnd(content.endContainer, content.endOffset);
            }
            return range.toString().trim() === "" ? null : range;
        },
        // Waits for the selection to settle, so the button does not chase it.
        _noteSelection() {
            clearTimeout(this._selectionTimer);
            this._selectionTimer = setTimeout(() => {
                this._selected = this._currentSelection();
                this._showButton();
            }, 150);
        },
        _showButton() {
            const rects = this._selected ? Array.from(this._selected.getClientRects()) : [];
            const last = rects.filter((rect) => rect.width > 0).pop();
            this._button.hidden = !last;
            if (!last) return;
            const root = this._root.getBoundingClientRect();
            const content = this._content.getBoundingClientRect();
            const left = Math.min(last.right, content.right - this._button.offsetWidth);
            this._button.style.left = `${Math.max(0, left - root.left)}px`;
            this._button.style.top = `${last.bottom - root.top + 6}px`;
        },
        // A click on commented text brings its comment forward. Of nested
        // highlights the shortest is meant.
        _pickHighlight(event) {
            if (this._currentSelection()) return;
            const { clientX, clientY } = event;
            const isHit = (rect) =>
                clientX >= rect.left &&
                clientX <= rect.right &&
                clientY >= rect.top &&
                clientY <= rect.bottom;
            const hit = this._items
                .filter(({ range }) => range && Array.from(range.getClientRects()).some(isHit))
                .sort((a, b) => a.range.toString().length - b.range.toString().length)[0];
            this._activate(hit ? hit.element : null);
            if (hit && !this._wide.matches) hit.element.scrollIntoView({ block: "center" });
        },

        // ── The comment box ───────────────────────────────────────────────
        _startComment(range) {
            // A comment already begun moves to the new selection with its text.
            if (!this._box().hidden) this._openBox(range);
            else this._whenNoDraft(() => this._openBox(range));
        },
        _openBox(range) {
            this._closeReplies();
            const box = this._box();
            const found = range ? quoteOf(indexText(this._content), range) : null;
            box.elements.quote.value = found ? found.quote : "";
            box.elements.quote_prefix.value = found ? found.prefix : "";
            box.elements.quote_suffix.value = found ? found.suffix : "";
            const tooLong =
                found !== null && found.quote.length > Number(this._root.dataset.quoteLimit);
            box.querySelector("[data-quote-too-long]").hidden = !tooLong;
            box.querySelector("button[type='submit']").disabled = tooLong;
            this._draftRange = found ? range : null;
            this._showQuotePreview();
            box.hidden = false;
            this._button.hidden = true;
            this._selected = null;
            document.getSelection().removeAllRanges();
            this._activate(null);
            this._draw();
            this._placeNow();
            box.elements.text.focus({ preventScroll: true });
            box.scrollIntoView({ block: "nearest" });
        },
        // The box is pinned away from its text on a small screen, so it says
        // which text it is about.
        _showQuotePreview() {
            const box = this._box();
            const preview = box.querySelector("[data-quote-preview]");
            preview.textContent = box.elements.quote.value;
            preview.hidden = !box.elements.quote.value;
        },
        _closeBox() {
            const box = this._box();
            this._clear(box);
            this._announceEdit(box);
            box.hidden = true;
            this._draftRange = null;
            this._draw();
            this._place();
            this._column.querySelector("[data-comment-page]").focus({ preventScroll: true });
        },

        // ── Replies ───────────────────────────────────────────────────────
        _openReply(comment) {
            if (!this._box().hidden) this._closeBox();
            this._closeReplies();
            const form = comment.querySelector("[data-reply-box]");
            form.hidden = false;
            comment.querySelector("[data-reply-open]").hidden = true;
            this._activate(comment);
            form.elements.text.focus({ preventScroll: this._wide.matches });
        },
        _closeReplies() {
            this._column.querySelectorAll("[data-reply-box]:not([hidden])").forEach((form) => {
                this._clear(form);
                this._announceEdit(form);
                form.hidden = true;
                form.closest("[data-comment]").querySelector("[data-reply-open]").hidden = false;
            });
        },
        _cancelReply(comment) {
            this._closeReplies();
            comment.querySelector("[data-reply-open] button").focus({ preventScroll: true });
        },

        _onColumnClick(event) {
            const comment = event.target.closest("[data-comment]");
            const pressed = (selector) => event.target.closest(selector) !== null;
            if (pressed("[data-comment-page]")) this._startComment(this._currentSelection());
            else if (pressed("[data-comment-cancel]")) this._closeBox();
            else if (pressed("[data-guard-keep]")) this._keepDraft();
            else if (pressed("[data-guard-discard]")) this._discardDraft();
            else if (pressed("[data-reply-cancel]")) this._cancelReply(comment);
            else if (pressed("[data-reply-open] button")) {
                this._whenNoDraft(() => this._openReply(comment));
            } else if (comment) this._activate(comment);
        },
        // Escape leaves an empty box only. With text in it, the dialog's own
        // discard question answers.
        _onColumnKeydown(event) {
            if (event.key !== "Escape" || this._draft()) return;
            const reply = event.target.closest("[data-reply-box]");
            if (!reply && !event.target.closest("[data-comment-box]")) return;
            event.preventDefault();
            event.stopPropagation();
            if (reply) this._cancelReply(reply.closest("[data-comment]"));
            else this._closeBox();
        },

        // ── Unsaved text ──────────────────────────────────────────────────
        // What a person fills in, by typing, selecting or ticking.
        _fields(form) {
            return Array.from(
                form.querySelectorAll("textarea, [name^='quote'], input[type='checkbox']"),
            );
        },
        _clear(form) {
            this._fields(form).forEach((field) => {
                if (field.type === "checkbox") field.checked = false;
                else field.value = "";
            });
        },
        // A value set from script fires no event, and the dialog only looks for
        // unsaved text on one.
        _announceEdit(form) {
            form.dispatchEvent(new Event("input", { bubbles: true }));
        },
        // The text area holding text that is not saved, if any.
        _draft() {
            return Array.from(
                this._column.querySelectorAll("form:not([hidden]) textarea"),
            ).find((field) => field.value.trim() !== "");
        },
        // Does `proceed` at once, or, when text would be lost, once the person
        // agrees to drop it.
        _whenNoDraft(proceed) {
            if (!this._draft()) {
                proceed();
                return;
            }
            this._guarded = proceed;
            this._guard().hidden = false;
            this._guard().querySelector("[data-guard-keep]").focus({ preventScroll: true });
        },
        _guard() {
            return this._column.querySelector("[data-comment-guard]");
        },
        _keepDraft() {
            this._guarded = null;
            this._guard().hidden = true;
            this._draft().focus({ preventScroll: true });
        },
        _discardDraft() {
            const proceed = this._guarded;
            this._guarded = null;
            this._guard().hidden = true;
            this._closeReplies();
            if (!this._box().hidden) this._closeBox();
            proceed();
        },
        // Previous and Next replace the whole preview, the box included.
        _guardLeaving(event) {
            const target = event.detail.target;
            if (!target || target === this._column || !target.contains(this._root)) return;
            if (!this._draft()) return;
            event.preventDefault();
            this._whenNoDraft(() => event.detail.issueRequest(true));
        },
    }));
});
