# Answers: user-manual-bugs-message-a-learner

Asked by `/sdd:start` before the spec was written.

- Q: The quick view sits above the sticky header on purpose (z-index 40 against the header's 30), and the Messages panel lives inside the header, so it is trapped underneath. How should the fix make the Messages panel win? → A: Top layer: render the header's Messages panel as a popover in the browser's top layer, so it sits above the quick view and anything else, with no z-index race. The quick view stays open beside it. (asked up front)
- Q: Do the other header menus (account menu, notifications, any other header dropdown) get the same fix, if they show the same bug under an open quick view? → A: All header menus: fix every header dropdown a quick view can cover. (asked up front)
