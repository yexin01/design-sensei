// Runs the browser audit on fixture pages in headless Chromium and prints the reports as JSON.
// usage: node browser_audit.test.js <browser-audit.js> <page.html>...
// Exit 77 means "cannot run here" (no playwright or no browser).
"use strict";
const fs = require("fs");
const { pathToFileURL } = require("url");

let chromium;
try {
  ({ chromium } = require("playwright"));
} catch (error) {
  console.error(String(error));
  process.exit(77);
}

(async () => {
  const [script, ...pages] = process.argv.slice(2);
  const audit = fs.readFileSync(script, "utf8");
  let browser;
  try {
    browser = await chromium.launch();
  } catch (error) {
    console.error(String(error));
    process.exit(77);
  }
  const reports = {};
  const settings = { "no-preference": {}, reduce: { reducedMotion: "reduce" }, "forced-colors": { forcedColors: "active", colorScheme: "dark" } };
  for (const file of pages) {
    await Promise.all(Object.entries(settings).map(async ([name, options]) => {
      if (name === "forced-colors" && !/good-site|well-designed|audit-dark|audit-forced/.test(file)) return;
      const context = await browser.newContext({ viewport: { width: 375, height: 700 }, ...options });
      const page = await context.newPage();
      await page.route(/^https?:/, (route) => route.abort()); // fixtures must not use the network
      await page.goto(pathToFileURL(file).href, { waitUntil: "load" });
      // what the audit has to leave as it found it
      const state = () => page.evaluate(() => {
        const selection = getSelection();
        const focused = document.querySelector(":focus");
        return JSON.stringify([scrollX, scrollY, document.querySelectorAll("*").length, selection.toString(), selection.anchorOffset,
          focused && focused.outerHTML, focused && focused.selectionStart, focused && focused.selectionEnd]);
      });
      const before = [await page.content(), await state()];
      const report = await page.evaluate(audit).catch((error) => ({ crashed: String(error) }));
      const after = [await page.content(), await state()];
      report.pageUnchanged = before.join() === after.join();
      report.openDialogs = await page.locator("dialog[open]").evaluateAll((list) => list.map((dialog) => dialog.id));
      report.title = await page.title();
      report.stillLit = await page.locator("body > p .lit").evaluateAll((list) => list.map((el) => el.id));
      report.sheetsLeft = await page.evaluate(() => {
        const read = (proto, name, of) => Object.getOwnPropertyDescriptor(proto, name).get.call(of); // past named form fields
        return [...document.querySelectorAll("*")].reduce((n, el) => n + (read(Element.prototype, "shadowRoot", el)?.adoptedStyleSheets.length || 0),
          read(Document.prototype, "adoptedStyleSheets", document).length);
      });
      await page.keyboard.press("Tab"); // whoever walks through the page afterwards starts at its top
      report.nextTab = await page.evaluate(() => Object.getOwnPropertyDescriptor(Document.prototype, "activeElement").get.call(document)?.getAttribute?.("id"));
      reports[`${require("path").basename(require("path").dirname(file))}:${name}`] = report;
      await context.close();
    }));
  }
  await browser.close();
  process.stdout.write(JSON.stringify(reports));
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
