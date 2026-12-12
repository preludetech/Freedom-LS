# Research: reference implementations of a show/hide password toggle

Scope: how other systems solve the show/hide password toggle. Each entry gives markup shape, button placement, accessibility attributes and drawbacks. The target stack is Django, django-allauth, Alpine.js and Tailwind.

Evidence levels: GOV.UK and Shoelace were fetched and read this session. The allauth and django-password-eye notes come from search-result summaries only. The Tailwind UI, Flowbite and Bootstrap entries are from general knowledge of those patterns and were not re-fetched. Treat those as less certain.

## 1. GOV.UK Design System, password input (fetched)

Source: https://design-system.service.gov.uk/components/password-input/

Markup:

```html
<div class="govuk-form-group govuk-password-input" data-module="govuk-password-input">
  <label class="govuk-label" for="password-input">Password</label>
  <div class="govuk-input__wrapper govuk-password-input__wrapper">
    <input class="govuk-input govuk-password-input__input" id="password-input" name="password"
           type="password" spellcheck="false" autocomplete="current-password" autocapitalize="none">
    <button type="button" class="govuk-button govuk-button--secondary govuk-password-input__toggle"
            data-module="govuk-button" aria-controls="password-input" aria-label="Show password" hidden>
      Show
    </button>
  </div>
</div>
```

- **Placement:** a flex wrapper holds the input and a separate secondary button beside it. The button is not inside the input. There is no eye icon, only a text button.
- **Label text:** the visible text is "Show" and the `aria-label` is "Show password". The JS swaps these to "Hide" and "Hide password". The page does not spell out the Hide strings.
- **Accessibility:** `aria-controls` points at the input id. The button is `type="button"`. The input has `spellcheck="false"`, `autocapitalize="none"` and the correct `autocomplete` (`new-password` when creating a password, `current-password` otherwise).
- **No JS:** the button carries `hidden` in the markup, and JS reveals it. Without JS the user gets a plain password field with no toggle (progressive enhancement). This is inferred from the markup.
- **State announcement:** the page does not describe a live-region announcement. The label swap carries the state. The page notes that screen readers may add their own show/hide.
- **Submit handling:** on form submit the input is switched back to `type=password`, so browsers do not store the value as plain text.
- **Label drift:** browser or tool shortcuts can show the password without the button. The label can then be wrong.
- **Multiple fields:** when a page has several password fields, each toggle needs a distinct label, for example "Show re-entered password".
- **Guidance:** hide by default. Always allow paste. Do not use maxlength. Do not add a confirm-password field, because the toggle covers it. Do not use the component for MFA codes or security answers.
- **Drawbacks:** the button is large and visually heavy. It is not an icon. It needs JS from the GOV.UK Frontend library.

## 2. Shoelace `password-toggle` (fetched)

Source: https://shoelace.style/components/input

- **Markup:** `<sl-input type="password" password-toggle></sl-input>`. `password-visible` sets the shown state.
- **Placement:** the toggle button is rendered inside the component's shadow DOM, at the end of the input, as an icon button. It is exposed as the CSS part `password-toggle-button`.
- **Icons:** the slots `show-password-icon` and `hide-password-icon` replace the default icons.
- **Accessibility:** the page documents no ARIA behaviour for the toggle.
- **Drawbacks:** it needs web components and a shadow DOM, so it does not fit Django-rendered inputs. It is useful as a model for the icon-inside-input shape and the two-icon slot design. Web Awesome is the successor and its `wa-input` uses the same `password-toggle` attribute. I did not fetch that page.

## 3. django-allauth (search summaries only)

Sources:
- https://docs.allauth.org/en/latest/common/templates.html
- https://docs.allauth.org/en/dev/common/templates.html

- Allauth has no built-in show/hide toggle. No official recipe turned up.
- Allauth's "elements" system lets a project override small templates by path, for example `allauth/elements/h1.html`. The override applies across all pages.
- `allauth/elements/field.html` renders one field. `allauth/elements/fields.html` defaults to `{{ form.as_p }}`, which does not go through `field.html`. Overriding `field.html` alone may therefore not cover every allauth form. Check how the FLS theme renders fields, since a custom theme probably overrides `fields.html` too.
- The default `field.html` has changed between allauth releases. Verify against the installed version.
- **Drawback:** an element override reaches only allauth pages. Forms outside allauth, such as FLS's own password forms, need a separate route. A widget-level fix would cover both.

## 4. Django packages (search summaries only)

Sources:
- https://pypi.org/project/django-password-eye
- https://dev.to/httperror500/django-toggle-password-visibility-with-a-button-using-crispy-forms-25aj

