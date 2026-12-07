// TASK-009 AC2 and AC7: checks the recordings made by record.js.
// Usage: node check.js <on-dir> <off-dir> <base-dir> <out.txt>
// Each directory holds chromium.json (all pages) and firefox.json (front page).
const fs = require('fs');
const [onDir, offDir, baseDir, outFile] = process.argv.slice(2);
const load = (d, e) => JSON.parse(fs.readFileSync(`${d}/${e}.json`, 'utf8'));
const lines = [];
let failures = 0;
const say = (t) => { lines.push(t); console.log(t); };
const fail = (t) => { failures++; say('FAIL ' + t); };
const px = (v) => parseFloat(v);
const REM = 16;
const E = 0.01;
const KEYS = ['left', 'top', 'width', 'height', 'display', 'fontSize', 'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft', 'gap', 'rowGap', 'columnGap', 'text'];

function sameElements(a, b, label) {
  let bad = 0;
  for (const sel of Object.keys(a)) {
    if (['markers', 'overflow', 'afterMarkerRemoval'].includes(sel)) continue;
    if (a[sel].length !== b[sel].length) { fail(`${label} ${sel}: ${a[sel].length} elements, expected ${b[sel].length}`); bad++; continue; }
    a[sel].forEach((x, i) => KEYS.forEach((k) => {
      const y = b[sel][i][k];
      const diff = typeof x[k] === 'number' ? Math.abs(x[k] - y) > E : x[k] !== y;
      if (diff) { fail(`${label} ${sel}[${i}] ${k}: ${x[k]} vs ${y}`); bad++; }
    }));
  }
  return bad === 0;
}

const on = { chromium: load(onDir, 'chromium'), firefox: load(onDir, 'firefox') };
const off = { chromium: load(offDir, 'chromium'), firefox: load(offDir, 'firefox') };
const orig = { chromium: load(baseDir, 'chromium'), firefox: load(baseDir, 'firefox') };
// AC2's own widths; the others are recorded for AC7 and for the lead.
const AC2_FRONT = [320, 360, 420, 421, 428, 430, 440, 460, 472, 479, 480, 600, 800, 1280];
const inside = (e, w) => e.width > 0 && e.left >= -E && e.left + e.width <= w + E;

