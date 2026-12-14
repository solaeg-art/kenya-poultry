// TASK-031 (lead-added item under AC6): the planner pages' sideways scroll at 360 px and 320 px,
// in both languages, in Chromium. Driven by run_responsive.py (it starts the servers and writes the
// cases file). Usage: node measure_width.js cases.json out.json
// Tolerance: document scroll width at most the window width. Made-up data only.
const pw = require('playwright');
const fs = require('fs');

const spec = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const WIDTHS = [[360, 740], [320, 640]];

async function fill(page, values) {
  await page.evaluate((v) => {
    const form = document.querySelector('form[action$="/submit/"]');
    for (const el of Array.from(form.elements)) {
      if (!el.name || el.name === 'form_token') continue;
      if (el.type === 'checkbox') el.checked = (v[el.name] === 'on');
      else if (el.name in v) el.value = v[el.name];
    }
  }, values);
}

async function measure(page, label, rows, width) {
  const m = await page.evaluate(() => {
    const d = document.documentElement;
    let widest = null, max = 0;
    for (const el of document.querySelectorAll('body *')) {
      const r = el.getBoundingClientRect();
      if (r.right > max) { max = r.right; widest = el.tagName.toLowerCase() + (el.className ? '.' + String(el.className.baseVal ?? el.className).split(' ')[0] : ''); }
    }
    return { scrollWidth: d.scrollWidth, clientWidth: d.clientWidth, rightmost: Math.round(max), element: widest,
             heading: ((document.querySelector('h1') || {}).textContent || '').trim().slice(0, 60),
             words: document.body.innerText.split(/\s+/).length };
  });
  rows.push({ page: label, window: width, scrollWidth: m.scrollWidth, clientWidth: m.clientWidth,
              rightmost_edge: m.rightmost, rightmost_element: m.element, heading: m.heading, words: m.words, ok: m.scrollWidth <= width });
}

(async () => {
  const browser = await pw.chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  const rows = [];
  for (const [width, height] of WIDTHS) {
    for (const lang of ['en', 'sw']) {
      const context = await browser.newContext({ viewport: { width, height }, javaScriptEnabled: true });
      const page = await context.newPage();
      const base = spec.base_on;
      await page.goto(`${base}/planner/${lang}/`);
      await measure(page, `${lang} form`, rows, width);
      const submit = async (c) => {
        await page.goto(`${base}/planner/${lang}/`);
        await fill(page, c.values);
        await Promise.all([page.waitForNavigation(), page.evaluate(() => document.querySelector('form[action$="/submit/"]').submit())]);
      };
      for (const c of spec.cases) {
        await submit(c);
        await measure(page, `${lang} step 1 result: ${c.name}`, rows, width);
        const hasDelete = await page.$('form[action$="/delete/"] button');
        const hasConfirm = await page.$('form[action$="/confirm/"] button');
        if (c.deep) {
          const link = await page.$('a.private');
          if (link) {
            await Promise.all([page.waitForNavigation(), link.click()]);
            await measure(page, `${lang} link page: ${c.name}`, rows, width);
          }
          if (hasDelete) {
            await submit(c);
            await Promise.all([page.waitForNavigation(), page.click('form[action$="/delete/"] button')]);
            await measure(page, `${lang} Confirm-and-delete question page: ${c.name}`, rows, width);
          }
        }
        if (hasConfirm) {
          await submit(c);
          await Promise.all([page.waitForNavigation(), page.click('form[action$="/confirm/"] button')]);
          await measure(page, `${lang} step 2 (with the drawing): ${c.name}`, rows, width);
          const link = await page.$('a.private');
          if (c.deep && link) {
            await Promise.all([page.waitForNavigation(), link.click()]);
            await measure(page, `${lang} link page after step 2: ${c.name}`, rows, width);
          }
        }
      }
      // expired page: a Confirm press with an unknown token
      await page.goto(`${spec.base_on}/planner/${lang}/`);
      await Promise.all([page.waitForNavigation(), page.evaluate((lang) => {
        const f = document.createElement('form'); f.method = 'POST'; f.action = `/planner/${lang}/confirm/`;
        const i = document.createElement('input'); i.type = 'hidden'; i.name = 'form_token'; i.value = 'a'.repeat(64);
        f.appendChild(i); document.body.appendChild(f); f.submit();
      }, lang)]);
      await measure(page, `${lang} expired page`, rows, width);
      // busy page: a submit on the server whose stand-in errors
      await page.goto(`${spec.base_busy}/planner/${lang}/`);
      await fill(page, spec.cases[0].values);
      await Promise.all([page.waitForNavigation(), page.evaluate(() => document.querySelector('form[action$="/submit/"]').submit())]);
      await measure(page, `${lang} busy page`, rows, width);
      // not-available page: the switch off
      await page.goto(`${spec.base_off}/planner/${lang}/`);
      await measure(page, `${lang} not-available page`, rows, width);
      await context.close();
    }
  }
  await browser.close();
  fs.writeFileSync(process.argv[3], JSON.stringify(rows, null, 2) + '\n');
  let bad = 0;
  for (const r of rows) {
    if (!r.ok) bad++;
    console.log(`${r.ok ? 'PASS' : 'FAIL'} ${r.window}px ${r.page}: scrollWidth ${r.scrollWidth} (rightmost edge ${r.rightmost_edge}, ${r.rightmost_element}; h1 "${r.heading}", ${r.words} words)`);
  }
  console.log(`RESULT: ${rows.length} measurements, ${bad} over the window width`);
  process.exit(bad ? 1 : 0);
})();
