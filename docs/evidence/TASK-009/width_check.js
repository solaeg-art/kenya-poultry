// TASK-009 AC2: width check in a real browser, run from outside the
// Python suite. Usage: node width_check.js <base-url> <cookies.json> <out-dir>
// <cookies.json> maps each made-up role to its session cookie values.
// Uses the machine's own Playwright and Chrome; adds no project dependency.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const [base, cookieFile, outDir, mode] = process.argv.slice(2);
const off = mode === 'off'; // the same pages with the switch off: for comparison only
const cookies = JSON.parse(fs.readFileSync(cookieFile, 'utf8'));
fs.mkdirSync(outDir, { recursive: true });

const FRONT_WIDTHS = [360, 600, 800, 1280];
const ROLE_WIDTHS = [360, 600, 800, 1151, 1152, 1280];
const ROLES = {
  komy: { page: '/komy/', entries: ['Back office', 'Farmers', 'Orders', 'Requests', 'Report', 'Learn', 'Planner'] },
  helper: { page: '/', entries: ['Home', 'Farmers', 'Orders', 'Problems', 'Support', 'Learn', 'Planner'] },
  supplier: { page: '/', entries: ['Home', 'Orders', 'Prices', 'Problems', 'Learn', 'Planner'] },
  pickup: { page: '/', entries: ['Home', 'Deliveries', 'Learn', 'Planner'] },
};
if (off) { for (const r of Object.values(ROLES)) r.entries = r.entries.filter((e) => e !== 'Planner'); }
const lines = [];
let failures = 0;
const say = (text) => { lines.push(text); console.log(text); };

async function overflow(page, width) {
  return page.evaluate((w) => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
    bodyScrollWidth: document.body.scrollWidth,
  }), width);
}

// Each element's box inside [0, width] and visible.
async function boxes(page, selector) {
  return page.evaluate((sel) => Array.from(document.querySelectorAll(sel)).map((a) => {
    const r = a.getBoundingClientRect();
    const s = getComputedStyle(a);
    // the text's own extent, to see a label spilling past its box
    const range = document.createRange();
    range.selectNodeContents(a);
    const t = range.getBoundingClientRect();
    return { text: a.textContent.trim(), left: r.left, right: r.right, width: r.width,
             shown: s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0,
             textLeft: t.left, textRight: t.right };
  }), selector);
}

(async () => {
  const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  // front page, no session
  for (const width of [...FRONT_WIDTHS, 320]) {
    const context = await browser.newContext({ viewport: { width, height: 800 } });
    const page = await context.newPage();
    await page.goto(base + '/');
    const o = await overflow(page, width);
    const links = await boxes(page, '.lp-top nav a, .lp-top .btn');
    const byText = Object.fromEntries(links.map((l) => [l.text, l]));
    const need = off ? ['Learn', 'Sign in'] : ['Learn', 'Farm planner', 'Sign in'];
    const inside = need.every((n) => byText[n] && byText[n].shown && byText[n].left >= 0 && byText[n].right <= width);
    const existing = ['How it works', 'Services', 'For farmers', 'Your data'];
    const existingShown = existing.map((n) => !!(byText[n] && byText[n].shown));
    const asBase = existingShown.every((s) => s === (width >= 860));
    const noScroll = o.scrollWidth <= width;
    const ok = inside && noScroll && asBase;
    const record = width === 320;
    say(`front ${width}px: ${record ? 'RECORDED' : ok ? 'PASS' : 'FAIL'} scrollWidth=${o.scrollWidth} entries inside=${inside} existing links shown=${JSON.stringify(existingShown)} as-base-sha=${asBase}`
        + ' ' + JSON.stringify(need.map((n) => byText[n] ? [Math.round(byText[n].left), Math.round(byText[n].right)] : null)));
    if (!ok && !record) failures++;
    await page.screenshot({ path: path.join(outDir, `front-${width}.png`) });
    await context.close();
  }
  // each role's signed-in page
  for (const [role, spec] of Object.entries(ROLES)) {
    for (const width of ROLE_WIDTHS) {
      const context = await browser.newContext({ viewport: { width, height: 800 } });
      await context.addCookies(Object.entries(cookies[role]).map(([name, value]) => ({
        name, value, url: base })));
      const page = await context.newPage();
      await page.goto(base + spec.page);
      const placement = width >= 1152 ? 'tabs' : 'bnav';
      const o = await overflow(page, width);
      const items = await boxes(page, `nav.${placement} a`);
      const labels = items.map((i) => i.text);
      const sameList = JSON.stringify(labels) === JSON.stringify(spec.entries);
      const inside = items.every((i) => i.shown && i.left >= 0 && i.right <= width);
      const hidden = await boxes(page, `nav.${placement === 'tabs' ? 'bnav' : 'tabs'} a`);
      const otherHidden = hidden.every((i) => !i.shown);
      const spill = items.filter((i) => i.textLeft < i.left - 0.5 || i.textRight > i.right + 0.5).map((i) => i.text);
      const noScroll = o.scrollWidth <= width;
      const ok = sameList && inside && noScroll && otherHidden;
      say(`${role} ${width}px (${placement}): ${ok ? 'PASS' : 'FAIL'} scrollWidth=${o.scrollWidth} entries=${labels.length} listed=${sameList} inside=${inside} other placement hidden=${otherHidden} label spills out of its box=${JSON.stringify(spill)}`);
      if (!ok) failures++;
      await page.screenshot({ path: path.join(outDir, `${role}-${width}.png`) });
      await context.close();
    }
  }
  await browser.close();
  say(`RESULT: ${failures === 0 ? 'all widths pass' : failures + ' width check(s) failed (S4)'}`);
  fs.writeFileSync(path.join(outDir, 'width-check-output.txt'), lines.join('\n') + '\n');
  process.exit(failures === 0 ? 0 : 1);
})();
