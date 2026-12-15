// TASK-034 stand-alone browser measurement (AC2, AC3, AC4). Chromium through Playwright; nothing here is a pytest test.
// Usage: node measure.js list.json out.json shotsDir pdfDir
//   list.json: [{ name, html, kind: "page" | "svg", lang }]  (html is a whole page; an "svg" item is wrapped by the driver
//   in the step 2 page's own stylesheet and drawing block, so its layout rules are the real ones).
// For every item it measures, on screen at 360 px (device scale 1) and in print media at the printable width of A4
// with 1 cm margins (718 px), every drawing in it: the text boxes (overlap, clipped, leader ends inside a label), the
// computed fill of every solid face (with a control run that adds SPIKE-013's `.ol{fill:none}` fault), the outline and
// timber stroke widths and the label heights as drawn (CSS px times the scale the drawing is shown at), bold part names,
// the symbols' size and clearance, the grey value of every face tone, and the width the drawing spans. It also prints the
// item to an A4 PDF with 1 cm margins. Made-up data only.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const [, , listFile, outFile, shotsDir, pdfDir] = process.argv;
const items = JSON.parse(fs.readFileSync(listFile, 'utf8'));
const PRINT_W = 718;           // 19 cm: A4 (21 cm) less two 1 cm margins, in CSS px

