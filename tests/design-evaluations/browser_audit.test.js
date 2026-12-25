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
  for (const file of pages) {
    for (const reducedMotion of ["no-preference", "reduce"]) {
      const context = await browser.newContext({ viewport: { width: 375, height: 700 }, reducedMotion });
      const page = await context.newPage();
      await page.route(/^https?:/, (route) => route.abort()); // fixtures must not use the network
      await page.goto(pathToFileURL(file).href, { waitUntil: "load" });
      const before = await page.content();
      const report = await page.evaluate(audit);
      report.pageUnchanged = before === (await page.content());
      reports[`${require("path").basename(require("path").dirname(file))}:${reducedMotion}`] = report;
      await context.close();
    }
  }
  await browser.close();
  process.stdout.write(JSON.stringify(reports));
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
