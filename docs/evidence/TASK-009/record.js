// TASK-009 AC2 and AC7: a scripted recording in a real browser, run from
// outside the Python suite with the machine's own Playwright and browsers.
// Usage: node record.js <base-url> <cookies.json> <out.json> <engine> <scope> [screenshot-dir]
//   engine: chromium | firefox     scope: all | front
// For every width it records, for each top-bar and menu element, the box
// and the computed display, font-size, padding and gap; the page's
// horizontal overflow; each planner marker's computed display and box; and
// the same recording again after the marker elements are removed.
const pw = require('playwright');
const fs = require('fs');
const path = require('path');

const [base, cookieFile, outFile, engine, scope, shotDir] = process.argv.slice(2);
const cookies = JSON.parse(fs.readFileSync(cookieFile, 'utf8'));
const WIDTHS = [320, 360, 420, 421, 428, 430, 440, 460, 472, 479, 480, 600, 800, 1151, 1152, 1280];
const ROLE_PAGES = { komy: '/komy/', helper: '/', supplier: '/', pickup: '/' };

// Everything measured on a page: selector -> list of element records.
const SELECTORS = {
  front: ['.lp-top .brand', '.lp-top nav a', '.lp-top .btn'],
  role: ['.topbar .brand', '.topbar .chip', '.topbar .signout', 'nav.tabs a', 'nav.bnav a'],
};

function measure(args) {
  const { selectors } = args;
  const round = (n) => Math.round(n * 100) / 100;
  const one = (el) => {
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    return { text: el.textContent.trim().replace(/\s+/g, ' '), left: round(r.left), top: round(r.top),
             width: round(r.width), height: round(r.height), display: s.display, fontSize: s.fontSize,
             paddingTop: s.paddingTop, paddingRight: s.paddingRight, paddingBottom: s.paddingBottom,
             paddingLeft: s.paddingLeft, gap: s.gap, rowGap: s.rowGap, columnGap: s.columnGap };
  };
  const out = {};
  for (const sel of selectors) out[sel] = Array.from(document.querySelectorAll(sel)).map(one);
  out.markers = Array.from(document.querySelectorAll('.pl-marker')).map((m) => {
    const r = m.getBoundingClientRect();
    return { display: getComputedStyle(m).display, width: r.width, height: r.height,
             hasBox: m.getClientRects().length > 0 };
  });
  out.overflow = { scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth };
  return out;
}

(async () => {
  const browserType = pw[engine];
  const options = engine === 'chromium' ? { executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox'] } : {};
  const browser = await browserType.launch(options);
  const result = { engine, version: browser.version(), pages: {} };
  const targets = [['front', '/', null]];
  if (scope === 'all') for (const [role, p] of Object.entries(ROLE_PAGES)) targets.push([role, p, role]);
  for (const [name, url, role] of targets) {
    result.pages[name] = {};
    for (const width of WIDTHS) {
      const context = await browser.newContext({ viewport: { width, height: 800 } });
      if (role) await context.addCookies(Object.entries(cookies[role]).map(([k, v]) => ({ name: k, value: v, url: base })));
      const page = await context.newPage();
      await page.goto(base + url);
      const selectors = SELECTORS[role ? 'role' : 'front'];
      const rec = await page.evaluate(measure, { selectors });
      if (shotDir) {
        fs.mkdirSync(shotDir, { recursive: true });
        await page.screenshot({ path: path.join(shotDir, `${engine}-${name}-${width}.png`) });
      }
      await page.evaluate(() => document.querySelectorAll('.pl-marker').forEach((m) => m.remove()));
      rec.afterMarkerRemoval = await page.evaluate(measure, { selectors });
      delete rec.afterMarkerRemoval.markers;
      result.pages[name][width] = rec;
      await context.close();
    }
  }
  await browser.close();
  fs.writeFileSync(outFile, JSON.stringify(result, null, 1));
  console.log(`recorded ${engine} ${scope} -> ${outFile}`);
})();
