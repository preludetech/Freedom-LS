# Learner Experience

_Last updated: 2026-12-21_

## Summary

- Anonymous (logged-out) visitors can browse the home page, the course catalogue, and individual course detail pages without creating an account. Login is required only at the committing action (enrolment or application). The personalised dashboard sections — In progress, Recommended courses, Learning history — are shown only to authenticated learners; anonymous visitors see a value-proposition hero instead, followed by the same course-discovery sections an authenticated learner sees, plus a **Your applications** panel when they have started an application.
- A site can group its courses into named categories and choose which of those get a section of their own on the dashboard, in the order the site declares. A course with no category, or whose category was not chosen for the dashboard, still shows — it falls back to the **Available courses** section, so nothing drops off the page.
- Each course listing entry shows an **access-model badge** (Free / By application) so a visitor can tell the access model before clicking through. Each course displays learning outcomes, difficulty, estimated duration, and a description; the acquisition CTA wording is action-forward: free courses show "Enrol for free", application-gated courses show "Apply now" (or "View my application" for a returning applicant, or "Apply again" once their application is closed).
- A course can show a **price**: a fixed amount, a range, a discounted amount or "price on request". The price is for display only, because FLS takes no payment. See [Course Prices](#course-prices).
- An application-gated course can carry an author-written **application form**. When it does, "Apply now" takes the applicant into it, page by page, then through a check-your-answers page, before the application is submitted once. A gated course with no form asks for confirmation and then shows a status page. An application has a state the applicant can see, can be withdrawn while it is open, and can be started again once it is closed. See [applying to a course](#applying-to-a-course).
- **"Apply now" needs no account.** An anonymous visitor gives their name and email and is emailed a link straight away; they complete and submit the application without a password, and finish their account from that link. The same link lets them pick up an unfinished application on another device. See [applying without an account](#applying-to-a-course).
- Independently of access type, a course also has a visibility state — published, coming soon, or hidden — that governs whether it's discoverable and enrollable; see [Course Visibility](#course-visibility-coming-soon--hidden) below.
- The course player unlocks items in sequence and resumes automatically where the learner left off.
- A course can offer **reference material**, such as a glossary or regulations, outside its learning path. A learner who can open the course reads it from the course player at any time, without unlocking anything first, and reading it records no progress. Visitors see it listed on the course detail page. See [Reference Material](#reference-material).
- A registered learner can **revise a course's questions** in the course player. Once they finish a section, its scored choice questions join their revision bank, and a spaced-repetition scheduler decides which come back and when. See [Revision](#revision).
- Multi-page forms, quiz feedback (pass/fail, score, optional reveal of incorrect answers), and a course finish page are all built in. A quiz can be set to shuffle its pages, questions and answer options, with a different order for each learner and each re-sit. A quiz page can also serve a set number of questions drawn from a larger pool, with its own selection for each learner and each re-sit; a re-sit favours the questions that learner has seen least. A quiz can also require the learner to sign a declaration before every attempt. A quiz can carry a time limit, with a countdown while the learner sits it and an automatic submit when time runs out; see [quiz time limit](#quiz-time-limit). A quiz can also cap how many attempts a learner gets and make them wait after a failed one; see [quiz attempt limits](#quiz-attempt-limits).
- A topic, quiz or course part can require the learner to keep interacting with it. A learner who stops is warned, then sent to their dashboard or signed out, and the server enforces this even if the tab was closed. On a quiz, an author can also make leaving end the attempt. See [presence rule](#presence-rule).
- An author can set a **minimum learning time** on a topic, a course part or a quiz. The learner cannot move on from the topic or part, or start the quiz, until enough active time is recorded, and the page tells them how much is left. See [minimum learning time](#minimum-learning-time).
- A form, whether an application form or one in a course, can show a page, a question or a block of text only to learners whose earlier answers call for it. A learner sees and is counted against only what applies to them. See [Multi-Page Forms](#multi-page-forms).
- A form question can ask for text, a number, a date, a time, an email address, a URL, a phone number, a file upload, or a choice made from radio buttons, checkboxes or a dropdown. An answer that does not fit its question's type is refused at submission, with the reason shown on the question itself, rather than stored as typed.
- A registered learner sees each deadline as upcoming, due today, missed or closed, in the course player and on the dashboard card; the course detail page shows only the course's time limit as a length, the same for everyone. By default nothing is enforced, but staff can switch the mark off, close incomplete items after their deadline, and end course access after the time limit, each after an optional grace window, while the learner's progress is kept. Where the deadline policy allows it, a learner can pause and resume their own course from the course player. Staff can also pause the course, extend its deadlines or take an extension back. Learners are notified in-app as a deadline approaches, when it is due and when it is missed. See [Deadlines](#deadlines).
- Where a learner is studying through an organisation, that organisation's logo — or an initials monogram — and its name appear as a small, secondary mark in the course player. The site's own branding stays primary throughout.
- A course can belong to particular organisations, and only their learners see it unless it is public. Where a course has one organisation, the dashboard, the all-courses list and the course page name it, so same-titled versions of a course can be told apart. See [multi-tenancy and isolation](./multi-tenancy-and-isolation.md#organisations).
- Failures — a dead link, a refused permission, a form the site could not verify, too many attempts — show a branded, themed error page that carries its real HTTP status code and a route back into the app, rather than a generic framework fallback.
- A site has a public blog: an index of its published articles and a page for each article, readable without logging in. An article can carry an image, shown on its page, its cards and its social-sharing preview. See [Blog](#blog).
- A site footer with a copyright line and links to the site's terms of service and privacy policy appears on every page, shortened to a single line inside the course player. It is left off error pages and the form or quiz page a learner is answering.
- When a site turns on notifications, a learner sees a bell in the header telling them when someone else has registered them for a course. See [Notifications](./notifications.md).
- When a site turns on messaging, a learner has a Messages button in the header that shows their unread count and opens their recent conversations, and a messages page where they can read, reply and start a conversation with anyone they may message. A learner can message their educators out of the box; messaging other learners is off unless the site's messaging policy allows it. See [messaging](./messaging.md).

## Dashboard

![Learner dashboard](screenshots/learner_dashboard.png)

The learner dashboard serves as the home page at `/`. Its content branches on whether the visitor is authenticated.

**Anonymous visitors** see a value-proposition hero (a short headline, subtext, and a single "Browse all courses" CTA), followed by the site's course-discovery sections: any category sections it has declared, the catch-all **Available courses**, and **Coming soon** where a course isn't yet open for enrolment. The personalised sections — the "Welcome back" greeting, In progress, Recommended courses and Learning history — are not shown. The one exception is the **Your applications** panel (below), which an anonymous visitor sees for applications started in their browser session. They are omitted entirely rather than shown as "sign in to see this" placeholders.

![Anonymous home page with value-proposition hero and course discovery](screenshots/learner_home_anonymous.png)

**Authenticated learners** see the personalised greeting, then the discovery sections above alongside their own:

- **In progress** — courses the learner has started but not completed, ordered by recent activity, with courses they have merely been registered for behind those.
- **Recommended courses** — courses an administrator or a [registration rule](./registration-rules.md) has surfaced for the learner. A course drops off this list once the learner is registered for it, however that happens.
- **Learning history** — courses the learner has finished, most recently completed first.

Each category chosen for the dashboard gets a section of its own, headed by its title and description, in the order the site declared. A published course appears in exactly one section however many categories it carries. A coming-soon course is the exception: where its category is one the site shows on the dashboard, it appears both in that category's section and in **Coming soon**; where it has no category, or its category isn't shown, it appears only in Coming soon and never in Available courses. A category whose courses are all coming soon therefore gets a section of its own — one with nothing in it a learner can start yet — and it leads the page if the site's declared order puts it first. A learner has no control over any of this — no section can be hidden, reordered, or collapsed — and a section's "Browse all" link goes to the full catalogue, which cannot yet filter down to one category's courses.

Every section shows up to three courses at a time and pages through the rest, saying which ones are in view. Paging one section leaves the others where they are.

Each course card shows the course title, its registration status, and a progress percentage once the learner has started it, plus a low-emphasis "Details" link back to the course's [detail page](#course-detail-page). This link appears on every card in every state (in progress, completed, not yet registered, or coming soon) and on the "Available courses" grid, giving a consistent way back to the overview without competing with the card's primary action. A card does not name the course's category; the [detail page](#course-detail-page) does.

A course card names its organisation with its profile logo, else its logo, else its initials. An in-progress or registered card names the organisation the learner studies the course through. A card for a course the learner is not registered for names the course's organisation when it has exactly one. A completed card names none. On phones and tablets each course shows as a compact row with the same information. The site's default organisation is never named, on any surface.

How a site declares its categories and assigns courses to them is covered in [content editing workflow](./content-editing-workflow.md).

When application-gated courses are in use, the dashboard also shows a **Your applications** panel listing the learner's current applications and any rejected ones they have not applied again for. Each application shows its state, and its "Details" link opens the application's status page. A submitted one reads "Waiting for review". One whose form the learner has not finished reads "Not submitted", and says it will not be reviewed until it is finished; its status page has a "Continue application" button that resumes the form where they left it. A rejected application reads "Declined", and points the learner to the reason on its status page; it leaves the panel once the learner applies again. A withdrawn application is not listed. This panel is absent on installations offering only free courses. An anonymous visitor sees the panel for the applications their browser session has started, with no name or email shown on the page. The panel shows three applications at a time, paged like the course sections. Each application names its course's organisation (where it has exactly one), difficulty and status, with the same "Details" link as the course cards.

The site header shows **Log in** and **Sign up** affordances for anonymous visitors (carrying a `?next=` parameter so the visitor returns to the page they were on after authenticating). These affordances are absent from the header for authenticated users.

![Learner dashboard with the Your applications panel showing Not submitted, Declined and Approved applications](screenshots/learner_dashboard_applications.png)

## Course Listing

The course listing page is publicly accessible — no login is required to browse it. It shows all courses available on the current site. Each row names the course's organisation, where it has exactly one, its difficulty, status and price.

Each entry shows an **access-model badge** ("Free" or "By application") so a visitor can identify the access model before clicking through to the detail page.

![Course catalogue with Free and By-application access badges](screenshots/learner_catalogue_access_badges.png)

For authenticated learners, the listing additionally shows registration status (not registered, registered/in progress, or completed) and allows navigating directly to a registered course to resume. For anonymous visitors the "Not registered" status eyebrow is suppressed — the access badge serves as the at-a-glance signal instead. Card links point to the public course detail page for all visitors. Every row also carries the same low-emphasis "Details" link that appears on dashboard cards — identical wording and destination — in every row state, so anonymous, registered, and signed-in-but-unregistered visitors alike have an explicit way to the detail page, not only via the row's primary link.

![All-courses listing with a "Details" link on every row state](screenshots/learner_all_courses_details.png)

A course set to "coming soon" also appears in this listing, clearly badged, but as a plain link to its detail page rather than a course card with a registration action — there is no enrol, apply, or express-interest control on the listing itself. A "hidden" course does not appear in this listing at all, unless the learner is already registered for it. See [Course Visibility](#course-visibility-coming-soon--hidden).

![All-courses listing with a "Coming soon"-badged course](screenshots/learner_coming_soon_listing.png)

## Course Visibility (Coming Soon & Hidden)

Independently of a course's access type (free or application-gated), every course also has a **visibility** state: **published**, **coming soon**, or **hidden**. Visibility governs whether a course is discoverable and enrollable; access type governs how a learner enrols once it is. The two combine freely — for example, an application-gated course can be coming soon.

- **Published** is the default and is unchanged from the rest of this document: the course is discoverable everywhere and access is decided entirely by its access type.
- **Coming soon** courses are discoverable everywhere and clearly badged "Coming soon", but are not yet enrollable.
- **Hidden** courses are removed from discovery entirely.

A learner who is **already registered** for a course is unaffected by its visibility. Whether the course is coming soon or hidden, it stays on their dashboard, is reachable by direct URL, its content stays open, and they see the normal registered CTA. A visibility change never disrupts a learner partway through a course.

### Coming soon

![Coming-soon course detail page with the "I'm interested" control](screenshots/learner_coming_soon_detail.png)

In the course listing and on the dashboard, a coming-soon course is badged "Coming soon" and is a plain link through to its detail page — there is no enrol, apply, or express-interest control on the card or row itself.

On the course detail page, an unregistered learner sees an "I'm interested" control in place of the usual Start/Apply CTA. This expresses interest in the course — a lightweight, capacity-free waitlist — rather than enrolling the learner. Clicking it swaps the page, without a reload, to a quiet "Interested" confirmation alongside a "Remove interest" secondary action, so the learner can change their mind. Expressing interest is idempotent: clicking repeatedly (or across visits) never creates more than one interest record for that learner and course.

![Detail page after expressing interest, showing "Interested" and "Remove interest"](screenshots/learner_coming_soon_interested.png)

The confirmation copy sets a soft expectation that the learner will be told when the course is ready. In the current release, expressing interest only records that interest — no email or in-app notification is sent when the course later launches, because course launch is not one of the events FLS [notifications](./notifications.md) cover. Notify-on-launch is planned future work; see [roadmap](./roadmap.md).

There is deliberately no scarcity signalling anywhere in this flow: no queue position, no count of other interested learners, and no countdown to launch.

A coming-soon course's content stays locked: a learner who is not registered cannot open the course player, and is sent back to the detail page if they try.

### Hidden

A hidden course is removed from discovery entirely — it does not appear in the course listing, the dashboard, or any other browse surface. Its detail page returns a "not found" result for a learner who isn't already registered, the same as if the course didn't exist; a hidden course never confirms its own existence to a learner who stumbles onto its URL.

### Setting visibility

Visibility is set per course in the course's content file and takes effect on import; it is not something a learner or educator toggles in the app. See [content editing workflow](./content-editing-workflow.md) for how it's authored and [configuration and extension](./configuration-and-extension.md) for how access types and backends interact with it. The educator-facing view of visibility (badges, interest counts, drill-down to interested learners) is described in [educator-interface](./educator-interface.md).

## Course Detail Page

![Course detail page](screenshots/learner_course_detail.png)

The course detail page is publicly accessible. Anonymous visitors and authenticated learners alike can view:

- **Learning outcomes** — a list of what the learner will achieve.
- **Difficulty** — one of: beginner, intermediate, advanced, all levels (authored as `all_levels`).
- **Estimated duration** — a human-readable estimate of how long the course takes.
- **Description** — full course markdown description.
- **Access model** — whether the course is free or by application.
- **Table of contents** — all items are shown locked for visitors who are not registered, whether anonymous or signed in.
- **Reference** — the course's reference material, when it has any, listed alongside the table of contents. Only a learner who can open the course can read it.
- **Organisation** — where the course has exactly one, the page shows its name and mark and, if the organisation has written one, its bio. Neither appears for a course with several organisations or only the site's default one.

A single **Back** link returns the learner to the page they came from on this site, or to the dashboard when they did not arrive from another page on the site.

An author can flag a course as still being built so its table-of-contents surfaces are hidden entirely on this page — the lesson count, the "This course includes" lesson-count line, and the "Course content" section are omitted rather than shown empty, so an unfinished course never displays a "0 lessons" stat or a heading with nothing under it. This affects only what's shown on the detail page — it does not change a course's enrolment, access, or whether it's listed. See [content editing workflow](./content-editing-workflow.md) for how an author sets this.

**Acquisition CTA (not-registered visitors).** The CTA label and destination follow the course's access model, so new access models can supply their own wording. For the two access models that exist today:

- Free course → **"Enrol for free"**, which enrols the learner.
- Application-gated course, no prior application → **"Apply now"**, which starts an application.
- Application-gated course, application open or approved → **"View my application"**, which links to the learner's application status page.
- Application-gated course, application rejected or withdrawn → **"Apply again"**, with a link to the previous application. An applicant who has not yet confirmed their email sees "View my application" instead.

The CTA label is action-forward and does not mention login. An anonymous visitor who clicks "Apply now" starts applying straight away (see [Applying to a Course](#applying-to-a-course)); one who clicks either of the others is sent to signup and brought back afterwards (see [Deferred-login intent completion](#deferred-login-intent-completion) below). See [configuration and extension](./configuration-and-extension.md) for how access types are configured per course.

**Progress-aware CTA (already-registered learners).** For learners who are already enrolled, the detail page shows a progress-aware CTA regardless of access model: "Start course", "Continue", or "Review course", pointing at the appropriate position in the course. The acquisition copy (the heading and subtext that invite a visitor to join) is for visitors who aren't registered, so a registered learner never sees it.

**Visibility overrides the CTA.** A course marked "coming soon" replaces the acquisition CTA with an "I'm interested" express-interest control, and a "hidden" course's detail page is not reachable at all for a learner who isn't already registered — both are described in [Course Visibility](#course-visibility-coming-soon--hidden).

## Course Prices

A course can show a price. It can be a fixed amount, a range ("From …" in listings), a discounted amount with the original struck through, or "Price on request". Every visitor sees it on the course page. Visitors who have not registered also see it on catalogue and dashboard entries, with an optional tax note on the course page. When a discount's end date passes, the original amount shows again without anyone editing the course.

**FLS takes no payment.** A price changes nothing about the course's access model, its badge or its call to action. In practice a price goes on an application-gated course: the visitor sees the price and still clicks "Apply now". Payment, if there is any, happens outside FLS.

![Application-gated course page showing a discounted price](screenshots/learner_course_detail_price.png)

Prices are authored with the rest of the course metadata; see [content editing workflow](./content-editing-workflow.md). The default currency and the display locale are set in [configuration](./configuration-and-extension.md#settings-reference).

## Blog

A site can publish articles for anyone to read, logged in or not. The blog is an index of the site's published articles, newest first, laid out as a grid of equal-height cards, each linking to its own article page. It lives at `/articles/` by default; an installation can change the prefix with the `BLOG_URL_PREFIX` setting (see [configuration and extension](./configuration-and-extension.md#settings-reference)).

![](screenshots/learner_blog_index.png)

Each article page shows the title, any subtitle, and a byline with the author and the date. Either can be hidden on a single article, or for every article on the site. A hidden article returns "not found" and never appears on the index, in an article card, or in the sitemap; there is no staff preview of hidden articles.

An article can carry an image. It appears as a header image on the article page and as a thumbnail on the article's cards, on the index and wherever an author places one; an article without an image keeps a text-only card. How an author adds one is covered in [content editing workflow](./content-editing-workflow.md#content-types).

Authors can place article cards and course cards inside an article or any other authored content; see [content editing workflow](./content-editing-workflow.md#content-widgets).

There are no article tags, RSS feed or pagination, and FLS adds no link to the blog in the site navigation, so an installing project adds its own.

## Deferred-login Intent Completion

When an anonymous visitor clicks "Enrol for free", or "I'm interested" on a coming-soon course, they land on the signup page, or on the login page when the site is closed for signups. Every other login-required page sends them to login. The login and signup pages each carry a prominent button to switch to the other, and a failed login offers signup with the typed email already filled in. After authenticating, their intended action completes automatically:

- **"Enrol for free"** — after login or signup, the learner is enrolled and dropped straight into the course content with no additional click.
- **"I'm interested"** — after login or signup, the interest is recorded and the visitor returns to the course page.

This intent is preserved even through the new-user signup path that requires completing additional registration forms. For how the intended destination is preserved through signup, see [Authentication](./authentication.md).

## Discoverability

Because the catalogue and course detail pages are public, they are crawlable. Each page emits a per-page `<title>` and `<meta name="description">`. Course detail pages include `schema.org/Course` JSON-LD structured data (populated only from fields that exist in the model: title, description, difficulty, estimated duration, learning outcomes, whether the course is accessible for free, and the price as a schema.org offer where the course has one). The catalogue page includes `schema.org/ItemList` JSON-LD covering the visible courses and their detail URLs. Each article page likewise carries its own title, description and social-sharing preview; when the article has an image, a shared link shows it as a large preview, and otherwise the site's default image is used.

The installation serves a dynamic per-site `sitemap.xml` listing the catalogue and course detail pages, and a `robots.txt` that allows crawling of the public course paths and references the current site's sitemap. The sitemap follows the same visibility rules as the catalogue: hidden courses are excluded, while coming-soon courses (whose detail pages are publicly reachable) are included. The blog index and published articles are listed too, and `robots.txt` allows crawling of the blog. All URLs in structured data and the sitemap are absolute and tenant-correct. For details of per-tenant URL isolation, see [Multi-tenancy and isolation](./multi-tenancy-and-isolation.md).

## Error Pages

When a visitor hits a dead link, is refused access to a page, submits a form the site cannot verify, or trips a rate limit, FLS shows a branded error page in the site's own theme rather than a generic, unstyled framework page. Each one returns its real HTTP status code, is excluded from search indexing, and offers at least one route back into the app — the dashboard or the course catalogue — so a visitor is never left at a dead end. The pages carry no support contact and no reference code.

![Branded 404 page with the site header and dashboard and catalogue actions](screenshots/learner_error_page_404.png)

**Limitation: full-page loads only.** Outside the course player, a background request that fails leaves the page looking unchanged rather than showing one of these pages. Inside the course player, a failed background request forces a full reload onto the real error page.

## Self-Registration

When a learner enrols in a free course from its detail page, they are registered and their progress record is created in a single step — no administrator action is needed for a free course.

Access is enforced server-side: a learner cannot self-register for an application-gated course by guessing a URL. Attempting to do so routes them into the application flow instead. Administrator and cohort enrolment deliberately bypass this gate and work for any course regardless of access type.

A learner whom staff have deactivated in an organisation cannot undo that by self-registering for a course through it. They are refused with a message saying their access through that organisation is paused and to contact the organisation to restore it. Only staff can reactivate a learner. An active learner whose registration for a course was deactivated gets that registration back by self-registering again.

Content within a course is also gated consistently: a learner who is not entitled to a course's content is redirected to the course detail page rather than reaching item content directly.

This same chokepoint also enforces course visibility, for every access type: a learner cannot self-register for, apply to, or open the content of a "coming soon" or "hidden" course by guessing a URL. See [Course Visibility](#course-visibility-coming-soon--hidden).

## Applying to a Course

Courses configured as application-gated present an "Apply now" CTA on the course detail page; the course content is locked until the learner is enrolled.

![Application-gated course detail page with "Apply now"](screenshots/learner_course_detail_gated.png)

For a gated course with no application form, selecting "Apply now" leads to a confirmation page ("Apply to \<course\>?"); confirming creates the application and shows a status page confirming it has been received and is waiting for review.

![Apply confirmation page](screenshots/learner_apply_confirm.png)

![The "Check your email" status page of a submitted application whose address is not yet verified, with the claim link notice and its Send again and Change actions](screenshots/learner_application_status.png)

Applying is idempotent: a learner who already has a current application for a course (not submitted, waiting for review or approved) is taken directly to its status page rather than creating a duplicate.

When the course names an application form, "Apply now" opens the first page of that form directly, with no confirmation page, and walks the applicant through it page by page. The last page leads to the check-your-answers page. Short text, long text, number, date, time, email, URL, phone, multiple-choice, checkbox, dropdown and file-upload questions are all supported; a phone question offers a country picker, preselected from the browser's language when it names a country, and refuses a number that is not valid for the chosen country, with the reason shown on the question. An answer that does not match its question's type — an invalid date, a malformed email address — is refused at submission: the applicant sees the reason on that question, and nothing is stored for it until it is corrected. The applicant can leave partway through and come back later with their answers preserved, then reaches a **check-your-answers page** listing every page's answers with an Edit link back to each one. The check-your-answers page lists only the pages and questions that applicant was asked; if editing an answer makes a required question apply, the applicant is taken through it before returning to review. Submitting from that page is one-way: the application is read-only afterwards, and the applicant lands back on the dashboard with a confirmation toast, where the application is listed as "Waiting for review" (an applicant without an account lands on the status page instead). A file-upload question accepts one JPEG, PNG or PDF up to 6 MB, and the applicant can download, replace or remove it at any point before submitting. The handling of uploaded files is described in [security and data handling](./security-and-data-handling.md#applicant-uploads-built).

![Application form page with a rejected date answer: an "Invalid answers" callout naming the question, and the reason shown under the date input](screenshots/learner_application_form_invalid_answer.png)

![Application form page with an attached file, showing Download, Replace and Remove](screenshots/learner_application_form_file_question.png)

![Check-your-answers page with one card per form page and an Edit link on each](screenshots/learner_application_check_answers.png)

**Applying without an account.** An anonymous visitor who clicks "Apply now" first reaches an applicant details step asking for their email and name, and for acceptance of the terms of service and privacy policy where the site's signup policy requires it. They then apply exactly as a signed-in learner would, with no password and no account yet. The claim email is sent as soon as they finish that step, not when they submit. Until they claim, every form page and the check-your-answers page carry a notice naming the address the link went to, with **Send again** and **Change** actions (Send again says in place that a new link has gone, or that it could not be sent, without leaving the page), and after submitting the status page offers the same two. If the email could not be sent, because the address has had several in the last hour or the mail server refused it, the notice says so and offers the same actions. A course with no application form sends the email when the applicant confirms.

![Applicant details step asking for email, name and consent before the application form](screenshots/learner_applicant_details_step.png)

![First form page of an anonymous draft with the claim link notice naming the emailed address, "Send again" and "Change"](screenshots/learner_application_claim_link_notice.png)

- **Following the emailed link** and confirming creates their account, or attaches the application to their existing account on the site, and signs them in; see [authentication](./authentication.md#accounts-created-by-claiming-an-application). An account holds one current application per course: if it already has one for that course, a submitted application is kept over a draft, and between two drafts the one just claimed replaces the one on the account. Rejected and withdrawn applications are kept as history and never get in the way of a claim. Either way the applicant is told which application was kept and which was discarded. The link can be used once and expires, and an expired link offers to send a new one to the same address.
- **Until the link is followed**, staff can see the application, marked unverified (see [admin interface](./admin-interface.md)). The applicant can correct a mistyped address, on a draft from the notice's **Change** action, which opens a one-field form in place and updates the notice to name the new address once the link has gone there, and on a submitted application from its status page. Links sent to the old address then stop working.
- **The emailed link also claims an unfinished draft.** An applicant who has not submitted can open the link on another device, claim the draft and carry on there. In the original browser the application is also reachable from the dashboard's **Your applications** panel and, on the course page, through "View my application" in place of "Apply now".

A gated course that names no form behaves as before: confirming "Apply now" leads straight to the status page.

**Application states.** The status page tells the applicant, in plain words, where the application stands: **Not submitted**, **Waiting for review**, **Approved**, **Declined** or **Withdrawn**. A details table lists the course, the status, when the application was started, submitted and decided, how many questions a draft has answered, and the next step. A signed-in applicant can **Withdraw** a draft or a submitted application after confirming; nobody reviews it afterwards. When an application is declined, the table shows the reviewer's reason. From a declined or withdrawn application the applicant can choose **Apply again** on the status page or on the course page. It starts a fresh application; no answers are copied from the earlier one. An applicant who has not yet followed the emailed link sees the state but must claim the application before withdrawing or applying again.

There is no reviewer screen yet, so nothing in the product approves or rejects an application today; see [roadmap](./roadmap.md). Approval does not yet enrol the applicant in the course.

Access type is configured per course through the content-loading pipeline; see [content editing workflow](./content-editing-workflow.md) for authoring details and [configuration and extension](./configuration-and-extension.md) for the backend settings.

## Course Player

![Course player](screenshots/learner_course_player.png)

The course player displays one content item at a time. The breadcrumb trail starts with the course title; clicking it takes the learner to the course's [detail page](#course-detail-page) rather than back to the first lesson, giving a one-click route out of the player to the overview at any point. Because that detail page's URL is itself the shareable link, this is also how a learner shares the course — FLS ships no separate share control.

### Reference Material

The course player gives a learner a route to the course's reference material from every page, with a page listing all of it. A reference topic is always open: it is not part of the sequential unlock, it does not count toward completion, and reading it starts nothing and records no progress. Courses mark reference material in their content; see [content editing workflow](./content-editing-workflow.md).

### Revision

A registered learner can revise a course's questions from the course player. A question joins their revision bank once they have finished the section it tests and, for a quiz question, completed that quiz. The bank holds scored choice questions only, from the course's quizzes and from bank forms (question-only forms that belong to no course). A spaced-repetition scheduler picks which questions come back and when. After each answer the learner sees whether it was right, the author's explanation where there is one, and a link to the section to revisit; a session ends with a "Revision done" summary. When nothing is due, a learner can still practise their weakest questions. A question whose content was [retired](./content-editing-workflow.md#retiring-removed-content) leaves the bank, and returns with the learner's schedule if the content comes back. The course player's outline shows a **Revision** entry with the number of questions due.

Revision answers are kept apart from quiz attempts: they never change a quiz score, a learner's progress or a report. The session length and how soon questions return are settings ([configuration and extension](./configuration-and-extension.md)); writing explanations and bank forms is covered in [content editing workflow](./content-editing-workflow.md). Revision has no educator analytics, no view of weak sections, and no streaks or flashcards yet, and nothing about it appears on the course detail page or the dashboard.

### Sequential Item Unlock

Items unlock in order: a learner can start an item once the previous one is complete, cannot skip ahead, and a form or quiz that does not reach its pass threshold is marked failed. The first item is always available.

The ordering is enforced on the server, not only in how the outline is drawn: an item shown as locked cannot be reached by opening its URL directly, and visiting one never counts as starting it. A learner who opens a locked item lands on the item they should be working on, with a notice: "{item} is locked. Finish the items before it first. You're on {item}." If no item is open to them yet, they land on the course page instead.

### Course Parts (Chapters)

Courses can be divided into parts (chapters). In the player's outline each part's folder icon is coloured by its status (completed, open, needs retry, closed or paused, locked) for orientation; the only progress figure is the course-wide percentage. Where the only thing standing between a learner and a part is a quiz inside it they have not passed, the part reads as needing a retry rather than locked, and the quiz row inside it links to the re-sit.

### Resume

Returning to a course sends the learner straight back to the item they last viewed, so they never have to find their place.

### Organisation Co-Branding

![Course player with an organisation logo and name](screenshots/learner_player_organisation_logo.png)

If a learner is studying a course through an organisation — reached either through their cohort or through their own registration — that organisation's logo and name appear in the course player as a clearly secondary mark. If the organisation has no logo, an initials monogram derived from its name is shown instead; if its name has no usable letters, a generic icon.

A learner who self-registers for an organisation's course is registered through their own organisation. For any other course, a self-registered learner is registered through the site's own default organisation, so no mark appears unless an administrator has given that organisation a logo.

This is co-branding, not rebranding: the rest of the learner-facing chrome — theme, colours, domain — remains the site's own regardless of organisation. There is no per-organisation theme, domain, or email and certificate branding.

See [multi-tenancy and isolation](./multi-tenancy-and-isolation.md#organisations) for what an organisation is, and [educator interface](./educator-interface.md#organisation-settings) for how its logo is uploaded.

## Multi-Page Forms

Form items can span multiple pages. A learner can leave a form part-way through and resume later with their answers preserved; until they finish it, the course player's outline marks the form **In progress**. Leaving is only guarded by a confirmation prompt when there are unsaved changes to lose. A question marked required must be answered before the learner can move on. Resuming lands the learner on the furthest page they have reached, so a skipped optional question on an earlier page never sends a returning learner backwards. A course form offers the same question types as an [application form](#applying-to-a-course), and refuses an answer that does not fit its type the same way.

An author can make a page, a question or a block of text conditional on an earlier multiple-choice, dropdown or checkbox answer; see [content editing workflow](./content-editing-workflow.md). The learner sees only what applies to their answers. Page counts, page links, question numbers and the answered tally follow their own route through the form, and a page they were not asked cannot be opened by typing its address. Changing an earlier answer can open or close later pages, and the answers already given on a page that closes are kept in case they change back. A required question the learner was not asked never blocks them. A learner who reopens a page that now needs an answer is sent back to it with a message and cannot submit until it is answered. Only the start screen of a course form is not route-aware: its question and page counts describe the whole form.

## Quiz Declaration

An author can make a quiz require a signed declaration; see [content editing workflow](./content-editing-workflow.md#course-frontmatter-options). Before each attempt, including every re-sit, the learner reads the declaration, ticks a box and types their full name, and only then reaches the first page. The typed name is not compared with the name on their account: the signature is attestation evidence, not identity verification. It is kept as a record of the text shown, the name typed, the time and the learner's IP address. Staff can see it in the Django admin on the attempt's record; the educator interface does not show it yet. A quiz that does not require a declaration behaves as before.

## Quiz Time Limit

![Quiz countdown and five-minute warning](screenshots/learner_quiz_time_limit_warning.png)

An author can give a quiz a time limit; see [content editing workflow](./content-editing-workflow.md#course-frontmatter-options). The learner is told the limit on the quiz's start page before they begin, and sees a countdown while they sit. On a quiz longer than five minutes they are warned when 5 minutes and when 1 minute remain. When time runs out the quiz is submitted with the answers the learner had saved, even if a required question is unanswered, and their results say that time ran out. The clock keeps running if the learner leaves, closes the tab or logs out: a quiz whose time has run out is submitted, not resumed. Nobody can pause or extend a quiz's time limit. A quiz with no time limit behaves as before.

Staff see whether an attempt was submitted by the learner or ran out of time on the attempt review, along with the limit that applied, and in the [cohort report](./reports.md).

## Presence Rule

An author can require a learner to keep interacting with a topic, a quiz or a whole course part; see [content editing workflow](./content-editing-workflow.md#course-frontmatter-options). The page tells the learner how often it needs activity. When they have not clicked, typed, scrolled or touched the page for a while, an "Are you still there?" dialog counts down to the exit, and any interaction closes it and restarts the clock. When the countdown ends the learner is taken to their dashboard or signed out, as the rule says, and a message there tells them why. Unsaved answers on a quiz page are lost. Unless the quiz has a disturbance rule (below), the attempt itself stays open, as it does when a learner leaves any other way. The server enforces the rule too, so closing the tab or turning off JavaScript does not get round it: a learner who comes back after the timeout is exited then. Moving on to a page without a rule stops the clock. Each automatic exit is recorded, and staff can see the records on the learner's page for the course in the [educator interface](./educator-interface.md#the-learner-page).

An author can make a quiz under a presence rule end the attempt when the learner is disturbed; see [content editing workflow](./content-editing-workflow.md#course-frontmatter-options). Signing out, being exited for inactivity, or staying away past the timeout then ends the attempt: it is either failed with a score of 0, or marked with the answers the learner had saved. The learner is told the rule on the quiz's start page and in the exit dialog. A learner who comes back to the quiz is taken to its results page, which says how and when the attempt ended; an auto-failed result does not list the incorrect answers. The attempt ends even if the learner never returns.

## Minimum Learning Time

An author can require a minimum learning time on a topic, on a course part or on a quiz; see [content editing workflow](./content-editing-workflow.md#course-frontmatter-options). Until enough time is recorded, the learner cannot use Next, or Finish Course on the last item, on that topic, or on the last item of that part. A quiz with a minimum cannot be started or retried until it is met. A quiz that is the last item of a course part cannot be started or retried until the part's minimum is met either, on top of any minimum on the quiz itself. A learner who already has a quiz attempt open can still resume it.

![A topic with a minimum learning time: Next is unavailable and the page says how much more learning time it needs](screenshots/learner_minimum_learning_time_topic.png)

While a minimum is unmet the page says why: how much more learning time is needed and how much the learner has spent. On a topic the figure counts down while the learner is active and pauses while they are not, and the button becomes available as soon as the time is met. The quiz start page shows the same reason without a countdown. Learning time counts only active time on topics. Idle time, paused time and time on quizzes do not count, and a quiz's minimum is met by time on the course's topics. The learner does not need a [presence rule](#presence-rule) for this. The server enforces the minimum whatever the page shows, so submitting the form by hand does not get round it.

Staff see the recorded time on the learner's course; see [educator interface](./educator-interface.md#the-learner-page). A course that sets no minimum records and shows nothing.

## Quiz Attempt Limits

![Quiz start page during a wait after a failed attempt](screenshots/learner_quiz_attempt_limits.png)

An author can cap how many attempts a learner gets at a quiz, and can make a learner wait after a failed attempt before the next one; either can be used alone. See [content editing workflow](./content-editing-workflow.md#course-frontmatter-options). Attempts are counted for each place the quiz appears in a course, so the same quiz in another course counts from zero.

The learner is told how many attempts they have used and have left on the quiz's start page and on their results page. A learner who has used them all sees "No attempts left" and cannot retry. While a wait runs they are told when they can try again and see a countdown, and the retry becomes available when it ends, without reloading the page. On a quiz with a cap or a wait, a learner who passes cannot retake it. The server refuses an attempt that breaks the limit, so typing the quiz's address does not get around it. A quiz with neither behaves as before.

Educators can see a learner's attempts used and left, and when their next attempt opens, in the [educator interface](./educator-interface.md#the-learner-page), and a learner with none left is flagged as at risk. Staff can give a learner extra attempts at a quiz that caps attempts, and can end the wait before their next attempt; see [educator interface](./educator-interface.md#the-learner-page). The learner's pages then show the raised count, and the learner is not notified. Extra attempts belong to one run of the course: a course restart starts the learner with none. A count cannot be reset, and the cap the author set does not change.

## Quiz Feedback

![Quiz feedback](screenshots/learner_quiz_feedback.png)

After submitting a quiz, the learner sees:

- **Score percentage.**
- **Pass or fail — or no verdict at all**, where the quiz has no pass mark set. In that case the learner is given their score and nothing is claimed about passing. The same three-way treatment applies everywhere a quiz outcome is shown: the results page, the course player's unlock decisions, and the dashboard.
- **Incorrect answers** — if the quiz is authored to reveal incorrect answers (`quiz_show_incorrect`), each wrong question shows the learner's answer and the correct one, under **Correct answer**, with no separate setting; otherwise only the score, and the verdict where there is one, is shown. The review reflects what was actually marked wrong: a free-text question is never listed, having no right-or-wrong options to show; a question left unanswered is listed like any other wrong answer rather than dropped, so a learner who failed is never shown an empty review; and an option the learner ticked correctly is never flagged as an error beside a correct-answer list that says otherwise.

A checkbox question is marked correct only when every correct option is selected and no incorrect one is — ticking everything no longer guarantees full marks. Single-answer multiple-choice questions are unaffected, since only one option can ever be selected.

Scores are frozen when an attempt is submitted and are never recalculated, so a learner keeps the score they were shown even if the quiz's marking changes afterwards. Where an attempt's stored score no longer matches what the same answers would score today — a checkbox attempt sat before the rule above, for instance — the results page says so, rather than leaving the mismatch looking like an error.

A [mark moderator](./educator-interface.md) can change the mark on a question in a completed attempt. The learner's results page and previous-attempts list then show the moderated score and verdict, and say the result was moderated, without naming the moderator or giving the reason. Where incorrect answers are shown, a question whose mark was changed says so. Because the verdict follows the moderated result, a moderated pass unlocks the content gated behind the quiz and a moderated fail locks it again. The learner is [notified](./notifications.md) when the change flips the verdict.

A survey or other unscored form confirms that answers were recorded, and does not promise marking that is not coming.

Learners can attempt a quiz more than once, unless the author has [limited attempts](#quiz-attempt-limits). On a quiz the author has set to shuffle, each learner gets their own order of pages, questions and answer options, and every re-sit gets a new one, so learners cannot compare answers by position. The order is fixed once the sitting starts: it stays the same through reloads, going back and forth, and resuming later. Questions are numbered in the order that learner sees them, and the review of incorrect answers uses those same numbers. On a page that draws from a pool, each sitting gets its own draw, fixed in the same way. The draw favours the questions the learner has been served least in their earlier sittings, at random among equals, so a learner works through the whole pool before any question comes round again. The learner sees only the drawn questions, the question count they are shown is what one sitting serves, and results and marking cover only those questions. The learner is not told a quiz is shuffled or drawn from a larger pool, and a quiz that does neither is unchanged. See [content editing workflow](./content-editing-workflow.md#course-frontmatter-options) for how an author turns shuffling or a draw on.

## Course Finish Page

![Course finish page](screenshots/learner_course_finish.png)

When every item in a course is complete, the learner reaches a finish page and the course moves to the completed section of their dashboard. A quiz the learner has not passed does not count toward that completion — the finish page names what is outstanding and links to the retry. See [learner tracking](./learner-tracking.md#progress-percentage) for how completion is calculated. There is no certificate or downloadable completion evidence.

## Deadlines

A course author can give a topic or form a due date, and a course a time limit. Staff can change either for a cohort or a single learner in the [educator interface](./educator-interface.md#deadlines-and-pauses). A registered learner sees their deadlines in the course player, against each incomplete item and as the course's next or earliest missed deadline, and on the course's dashboard card, which also covers the time limit. A deadline reads as upcoming, due today, missed (**Missed deadline**) or closed (**Closed**). A completed item shows none.

The **course detail page** shows no deadline dates. Where the course has a time limit, the page shows its length, such as "90 days", the same for everyone. Its course outline shows no deadline information.

![Course player showing deadlines](screenshots/learner_course_detail_due_dates.png)

![Dashboard course card with a missed deadline](screenshots/learner_dashboard_card_overdue.png)

Dates and times show in the learner's own time zone, taken from their browser; a site can choose to show the zone name as well, off by default. A deadline set as a date alone shows as that date, with no time, in every zone: a deadline due 18 Dec reads 18 Dec for every learner. It falls due at the end of that day in the site's time zone, and whether it is due today follows the site's time zone too. Where a learner is registered for the same course through more than one [organisation](./multi-tenancy-and-isolation.md#organisations), each registration's own deadlines apply.

**Consequences are a policy staff set, and all are off by default except the Missed deadline mark.** Staff choose them for a whole site, an organisation, a course, a cohort or a single registration; see [admin interface](./admin-interface.md#deadline-policy). Until staff turn something on, a due date or time limit that has passed locks nothing and blocks nothing.

- **Missed deadline mark.** It can be switched off. The deadline's date still shows, without the mark.
- **Closing items.** An incomplete topic or form can close a set time after its deadline, the grace window. Until then the learner is told when it closes; afterwards it is marked **Closed**, and opening it says it has closed and to ask their educator for more time. A completed item never closes, and a closed item does not unlock the items after it. A closed form with an attempt in progress offers **Submit your answers**, which submits what was already saved. A closed form with a submitted attempt offers **See your results**. Those results offer no retry, and a failed result says the quiz has closed.
- **Ending course access.** Access to a course can end a grace window after its time limit. The dashboard card shows when access ends and then that it has ended, and the learner can no longer continue the course from the card or its detail page. Depending on the policy, the learner can then still open the outline, their completed items and their results, or nothing. A completed course never ends.

![A closed topic in the course player](screenshots/learner_closed_item_notice.png)

![Course detail page after the learner's access has ended](screenshots/learner_course_access_ended.png)

**Pausing and extensions.** A registered learner can pause their own course from the course player, giving a reason and, if they like, a date to resume, and can resume it themselves with one click. This is off by default; the [deadline policy](./admin-interface.md#deadline-policy) turns it on and sets how many times a learner may pause and how long a pause may last. A pause that staff or the system started can be ended only by staff or by its planned resume date. Staff pause a learner's course, extend deadlines and revoke extensions in the [educator interface](./educator-interface.md#deadlines-and-pauses), and the learner is told each time.

A paused learner sees the course as paused, until the resume date when there is one, on the dashboard, the all-courses list and the course detail page; the course detail page still offers its usual way into the course. When the resume date passes, the course resumes on its own and the learner is told. In the player, lessons are closed: the learner sees a paused panel in place of every item, naming the resume date and whether their educator paused the course, and the outline opens nothing. The panel lists the forms the learner has completed with their latest result, each opening a read-only results page. Their progress and any attempt in progress are kept, and no deadline passes, closes or ends while the course is paused. When the pause ends, the course time limit and every deadline not yet met move later by the whole days paused. An extension adds days to one item's deadline, to the time limit, or to every unmet deadline, and extensions stack. A learner cannot request an extension.

![The course player while a course is paused](screenshots/learner_course_paused.png)

Closing and ending never remove progress or the registration, and an educator can reopen a closed item or ended access by [extending its deadline](./educator-interface.md#deadlines-and-pauses) past today. A learner is notified in-app as each deadline approaches, on the day it is due, and when it is missed, once each per deadline; see [notifications](./notifications.md). There are no email or repeat reminders. Educators see which deadlines are overdue on a learner's pages, but not that an item has closed or access has ended, and Needs attention and reports count none of them. See [roadmap](./roadmap.md#deadlines).

Authors set due dates and time limits as described in [content editing workflow](./content-editing-workflow.md#course-frontmatter-options); administrators set the site time zone as described in [admin interface](./admin-interface.md#site-time-zone).
