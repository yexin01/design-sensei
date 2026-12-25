---
title: "Form errors that keep input and lead to the fix"
kind: recipe
summary: "Original HTML and JavaScript recipe for accessible form validation: validate on blur and submit, keep what was typed, focus the first invalid field, show what happened and how to fix it, and disable only while pending."
source_ids: [web-interface-guidelines, open-design]
pattern_ids: [form-error-recovery]
updated: "2026-12-24"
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
<form id="signup" novalidate>
  <label for="email">Work email</label>
  <input id="email" name="email" type="email" autocomplete="email" required aria-describedby="email-error" />
  <p id="email-error" class="error"></p>
  <button type="submit">Create account</button>
  <p id="status" role="status"></p>
</form>
```

Never block paste, and do not disable the submit button just because fields are empty.

### 2. Validate, explain, focus

```js
const form = document.getElementById("signup");
const message = (f) =>
  f.validity.valueMissing ? `Enter your ${f.labels[0].textContent.toLowerCase()}.`
  : f.validity.typeMismatch ? "Enter an address like name@example.com."
  : "";

function check(field) {
  const text = message(field);
  document.getElementById(`${field.id}-error`).textContent = text;
  if (text) field.setAttribute("aria-invalid", "true");
  else field.removeAttribute("aria-invalid");
  return !text;
}

form.addEventListener("focusout", (e) => e.target.matches("input") && e.target.value && check(e.target));
form.addEventListener("input", (e) => e.target.getAttribute("aria-invalid") && check(e.target));

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const invalid = [...form.querySelectorAll("input")].filter((f) => !check(f));
  if (invalid.length) return invalid[0].focus();

  const button = form.querySelector("button[type=submit]");
  const status = document.getElementById("status");
  button.disabled = true;
  status.textContent = "Creating your account";
  try {
    const res = await fetch("/api/signup", { method: "POST", body: new FormData(form) });
    if (!res.ok) throw new Error(String(res.status));
    status.textContent = "Check your email to confirm the account.";
  } catch {
    status.textContent = "We could not reach the server. Your details are still here; try again.";
  } finally {
    button.disabled = false;
  }
});
```

Validate on the server too and map its errors to the same fields. Report success only after the server confirms it.

### 3. Style the states

```css
input[aria-invalid="true"] { border-color: var(--danger); }
.error { color: var(--danger); min-height: 1.4em; }  /* reserve space so layout does not jump */
input:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
```

Show the error with text and an icon or border, not colour alone.

### 4. Protect unsaved work

If the form is long, warn before navigating away once it is dirty (`beforeunload`) and keep a draft.

## Reduced motion

No shake animations. If a state change is animated, use opacity only under `prefers-reduced-motion: reduce`.

## Verification checklist

- [ ] Errors say what happened and how to fix it, next to the field.
- [ ] Focus moves to the first invalid field; screen readers announce the status.
- [ ] Input survives a failed request.
- [ ] The button cannot be pressed twice while pending.
- [ ] Autofill and password managers work.

## Upstream references

`web-interface-guidelines:command.md` (Forms), `open-design:craft/state-coverage.md`,
`open-design:craft/form-validation.md`.

## Licence notes

MIT (`web-interface-guidelines:LICENSE`) and Apache-2.0 (`open-design:LICENSE`); rules paraphrased, code original.