for (const engine of ['chromium', 'firefox']) {
  const rec = on[engine];
  say(`== AC2, switch on, ${engine} ${rec.version} ==`);
  for (const [name, widths] of Object.entries(rec.pages)) {
    for (const [w, r] of Object.entries(widths)) {
      const width = Number(w);
      const front = name === 'front';
      const notes = [];
      let ok = r.overflow.scrollWidth <= width;
      if (!ok) notes.push(`sideways overflow ${r.overflow.scrollWidth}`);
      const entries = front ? r['.lp-top nav a'].concat(r['.lp-top .btn']) : (width >= 1152 ? r['nav.tabs a'] : r['nav.bnav a']);
      const shown = entries.filter((e) => e.display !== 'none');
      const names = shown.map((e) => e.text);
      if (front) {
        for (const need of ['Learn', 'Farm planner', 'Sign in']) {
          const e = shown.find((x) => x.text === need);
          if (!e || !inside(e, width)) { ok = false; notes.push(`${need} not on screen`); }
        }
        const existing = ['How it works', 'Services', 'For farmers', 'Your data'].map((n) => shown.some((x) => x.text === n));
        if (!existing.every((s) => s === (width >= 860))) { ok = false; notes.push('existing links differ from original base'); }
        const font = r['.lp-top .brand'][0].fontSize;
        const linkFont = r['.lp-top nav a'][0].fontSize;
        if (width <= 479) {
          if (px(font) < 0.8 * REM - E || px(linkFont) < 0.8 * REM - E) { ok = false; notes.push(`font below .8rem ${font} ${linkFont}`); }
        } else {
          const o = orig[engine].pages.front[w];
          if (font !== o['.lp-top .brand'][0].fontSize || linkFont !== o['.lp-top nav a'][0].fontSize) { ok = false; notes.push('font differs from original base'); }
        }
      } else {
        if (!names.includes('Planner')) { ok = false; notes.push('no Planner tab'); }
        if (!shown.every((e) => inside(e, width))) { ok = false; notes.push('an entry is off screen'); }
        if (width >= 1152) {
          for (const e of r['nav.tabs a']) {
            if (px(e.paddingLeft) < 0.4 * REM - E || px(e.paddingRight) < 0.4 * REM - E || px(e.columnGap) < 0.25 * REM - E || px(e.fontSize) < 0.8 * REM - E) {
              ok = false; notes.push(`tab ${e.text} below a floor`); }
          }
        } else {
          const o = orig[engine].pages[name][w];
          for (const e of r['nav.bnav a']) {
            const same = o['nav.bnav a'].find((x) => x.text === e.text);
            if (same && (e.paddingLeft !== same.paddingLeft || e.paddingRight !== same.paddingRight || e.columnGap !== same.columnGap || e.fontSize !== same.fontSize)) {
              ok = false; notes.push(`${e.text} differs from original base`); }
          }
        }
      }
      const markersOk = r.markers.length > 0 && r.markers.every((m) => m.display === 'none' && !m.hasBox && m.width === 0 && m.height === 0);
      if (!markersOk) { ok = false; notes.push('marker has a display or box'); }
      // marker removal changes no box where no fit block applies
      const noBlock = front ? width >= 480 : width <= 1151;
      if (noBlock) {
        const after = r.afterMarkerRemoval;
        const before = Object.assign({}, r); delete before.markers; delete before.afterMarkerRemoval; delete before.overflow;
        const a2 = Object.assign({}, after); delete a2.overflow;
        const saved = failures;
        if (!sameElements(before, a2, `marker removal ${name} ${w}`)) { ok = false; notes.push('marker removal changed a box'); }
        else failures = saved;
      }
      if (front && !AC2_FRONT.includes(width)) say(`${name} ${w}px (${engine}): RECORDED (not an AC2 width) ${ok ? 'fits' : notes.join('; ')} scrollWidth=${r.overflow.scrollWidth}`);
      else if (width === 320 && front) say(`${name} ${w}px (${engine}): RECORDED (Q-110) ${ok ? '' : notes.join('; ')} scrollWidth=${r.overflow.scrollWidth}`);
      else {
        say(`${name} ${w}px (${engine}): ${ok ? 'PASS' : 'FAIL ' + notes.join('; ')} scrollWidth=${r.overflow.scrollWidth} entries=${shown.length}`);
        if (!ok) failures++;
      }
    }
  }
}
for (const engine of ['chromium', 'firefox']) {
  say(`== AC7, switch off against a clean checkout of original base (${engine}) ==`);
  for (const [name, widths] of Object.entries(orig[engine].pages)) {
    for (const [w, r] of Object.entries(widths)) {
      const o = off[engine].pages[name][w];
      const noMarker = o.markers.length === 0;
      const same = sameElements(o, r, `off ${engine} ${name} ${w}`);
      const overflowSame = o.overflow.scrollWidth === r.overflow.scrollWidth;
      if (!overflowSame) fail(`off ${name} ${w}: scrollWidth ${o.overflow.scrollWidth} vs ${r.overflow.scrollWidth}`);
      say(`${name} ${w}px (${engine}): ${same && noMarker && overflowSame ? 'PASS' : 'FAIL'} elements equal=${same} markers=${o.markers.length}`);
      if (!noMarker) failures++;
    }
  }
}
say(`RESULT: ${failures === 0 ? 'all checks pass' : failures + ' failure(s) (S4)'}`);
fs.writeFileSync(outFile, lines.join('\n') + '\n');
process.exit(failures === 0 ? 0 : 1);