// ---- run inside the page: everything about every drawing in it
function measureDrawings() {
  const luma = (rgb) => { const m = rgb.match(/[\d.]+/g).map(Number); return (0.299 * m[0] + 0.587 * m[1] + 0.114 * m[2]) / 255 * 100; };
  const hex = (h) => { const n = parseInt(h.slice(1), 16); return `rgb(${n >> 16}, ${(n >> 8) & 255}, ${n & 255})`; };
  const toneOf = (svg, fillValue) => {            // the base tone of a face: a plain colour, or the first rect of the pattern it points to
    const m = fillValue.match(/url\(["']?#([^"')]+)["']?\)/);
    if (!m) return fillValue;
    const pattern = svg.querySelector('#' + CSS.escape(m[1]));
    const rect = pattern && pattern.querySelector('rect');
    const f = rect && rect.getAttribute('fill');
    return f ? hex(f) : null;
  };
  const figs = document.querySelector('.drawing .figs') || document.body;
  const main = document.querySelector('main') || document.body;
  const cw = (el) => { const cs = getComputedStyle(el), r = el.getBoundingClientRect(); return r.width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight); };
  const result = { scrollWidth: document.documentElement.scrollWidth, figsWidth: figs.getBoundingClientRect().width, mainContent: cw(main), drawings: [] };
  const eps = 0.5;
  for (const svg of document.querySelectorAll('.drawing svg')) {
    const box = svg.getBoundingClientRect();
    const ctm = svg.getScreenCTM();
    const k = ctm.a;                                   // drawing units to screen px, letterboxing included
    const kind = svg.classList.contains('site-plan') ? 'site-plan' : 'house-view';
    const rect = (e) => { const b = e.getBoundingClientRect(); return { l: b.left, t: b.top, r: b.right, b: b.bottom }; };
    const texts = [...svg.querySelectorAll('text')].map((e) => ({
      id: e.getAttribute('data-item') || e.getAttribute('data-part') || e.getAttribute('data-side') || e.getAttribute('data-group') || e.getAttribute('data-symbol') || e.getAttribute('data-fixed') || e.textContent.trim().slice(0, 30),
      fontPx: parseFloat(getComputedStyle(e).fontSize) * k, extra: e.hasAttribute('data-symbol') || e.hasAttribute('data-fixed'), ...rect(e) }));
    const tspanSizes = [...svg.querySelectorAll('text tspan')].map((e) => parseFloat(getComputedStyle(e).fontSize) * k);
    const leaders = [...svg.querySelectorAll('line.ld')].map((e) => {
      const m = e.getScreenCTM();
      const p = (x, y) => ({ x: m.a * x + m.c * y + m.e, y: m.b * x + m.d * y + m.f });
      return [p(+e.getAttribute('x1'), +e.getAttribute('y1')), p(+e.getAttribute('x2'), +e.getAttribute('y2'))];
    });
    const hit = (b, p) => p.x > b.l + eps && p.x < b.r - eps && p.y > b.t + eps && p.y < b.b - eps;
    const overlaps = [], clipped = [], leaderInText = [];
    texts.forEach((a, i) => {
      if (a.l < box.left - 0.01 || a.t < box.top - 0.01 || a.r > box.right + 0.01 || a.b > box.bottom + 0.01) clipped.push(a.id);
      texts.slice(i + 1).forEach((b) => { if (a.l < b.r - eps && b.l < a.r - eps && a.t < b.b - eps && b.t < a.b - eps) overlaps.push([a.id, b.id]); });
    });
    leaders.forEach((ends, n) => ends.forEach((p) => texts.forEach((t) => { if (hit(t, p)) leaderInText.push([n, t.id]); })));
    // part names are bold
    const partNames = [...svg.querySelectorAll('text.label.part')].map((e) => {
      const nm = [...e.querySelectorAll('tspan.nm')];
      const firsts = nm.length ? nm : [e];
      return { part: e.getAttribute('data-part'), weights: firsts.map((t) => parseInt(getComputedStyle(t).fontWeight, 10)) };
    });
    // faces: the fill in effect after the stylesheet
    const faceEls = kind === 'house-view' ? [...svg.querySelectorAll('polygon[data-face]')] : [...svg.querySelectorAll('rect.land, rect.house, rect.place')];
    const faces = faceEls.map((e) => {
      const fill = getComputedStyle(e).fill;
      const tone = toneOf(svg, fill);
      return { face: e.getAttribute('data-face') || e.getAttribute('class'), cls: e.getAttribute('class'), fill, tone, grey: tone && tone.startsWith('rgb') ? luma(tone) : null,
               hidden: fill === 'none' || fill === 'transparent' || /rgba\(.*,\s*0\)$/.test(fill) };
    });
    // a label, line or outline style never sets a fill: every rule that sets one matches only what it should
    const setters = [];
    for (const sheet of svg.querySelectorAll('style')) {
      for (const rule of sheet.sheet ? [...sheet.sheet.cssRules] : []) {
        if (rule.style && rule.style.fill && rule.style.fill !== '') {
          const matched = [...svg.querySelectorAll(rule.selectorText)];
          setters.push({ selector: rule.selectorText, fill: rule.style.fill, onFaces: matched.filter((e) => faceEls.includes(e)).length, onLabels: matched.filter((e) => e.tagName === 'text' || e.tagName === 'tspan').length });
        }
      }
    }
    // control run: SPIKE-013's fault added as one more rule for the class every face carries for its outline
    const control = document.createElementNS('http://www.w3.org/2000/svg', 'style');
    control.textContent = `svg.${kind === 'house-view' ? 'house-view' : 'site-plan'} .ol, svg.house-view .ol{fill:none}`;
    svg.appendChild(control);
    const controlHidden = faceEls.filter((e) => getComputedStyle(e).fill === 'none').length;
    svg.removeChild(control);
    // strokes as drawn
    const strokeOf = (sel) => [...svg.querySelectorAll(sel)].map((e) => parseFloat(getComputedStyle(e).strokeWidth) * k);
    const ol = strokeOf('.ol'), timber = strokeOf('.fr, .tb');
    // symbols
    const symbols = [...svg.querySelectorAll('g.symbol')].map((g) => { const b = rect(g); const labels = texts.filter((t) => t.id === g.getAttribute('data-symbol')); return { symbol: g.getAttribute('data-symbol'), w: b.r - b.l, h: b.b - b.t, ...b, hasText: g.querySelectorAll('text').length, hasLine: g.querySelectorAll('line').length, labels: labels.length }; });
    const others = [];
    for (const e of svg.querySelectorAll('polygon.face, polygon.ol, polygon.dash, polygon.ground, polygon.shadow, g.dimension line, line.ld, line.fr, line.dash, line.ext, rect.land, rect.house, rect.place, rect.strip, text')) {
      if (e.closest('g.symbol')) continue;
      if (e.tagName === 'text' && (e.hasAttribute('data-symbol') || e.hasAttribute('data-fixed'))) continue;
      const b = rect(e);
      if (b.r - b.l > 0 || b.b - b.t > 0) others.push({ what: e.tagName + '.' + (e.getAttribute('class') || ''), ...b });
    }
    const symbolClash = [];
    if (kind === 'house-view') {
      symbols.forEach((s) => others.forEach((o) => { if (s.l < o.r - eps && o.l < s.r - eps && s.t < o.b - eps && o.t < s.b - eps) symbolClash.push([s.symbol, o.what]); }));
      const symbolLabels = texts.filter((t) => t.extra);
      symbolLabels.forEach((a) => symbols.forEach((s) => { if (a.l < s.r - eps && s.l < a.r - eps && a.t < s.b - eps && s.t < a.b - eps) symbolClash.push([a.id, s.symbol]); }));
    }
    // the ink: the union of everything the drawing paints (patterns, defs and filters excluded), against the box and the content width
    let inkLeft = Infinity, inkRight = -Infinity;
    for (const e of svg.querySelectorAll('polygon, line, rect, text, circle, ellipse, path')) {
      if (e.closest('pattern, defs, filter, linearGradient, clipPath, mask')) continue;
      const b = e.getBoundingClientRect();
      if (b.width === 0 && b.height === 0) continue;
      inkLeft = Math.min(inkLeft, b.left); inkRight = Math.max(inkRight, b.right);
    }
    result.drawings.push({
      inkLeft, inkRight, inkWidth: inkRight - inkLeft, viewBoxWidth: svg.viewBox.baseVal.width * k,
      kind, width: box.width, height: box.height, left: box.left, right: box.right, scale: k,
      texts: texts.filter((t) => !t.extra).length, extraTexts: texts.filter((t) => t.extra).length,
      minLabelPx: Math.min(...texts.map((t) => t.fontPx), ...tspanSizes), minNamePx: Math.min(...texts.filter((t) => !t.extra).map((t) => t.fontPx)),
      overlaps, clipped, leaderInText, partNames, faces, setters, controlHidden, faceCount: faceEls.length,
      outlineMinPx: ol.length ? Math.min(...ol) : null, timberMinPx: timber.length ? Math.min(...timber) : null,
      symbols, symbolClash, patternTiles: [...svg.querySelectorAll('pattern')].map((p) => [p.id.replace(/^(?:hv|sp)-([a-z]+).*$/, '$1'), p.getAttribute('width'), p.getAttribute('height')]),
      labelColour: [...new Set([...svg.querySelectorAll('text')].map((t) => getComputedStyle(t).fill + '|' + getComputedStyle(t).stroke))],
    });
  }
  return result;
}

