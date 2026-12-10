# Admin sidebar button does nothing on a window 1280px wide or narrower

Found while rendering the user manual (flow `force-delete-a-user`, 2026-12-08).

## Bug: the admin sidebar cannot be opened at 1280px

- **Who:** a superuser in the Django admin (django-unfold 0.98.0).
- **Expected:** the sidebar button at the top left of every admin page opens the admin sidebar.
- **Actual:** at a window 1280px wide, the sidebar starts hidden and the button does nothing, however often it is clicked. With the sidebar shut, an admin page has no link back to **Site administration**. The only way back is the user menu, then **Admin Panel**, then the section list below the dashboard.
- **Cause seen:** in unfold's `static/unfold/js/app.js`, `sidebarOpen` is a method. At a width of 1280px or less it returns `false`. `sidebarToggle()` runs `this.sidebarOpen = !this.sidebarOpen`. That negates the function, not its result, so it always stores `false`.
- **Evidence:** `docs/user_manual/images/admin-force-delete-a-user-09.png` in the First-Class-LMS concrete project.

### Reproduce

1. Set the browser window to 1280x800.
2. Sign in as a superuser and open any admin change list, such as Users.
3. Click the sidebar button at the top left. The sidebar stays closed.
4. Widen the window past 1280px. The sidebar shows.

The bug is in a third-party package. Whoever picks this up decides between a fix upstream in unfold, a version pin, or an FLS-side override.
