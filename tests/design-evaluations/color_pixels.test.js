// Paints solid boxes in headless Chromium and prints the pixel of each as JSON [[r, g, b], ...].
// usage: node color_pixels.test.js '<JSON list of CSS colours>'
// Exit 77 means "cannot run here" (no playwright or no browser).
"use strict";
let chromium;
try {
  ({ chromium } = require("playwright"));
} catch (error) {
  console.error(String(error));
  process.exit(77);
}

const COLUMNS = 80, SIZE = 10;

(async () => {
  const colors = JSON.parse(process.argv[2]);
  let browser;
  try {
    browser = await chromium.launch();
  } catch (error) {
    console.error(String(error));
    process.exit(77);
  }
  const page = await browser.newPage({ viewport: { width: COLUMNS * SIZE, height: 600 }, deviceScaleFactor: 1 });
  const boxes = colors.map((c, i) => `<div style="left:${(i % COLUMNS) * SIZE}px;top:${Math.floor(i / COLUMNS) * SIZE}px;background:${c}"></div>`);
  await page.setContent(`<style>body{margin:0;background:#fff}div{position:absolute;width:${SIZE}px;height:${SIZE}px}</style>${boxes.join("")}`);
  const height = Math.ceil(colors.length / COLUMNS) * SIZE;
  const png = (await page.screenshot({ clip: { x: 0, y: 0, width: COLUMNS * SIZE, height } })).toString("base64");
  const pixels = await page.evaluate(async ([data, count, columns, size]) => {
    const image = new Image();
    image.src = "data:image/png;base64," + data;
    await image.decode();
    const canvas = document.createElement("canvas");
    canvas.width = image.width;
    canvas.height = image.height;
    const context = canvas.getContext("2d");
    context.drawImage(image, 0, 0);
    const half = size / 2;
    return Array.from({ length: count }, (_, i) =>
      Array.from(context.getImageData((i % columns) * size + half, Math.floor(i / columns) * size + half, 1, 1).data).slice(0, 3));
  }, [png, colors.length, COLUMNS, SIZE]);
  await browser.close();
  process.stdout.write(JSON.stringify(pixels));
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
