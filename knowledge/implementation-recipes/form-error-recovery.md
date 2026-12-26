---
title: "Form errors that keep input and lead to the fix"
kind: recipe
summary: "Original HTML and JavaScript recipe for accessible form validation: validate on blur and submit, keep what was typed, move focus to the first field in error, say what went wrong and what to do, and ignore repeat submits only while pending."
source_ids: [web-interface-guidelines, open-design]
pattern_ids: [form-error-recovery]
updated: "2026-12-25"
---

# Form error recovery

## Goal

A failed submit should cost the user nothing but the correction. Rules come from `web-interface-guidelines:command.md`
(forms) and `open-design:craft/state-coverage.md`; the code is original.

## When to use, when not to

Use it for any form that submits data. For search boxes and instant filters, show results instead of validation errors.

## Prerequisites

HTML, the Constraint Validation API and the DOM. No packages.

## Steps

### 1. Markup with real labels and types

```html
<form id="signup" method="post" action="/api/signup">
  <label for="email">Work email</label>
  <input id="email" name="email" type="email" autocomplete="email" required aria-describedby="email-error"
    data-name="work email" />
  <p id="email-error" class="error"></p>
  <button type="submit">Create account</button>
  <p id="status" role="status"></p>
</form>
```

Never block paste, and do not disable the submit button just because fields are empty. `method` and `action` keep the
address out of the URL if the script has not run. Give every visible field an `<id>-error` paragraph and, where a
sentence should name it, a `data-name` as it reads mid-sentence (lowercasing the label would turn "VAT ID" into
"vat id"). A field without one gets the browser's own message.

### 2. Validate, explain, focus

```js
const form = document.getElementById("signup");
const status = document.getElementById("status");
const button = form.querySelector("button[type=submit]");
form.noValidate = true; // our messages replace the browser's; without this script, native validation still works

// Hidden, disabled and read-only controls are not validated.
const isField = (el) => el.matches("input, select, textarea") && el.willValidate;

function message(field) {
  const { validity } = field;
  if (validity.valid) return "";
  const name = field.dataset.name; // checkboxes, selects and radios usually have none
  if (validity.valueMissing && name) return `Enter your ${name}.`;
  if (validity.typeMismatch && field.type === "email") return "Enter an address like name@example.com.";
  if (validity.tooShort && name) return `Use at least ${field.minLength} characters for your ${name}.`;
  return field.validationMessage; // the browser's text for every other rule
}

function check(field) {
  const text = message(field);
  const error = document.getElementById(`${field.id}-error`);
  if (error) error.textContent = text;
  if (text) field.setAttribute("aria-invalid", "true");
  else field.removeAttribute("aria-invalid");
  return !text;
}

form.addEventListener("focusout", (e) => isField(e.target) && e.target.value && check(e.target));
form.addEventListener("input", (e) => e.target.getAttribute("aria-invalid") && check(e.target));

let pending = false;
form.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (pending) return;
  const invalid = [...form.elements].filter((f) => isField(f) && !check(f));
  if (invalid.length) {
    // Also said in the status region: focus() announces nothing if the field already has focus.
    status.textContent = invalid.length === 1 ? "1 field needs attention." : `${invalid.length} fields need attention.`;
    return invalid[0].focus();
  }

  pending = true;
  button.setAttribute("aria-disabled", "true"); // not `disabled`, which drops keyboard focus
  status.textContent = "Creating your account";
  try {
    // not form.action: a field named "action" would hide the attribute
    const res = await fetch(form.getAttribute("action") || location.href, { method: "POST", body: new FormData(form), signal: AbortSignal.timeout(15000) });
    status.textContent = res.ok
      ? "Check your email to confirm the account."
      : `The server did not accept the request (error ${res.status}). Your details are still here.`;
  } catch {
    status.textContent = "We got no answer from the server. Your details are still here; try again.";
  } finally {
    pending = false;
    button.removeAttribute("aria-disabled");
  }
});
```

Validate on the server too and map its errors to the same fields. Report success only after the server confirms it.

### 3. Style the states

```css
[aria-invalid="true"] { border-color: var(--danger, #b3261e); }
.error { color: var(--danger, #b3261e); min-height: 1.4em; }  /* reserve one line so layout does not jump */
input:focus-visible { outline: 2px solid var(--accent, #3b5bdb); outline-offset: 2px; }
button[aria-disabled="true"] { opacity: 0.6; cursor: progress; }
```

Show the error with text and an icon or border, not colour alone.

### 4. Protect unsaved work

If the form is long, warn before navigating away once it is dirty (`beforeunload`) and keep a draft.

## Reduced motion

No shake animations. If a state change is animated, use opacity only under `prefers-reduced-motion: reduce`.

## Verification checklist

Lines marked (run) behaved as written in headless Chromium 159 on 2026-12-25, with a mocked endpoint.

- [ ] Each error sits next to its field and says what went wrong and what to do (run).
- [ ] Focus moves to the first invalid field and the status region says how many need attention (run; not tried with a
      screen reader).
- [ ] Input survives a failed request: an error status, no network, and no answer within 15 seconds (run).
- [ ] A second press or Enter while pending sends nothing, and the button keeps keyboard focus (run).
- [ ] Without JavaScript the browser validates and the form posts (run).
- [ ] At your narrowest width, an error that wraps to two lines does not move the button away from a click (check this
      with your font: a message that wraps as the field loses focus can push the button from under the pointer).
- [ ] Autofill and password managers work (not verified).

## Upstream references

`web-interface-guidelines:command.md` (Forms), `open-design:craft/state-coverage.md`,
`open-design:craft/form-validation.md`.

## Licence notes

MIT (`web-interface-guidelines:LICENSE`). `open-design:craft/README.md` says its craft notes are adapted from the MIT-licensed refero_skill; the repository's `LICENSE` is headed Apache-2.0 but is not its standard text. Rules paraphrased, code original.
