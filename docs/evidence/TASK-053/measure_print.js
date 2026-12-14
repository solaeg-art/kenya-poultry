// TASK-053: prints each step 2 page to A4 (1 cm margins) in Chromium and measures the print layout.
// Usage: node measure_print.js list.json out.json pdfdir. Made-up data only.
const pw = require('playwright');
const fs = require('fs');
const path = require('path');
const items = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const outFile = process.argv[3], pdfDir = process.argv[4];
const VIEW = parseInt(process.env.VIEW || '718');
const PAGE_W = 793.7, MARGIN = 37.8;          // A4 width and 1 cm in CSS pixels
(async () => {
  const browser = await chromium_launch(); const ctx = await browser.newContext({ viewport: { width: VIEW, height: 800 }, deviceScaleFactor: parseInt(process.env.DSF || '1') });
  const report = [];
  fs.mkdirSync(pdfDir, { recursive: true });
  for (const item of items) {
    const page = await ctx.newPage();  // 19 cm: the printable width
    await page.setContent(item.html);
    await page.emulateMedia({ media: 'print' });
    const m = await page.evaluate(() => {
      const r = (e) => { const b = e.getBoundingClientRect(); return { left: b.left, right: b.right, width: b.width }; };
      const pick = (sel) => [...document.querySelectorAll(sel)].map((e) => ({ sel, text: e.textContent.replace(/\s+/g, ' ').trim(), ...r(e) }));
      return { scrollWidth: document.documentElement.scrollWidth, sheet: r(document.querySelector('.sheet')),
               main: r(document.querySelector('main')),
               labels: [...document.querySelectorAll('.drawing svg text')].map((t) => t.textContent.replace(/\s+/g, ' ').trim()).filter(Boolean),
               boxes: [...pick('p.note'), ...pick('.flag'), ...pick('.top'), ...pick('.drawing .figs>div'), ...pick('.drawing svg')] };
    });
    const pdf = path.join(pdfDir, item.name + '.pdf');
    await page.pdf({ path: pdf, format: 'A4', margin: { top: '1cm', bottom: '1cm', left: '1cm', right: '1cm' } });
    report.push({ name: item.name, pdf, ...m });
    await page.close();
  }
  await browser.close();
  fs.writeFileSync(outFile, JSON.stringify(report));
})();
function chromium_launch() { return pw.chromium.launch(); }