// ---- run inside the page, print media, the viewport as tall as the document: for every face of every house view the points
// inside it (at least EDGE px from the polygon's edges) where it is the topmost face and nothing but its own shading lies over it.
// The driver reads the printed greyscale rendering at these points.
function sampleFaces() {
  const EDGE = 3, NEIGHBOUR = 3, CAP = 1500;
  const out = [];
  for (const svg of document.querySelectorAll('.drawing svg.house-view')) {
    const faces = [];
    // lines (dimension, extension, leader, timber) and leader dots: a probe point stays CLEAR px away from each, whether or not the line's dash is on there
    const CLEAR = 3;
    const segs = [...svg.querySelectorAll('line')].filter((e) => !e.closest('pattern, defs, g.symbol')).map((e) => {
      const m = e.getScreenCTM();
      const p = (x, y) => [m.a * x + m.c * y + m.e, m.b * x + m.d * y + m.f];
      return [...p(+e.getAttribute('x1'), +e.getAttribute('y1')), ...p(+e.getAttribute('x2'), +e.getAttribute('y2'))];
    });
    const dots = [...svg.querySelectorAll('circle')].filter((e) => !e.closest('pattern, defs, g.symbol')).map((e) => {
      const m = e.getScreenCTM();
      return [m.a * +e.getAttribute('cx') + m.c * +e.getAttribute('cy') + m.e, m.b * +e.getAttribute('cx') + m.d * +e.getAttribute('cy') + m.f, +e.getAttribute('r') * m.a];
    });
    const nearLine = (x, y) => segs.some(([ax, ay, bx, by]) => {
      const dx = bx - ax, dy = by - ay;
      const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
      return Math.hypot(x - (ax + t * dx), y - (ay + t * dy)) < CLEAR;
    }) || dots.some(([cx, cy, r]) => Math.hypot(x - cx, y - cy) < r + CLEAR);
    for (const poly of svg.querySelectorAll('polygon[data-face]')) {
      const m = poly.getScreenCTM();
      const pts = [...poly.points].map((q) => [m.a * q.x + m.c * q.y + m.e, m.b * q.x + m.d * q.y + m.f]);
      const xs = pts.map((q) => q[0]), ys = pts.map((q) => q[1]);
      const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
      const step = Math.max(1.5, Math.sqrt(((x1 - x0) * (y1 - y0)) / 4000));
      const inside = (x, y) => { let c = false; for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
        if ((pts[i][1] > y) !== (pts[j][1] > y) && x < ((pts[j][0] - pts[i][0]) * (y - pts[i][1])) / (pts[j][1] - pts[i][1]) + pts[i][0]) c = !c; } return c; };
      const edge = (x, y) => { let best = Infinity; for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
        const [ax, ay] = pts[j], [bx, by] = pts[i], dx = bx - ax, dy = by - ay;
        const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
        best = Math.min(best, Math.hypot(x - (ax + t * dx), y - (ay + t * dy))); } return best; };
      const got = [];
      for (let y = y0 + step / 2; y < y1; y += step) for (let x = x0 + step / 2; x < x1; x += step) {
        if (!inside(x, y) || edge(x, y) < EDGE || nearLine(x, y)) continue;
        const topmost = (px, py) => {
          for (const e of document.elementsFromPoint(px, py)) {
            if (e === poly) return true;
            if (!(e.tagName === 'polygon' && e.classList.contains('sh'))) return false;       // only the face's own shading may lie over it
          }
          return false;
        };
        // the point and its four neighbours NEIGHBOUR px away are all this face (clear of another face's outline and of a label or line)
        const ok = topmost(x, y) && topmost(x - NEIGHBOUR, y) && topmost(x + NEIGHBOUR, y) && topmost(x, y - NEIGHBOUR) && topmost(x, y + NEIGHBOUR);
        if (ok) got.push([x, y]);
      }
      const stride = Math.max(1, Math.ceil(got.length / CAP));
      faces.push({ face: poly.getAttribute('data-face'), cls: poly.getAttribute('class'), n: got.length, pts: got.filter((_, i) => i % stride === 0) });
    }
    // the view's own words and where they sit: the driver finds the printed page and offset from these (they are in the PDF's text)
    const words = [];
    for (const e of svg.querySelectorAll('tspan, text')) {
      if (e.tagName === 'text' && e.querySelector('tspan')) continue;
      const w = e.textContent.trim().split(/\s+/)[0];
      if (w.length < 2) continue;
      const b = e.getBoundingClientRect();
      words.push({ w, l: b.left, t: b.top });
    }
    out.push({ faces, words });
  }
  return out;
}