- **django-password-eye:** it provides a `PasswordEye` field or widget that renders an eye icon inside the input. It ships its own static JS and CSS, and the icons are typically Font Awesome or Bootstrap based. I did not verify its accessibility attributes or maintenance status. The likely drawbacks are the extra dependency, Font Awesome coupling, no Tailwind or Alpine integration, and no control over labels.
- **Crispy-forms tutorial (DEV):** a plain-JS button in a custom crispy layout. It is a typical hand-rolled pattern, and most such examples omit `aria-label` and `aria-pressed`.
- **Custom `PasswordInput` widget with `template_name`:** this is the native Django approach, and I am inferring it from Django's widget API rather than from a source read here. A subclass sets `template_name = "widgets/password_toggle.html"`, and the template renders the input plus the button. Django's form renderer must be able to find the template, which means the project's `FORM_RENDERER` or `TemplateSetting` and the template dirs. The widget works for every form that uses it, with allauth or without. The catch is that allauth declares its own `PasswordField` and widgets, so a swap must be done through the form class or a monkeypatch. Verify this against the installed allauth.
- **django-widget-tweaks:** it adds attributes to a rendered widget. It cannot add a sibling button, so it only helps with the input's own attributes.

## 5. Tailwind UI, Flowbite, Headless-style Alpine patterns (not re-fetched)

These are general patterns, not read this session.

Typical Alpine markup:

```html
<div x-data="{ show: false }" class="relative">
  <input :type="show ? 'text' : 'password'" class="block w-full pr-10 ..." name="password">
  <button type="button" @click="show = !show"
          class="absolute inset-y-0 right-0 flex items-center pr-3"
          :aria-label="show ? 'Hide password' : 'Show password'"
          :aria-pressed="show">
    <svg x-show="!show">...eye...</svg>
    <svg x-show="show" x-cloak>...eye-off...</svg>
  </button>
</div>
```

- **Placement:** the wrapper is `relative`. The button is `absolute inset-y-0 right-0`. The input gets `pr-10` or similar so text does not run under the icon.
- **Accessibility:** many published examples omit them. The sound version has `type="button"`, a dynamic `aria-label`, `aria-pressed` or an equivalent, and `aria-hidden="true"` on the SVGs. A `sr-only` span is an alternative to `aria-label`.
- **Drawbacks:**
  - The wrapper needs `x-data` on every field.
  - The icons flash without `x-cloak`.
  - The `:type` binding is replaced by the server value if Alpine fails. The input then stays a password field, which is a safe fallback, but the button still shows, so it should be hidden until Alpine has loaded.
  - Browser-native reveal icons (Edge, some Safari builds) can show a second eye. Hide them with `::-ms-reveal { display: none }`.
  - Password managers may overlay their own icon on the right edge, so the position can clash.

## 6. Bootstrap examples (not re-fetched)

- **Input group:** an `.input-group` holds the input and a `.btn.btn-outline-secondary` with an icon, placed beside the input. It uses the framework's native grouping rather than absolute positioning.
- **Accessibility:** it has the same gaps as Section 5 unless the author adds the labels.
- **Drawback:** the button sits outside the field border, which looks less polished than an icon inside the input.

## Cross-cutting comparison

| Source | Button location | Icon or text | JS | Notes |
|---|---|---|---|---|
| GOV.UK | beside the input, flex | text "Show" or "Hide" | vanilla, button `hidden` by default | strongest on accessibility and on submit reset |
| Shoelace | inside the input, shadow DOM | icon, slots | web component | accessibility not documented |
| Alpine and Tailwind | absolute inside a relative wrapper | icon | Alpine `x-data` | the accessibility attributes are yours to add |
| django-password-eye | inside the input | icon | bundled | dependency and Font Awesome coupling |
| Bootstrap | beside the input, input-group | icon | vanilla | not inside the field |

## Takeaways for the spec

1. Use the Alpine absolute-in-relative shape, plus the GOV.UK accessibility practice:
   - `type="button"`
   - `aria-controls` set to the input id
   - a dynamic `aria-label` ("Show password" or "Hide password")
   - hidden SVGs
   - the button hidden until JS runs, either `hidden` removed by Alpine or `x-cloak`
2. Reset the input to `type=password` on form submit and on `pageshow` (back-forward cache). GOV.UK does the submit reset, and the `pageshow` reset is my addition.
3. Give each toggle a distinct label when a form has several password fields, for example "Show new password" or "Show confirm password". Use the field label in the `aria-label`.
4. Put the shared markup in one reusable piece, because the idea covers every form where the user types their own password. The two candidates are a Django widget `template_name`, which reaches non-allauth forms, and the allauth `field.html` element override, which reaches only allauth pages. A widget-level fix is the more likely single point. Check whether FLS's allauth theme already routes fields through `fields.html` or `field.html`.
5. Set `autocomplete`, `spellcheck="false"` and `autocapitalize="none"` per GOV.UK, and do not add a confirm-password field. The last item is a policy choice, not a requirement.
6. Add `pr-10` to the input, and consider `::-ms-reveal` and password-manager overlay clashes.

## Open questions to verify

- Which allauth version is installed, and what its `field.html` and `fields.html` look like.
- Whether allauth's password widgets can be replaced through form class settings or a monkeypatch.
- The exact accessibility markup that django-password-eye, Flowbite and Tailwind UI ship. These were not verified.

## References

- https://design-system.service.gov.uk/components/password-input/
- https://shoelace.style/components/input
- https://docs.allauth.org/en/latest/common/templates.html
- https://docs.allauth.org/en/dev/common/templates.html
- https://pypi.org/project/django-password-eye
- https://dev.to/httperror500/django-toggle-password-visibility-with-a-button-using-crispy-forms-25aj

status: ok
