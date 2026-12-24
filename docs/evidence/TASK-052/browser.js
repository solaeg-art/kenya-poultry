// TASK-052 browser checks (run by run_browser.py; not a pytest test). Chromium through Playwright.
// Usage: node browser.js baseURL list.json shotsDir pdfDir
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const [, , base, listFile, shots, pdfDir] = process.argv;
const items = JSON.parse(fs.readFileSync(listFile, 'utf8'));
let failures = 0, outside = [], requested = 0;
const check = (ok, what) => { if (!ok) { failures++; console.log('FAIL ' + what); } };

async function load(page) {          // scroll everything into view so lazy pictures load, then wait for all
  for (const img of await page.$$('img')) await img.scrollIntoViewIfNeeded();
  await page.waitForFunction(() => [...document.images].every((i) => i.complete && i.naturalWidth > 0), null,
    { timeout: 10000 });
  await page.evaluate(() => window.scrollTo(0, 0));
}

async function measure(page) {
  return page.evaluate(() => {
    const box = (e) => e && e.getBoundingClientRect();
    const main = document.querySelector('main'), cs = getComputedStyle(main);
    const content = box(main).width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    const top = document.querySelector('figure.pic.first'), drawing = document.querySelector('section.drawing');
    const band = top && top.querySelector('.band'), h2 = document.querySelector('h2');
    return {
      content, scroll: document.documentElement.scrollWidth,
      top: top && box(top.querySelector('img')).width,
      topHeight: top && box(top.querySelector('img')).height,
      gap: top && drawing && box(drawing).top - box(top).bottom,
      next: !!(top && top.nextElementSibling === drawing),
      topBeforeDrawing: document.querySelectorAll('section.drawing img').length === 0,
      below: [...document.querySelectorAll('.pics img')].map((i) => ({ w: box(i).width, y: box(i).top,
        lazy: i.loading, after: box(i).top >= box(drawing).bottom })),
      band: band && { size: parseFloat(getComputedStyle(band).fontSize), h2: parseFloat(getComputedStyle(h2).fontSize),
        weight: getComputedStyle(band).fontWeight, colour: getComputedStyle(band).color,
        back: getComputedStyle(band).backgroundColor },
      sources: [...document.images].map((i) => new URL(i.src).pathname),
    };
  });
}

(async () => {
  const browser = await chromium.launch();
  for (const item of items) {
    for (const [width, label] of [[360, '360'], [1280, 'wide']]) {
      const context = await browser.newContext({ viewport: { width, height: 800 } });
      const page = await context.newPage();
      page.on('request', (r) => { requested++; if (!r.url().startsWith(base + '/')) outside.push(r.url()); });
      const where = `${item.name} ${label}`;
      await page.goto(`${base}/planner/${item.lang}/`);                              // the form
      await page.goto(`${base}/planner/${item.lang}/p/${item.token}/`);              // the link page
      await Promise.all([page.waitForNavigation(),
        page.click(`form[action="/planner/${item.lang}/help/"] button`)]);          // no visit, no change
      await load(page);
      if (!item.states) {
        check(await page.$$eval('img', (l) => l.length) === 0, `${where}: step 1 has a picture`);
        check(await page.$('.band') === null, `${where}: step 1 has the band`);
        await context.close();
        continue;
      }
      const made = item.states.filter((s) => s === 'made').length;
      const m = await measure(page);
      check(m.sources.length === made, `${where}: ${m.sources.length} pictures, ${made} made`);
      check(m.sources.every((s) => s.startsWith('/planner/pic/')), `${where}: a picture from elsewhere`);
      check(m.scroll <= width, `${where}: horizontal scroll ${m.scroll}`);
      check(m.topBeforeDrawing, `${where}: a picture inside the drawing`);
      if (item.states[0] === 'made') {
        check(Math.abs(m.top - m.content) < 1, `${where}: picture 1 ${m.top} of content ${m.content}`);
        check(m.next && m.gap >= 0 && m.gap < 40, `${where}: not directly above the drawing (${m.gap})`);
        check(m.band.size >= m.band.h2 && m.band.weight === '700' && m.band.colour === 'rgb(255, 255, 255)'
          && m.band.back === 'rgb(27, 27, 27)', `${where}: band ${JSON.stringify(m.band)}`);
        check(m.below.every((b) => b.w < m.top), `${where}: a lower picture is not smaller`);
      } else check(m.top === null, `${where}: something above the drawing`);
      check(m.below.every((b) => b.lazy === 'lazy' && b.after), `${where}: lower pictures ${JSON.stringify(m.below)}`);
      if (m.below.length === 2) check(width === 360 ? m.below[0].y < m.below[1].y : m.below[0].y === m.below[1].y,
        `${where}: lower pictures side by side only when wide`);
      console.log(`${where}: content ${Math.round(m.content)} px, picture 1 ${m.top ? Math.round(m.top) + 'x' +
        Math.round(m.topHeight) : 'none'}, below ${m.below.map((b) => Math.round(b.w))}`);
      // screenshots: from picture 1 (or the drawing) to the materials heading
      const clip = await page.evaluate(() => {
        const start = document.querySelector('figure.pic.first') || document.querySelector('section.drawing');
        const end = document.querySelector('section.drawing ~ h2');
        const y = start.getBoundingClientRect().top + window.scrollY - 8;
        return { x: 0, y, width: window.innerWidth,
          height: end.getBoundingClientRect().bottom + window.scrollY - y };
      });
      if (['3', '0', 'picture1-missing', '1'].includes(item.name.replace(/-(en|sw)$/, '')))
        await page.screenshot({ path: path.join(shots, `${item.name}-${label}.jpg`), type: 'jpeg', quality: 45,
          fullPage: true, clip });
      for (const source of m.sources) await page.goto(base + source);              // each picture on its own
      if (width === 1280) {                                                        // the printable form
        await page.goto(`${base}/planner/${item.lang}/p/${item.token}/`);
        await Promise.all([page.waitForNavigation(), page.click(`form[action="/planner/${item.lang}/help/"] button`)]);
        await page.setViewportSize({ width: 718, height: 1000 });                  // A4 less 1 cm margins
        await page.emulateMedia({ media: 'print' });
        await load(page);
        const p = await measure(page);
        if (item.states[0] === 'made') {
          check(Math.abs(p.top - p.content) < 1, `${where} print: picture 1 ${p.top} of content ${p.content}`);
          check(p.next, `${where} print: something between picture 1 and the drawing`);
        }
        await page.pdf({ path: path.join(pdfDir, `${item.name}.pdf`), format: 'A4', printBackground: false,
          margin: { top: '1cm', bottom: '1cm', left: '1cm', right: '1cm' } });
      }
      await context.close();
    }
  }
  await browser.close();
  console.log(`requests: ${requested}, outside the platform: ${outside.length} ${outside.slice(0, 5).join(' ')}`);
  console.log(`failed checks: ${failures}`);
  process.exit(failures || outside.length ? 1 : 0);
})().catch((e) => { console.log(e.stack); process.exit(2); });