(async () => {
  const browser = await chromium.launch();
  const report = [];
  fs.mkdirSync(shotsDir, { recursive: true });
  fs.mkdirSync(pdfDir, { recursive: true });
  for (const item of items) {
    const entry = { name: item.name, kind: item.kind, lang: item.lang };
    // ---- screen, 360 px wide
    let ctx = await browser.newContext({ viewport: { width: 360, height: 800 }, deviceScaleFactor: 1 });
    let page = await ctx.newPage();
    await page.setContent(item.html);
    entry.screen = await page.evaluate(measureDrawings);
    const block = await page.$('.drawing');
    const where = await block.boundingBox();     // the drawings run to the page's edges (the figures' negative margin), so clip the whole 360 px width
    await page.screenshot({ path: path.join(shotsDir, item.name + '.jpg'), type: 'jpeg', quality: 72, fullPage: true,
                            clip: { x: 0, y: where.y, width: 360, height: where.height } });
    await ctx.close();
    // ---- print media at the printable width of A4 (the DOM measurements), then the real PDF
    ctx = await browser.newContext({ viewport: { width: PRINT_W, height: 1000 }, deviceScaleFactor: 1 });
    page = await ctx.newPage();
    await page.setContent(item.html);
    await page.emulateMedia({ media: 'print' });
    entry.print = await page.evaluate(measureDrawings);
    entry.printPage = await page.evaluate(() => {
      const cs = (e) => getComputedStyle(e);
      const boxes = [...document.querySelectorAll('p.note, .flag, .top, .drawing .figs>div, .drawing svg')].map((e) => { const b = e.getBoundingClientRect(); return { sel: e.tagName + '.' + (e.getAttribute('class') || ''), left: b.left, right: b.right }; });
      const text = document.querySelector('.drawing svg text');
      return { sheetRight: document.querySelector('.sheet').getBoundingClientRect().right, boxes, scrollWidth: document.documentElement.scrollWidth,
               bodyBg: cs(document.body).backgroundColor, ink: cs(document.querySelector('.drawing .build-from')).color,
               dim: (document.querySelector('.drawing svg .dim') ? cs(document.querySelector('.drawing svg .dim')).stroke : 'rgb(0, 0, 0)'), svgText: cs(text).fill + '|' + cs(text).stroke,
               dashCount: document.querySelectorAll('.drawing svg .dash').length,
               dashed: [...document.querySelectorAll('.drawing svg .dash')].every((e) => cs(e).strokeDasharray !== 'none') };
    });
    const docHeight = await page.evaluate(() => Math.ceil(document.documentElement.scrollHeight));
    await page.setViewportSize({ width: PRINT_W, height: docHeight + 20 });        // so every face can be probed in place
    entry.printSamples = await page.evaluate(sampleFaces);
    await page.setViewportSize({ width: PRINT_W, height: 1000 });
    const pdf = path.join(pdfDir, item.name + '.pdf');
    await page.pdf({ path: pdf, format: 'A4', margin: { top: '1cm', bottom: '1cm', left: '1cm', right: '1cm' } });
    entry.pdf = pdf;
    await ctx.close();
    report.push(entry);
  }
  await browser.close();
  fs.writeFileSync(outFile, JSON.stringify(report));
})();
