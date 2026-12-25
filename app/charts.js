"use strict";
/* Small charts for the control room, drawn as SVG and canvas. Nothing is fetched from outside,
   and every mark stands for a number the system recorded. */

const SERIES = ["#338ced", "#e76624", "#00a888"];  // checked for colour blindness, always in this order

const svg = (tag, attrs, ...children) => {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attrs || {})) node.setAttribute(name, value);
  node.append(...children.flat().filter(c => c !== null && c !== undefined));
  return node;
};

function tip(event, text) {
  let box = $("tip");
  if (!box) document.body.append(box = el("div", { id: "tip", className: "tip" }));
  box.textContent = text;
  box.hidden = !text;
  if (!text) return;
  box.style.left = Math.min(event.clientX + 12, innerWidth - box.offsetWidth - 8) + "px";
  box.style.top = event.clientY + 14 + "px";
}
const hover = (node, text) => {
  node.addEventListener("pointermove", event => tip(event, text));
  node.addEventListener("pointerleave", () => tip(null, ""));
  return node;
};

const legendRow = items => el("div", { className: "legendrow" }, items.map(item => {
  const swatch = el("i", {});
  swatch.style.background = item.colour;
  return el("span", {}, swatch, item.name);
}));

/* A whole number at the top of an axis that splits into two clean steps. */
const ceiling = value => {
  if (value <= 2) return 2;
  const unit = Math.pow(10, Math.floor(Math.log10(value)));
  return [1, 2, 4, 6, 8, 10].map(m => m * unit).find(top => top >= value);
};

/* series: [{name, colour, points: [[x, y or null]]}]. xText turns an x into words. */
function lineChart(node, { series, xText, height = 130, area = false, empty = "Nothing recorded yet." }) {
  const width = Math.max(node.clientWidth || 280, 180), left = 28, right = 6, top = 8, bottom = 18;
  const points = series.flatMap(s => s.points).filter(p => p[1] !== null);
  const box = svg("svg", { viewBox: `0 0 ${width} ${height}`, role: "img" });
  const wrap = el("div", { className: "chart" });
  if (series.length > 1) wrap.append(legendRow(series));
  wrap.append(box);
  node.replaceChildren(wrap);
  if (!points.length) return box.append(svg("text", { x: width / 2, y: height / 2, "text-anchor": "middle", class: "none" }, empty));

  const xs = points.map(p => p[0]), low = Math.min(...xs), high = Math.max(...xs);
  const max = ceiling(Math.max(...points.map(p => p[1])));
  const X = x => left + (high === low ? 0.5 : (x - low) / (high - low)) * (width - left - right);
  const Y = y => top + (1 - y / max) * (height - top - bottom);
  for (const v of [0, max / 2, max]) box.append(
    svg("line", { x1: left, x2: width - right, y1: Y(v), y2: Y(v), class: "grid" }),
    svg("text", { x: left - 5, y: Y(v) + 4, "text-anchor": "end" }, String(v)));
  box.append(svg("text", { x: left, y: height - 4 }, xText(low)),
    svg("text", { x: width - right, y: height - 4, "text-anchor": "end" }, xText(high)));

  for (const s of series) {
    const runs = [[]];
    for (const p of s.points) if (p[1] === null) runs.push([]); else runs[runs.length - 1].push(p);
    for (const run of runs.filter(r => r.length)) {
      const path = run.map((p, i) => (i ? "L" : "M") + X(p[0]).toFixed(1) + " " + Y(p[1]).toFixed(1)).join("");
      if (area) box.append(svg("path", { d: path + `L${X(run[run.length - 1][0])} ${Y(0)}L${X(run[0][0])} ${Y(0)}Z`, fill: s.colour, opacity: 0.12 }));
      box.append(svg("path", { d: path, fill: "none", stroke: s.colour, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }));
      if (run.length === 1) box.append(svg("circle", { cx: X(run[0][0]), cy: Y(run[0][1]), r: 4, fill: s.colour }));
    }
  }
  const cross = svg("line", { y1: top, y2: height - bottom, class: "cross", visibility: "hidden" });
  box.append(cross);
  box.addEventListener("pointermove", event => {
    const at = (event.clientX - box.getBoundingClientRect().left) * width / box.getBoundingClientRect().width;
    const x = [...new Set(xs)].sort((a, b) => Math.abs(X(a) - at) - Math.abs(X(b) - at))[0];
    cross.setAttribute("x1", X(x)); cross.setAttribute("x2", X(x)); cross.setAttribute("visibility", "visible");
    tip(event, [xText(x), ...series.map(s => {
      const found = s.points.find(p => p[0] === x);
      return s.name + ": " + (found && found[1] !== null ? found[1] : "none");
    })].join("\n"));
  });
  box.addEventListener("pointerleave", () => { cross.setAttribute("visibility", "hidden"); tip(null, ""); });
}

/* bars: [{label, value, colour, title}] */
function barChart(node, { bars, legend, height = 130, empty = "Nothing recorded yet." }) {
  const width = Math.max(node.clientWidth || 320, 180), left = 28, top = 14, bottom = 18;
  const box = svg("svg", { viewBox: `0 0 ${width} ${height}`, role: "img" });
  const wrap = el("div", { className: "chart" });
  if (legend) wrap.append(legendRow(legend));
  wrap.append(box);
  node.replaceChildren(wrap);
  if (!bars.length) return box.append(svg("text", { x: width / 2, y: height / 2, "text-anchor": "middle", class: "none" }, empty));
  const max = ceiling(Math.max(...bars.map(b => b.value)));
  const Y = v => top + (1 - v / max) * (height - top - bottom);
  for (const v of [0, max / 2, max]) box.append(
    svg("line", { x1: left, x2: width, y1: Y(v), y2: Y(v), class: "grid" }),
    svg("text", { x: left - 5, y: Y(v) + 4, "text-anchor": "end" }, String(v)));
  const slot = (width - left) / Math.max(bars.length, 8), wide = Math.min(24, slot - 4);
  bars.forEach((bar, i) => {
    const x = left + i * slot + (slot - wide) / 2, y = Y(bar.value), base = Y(0), r = Math.min(4, (base - y) / 2);
    const mark = svg("path", { fill: bar.colour,
      d: `M${x} ${base}V${y + r}Q${x} ${y} ${x + r} ${y}H${x + wide - r}Q${x + wide} ${y} ${x + wide} ${y + r}V${base}Z` });
    box.append(hover(mark, bar.title), svg("text", { x: x + wide / 2, y: height - 4, "text-anchor": "middle" }, bar.label));
    if (wide >= 18) box.append(svg("text", { x: x + wide / 2, y: y - 4, "text-anchor": "middle" }, String(bar.value)));
  });
}

/* parts: [{name, value, colour}]. The ring, and beside it the same numbers as a table. */
function donut(node, parts) {
  const total = parts.reduce((sum, p) => sum + p.value, 0), size = 108, r = 42, round = 2 * Math.PI * r;
  const box = svg("svg", { viewBox: `0 0 ${size} ${size}`, role: "img" },
    svg("circle", { cx: 54, cy: 54, r, fill: "none", stroke: "#1c2c33", "stroke-width": 15 }));
  let done = 0;
  for (const part of parts.filter(p => p.value)) {
    const length = part.value / total * round;
    box.append(hover(svg("circle", { cx: 54, cy: 54, r, fill: "none", stroke: part.colour, "stroke-width": 15,
      "stroke-dasharray": `${Math.max(length - 2, 1)} ${round}`, "stroke-dashoffset": -done, transform: "rotate(-90 54 54)" }),
      `${part.name}: ${part.value} (${Math.round(part.value / total * 100)}%)`));
    done += length;
  }
  const centre = svg("text", { x: 54, y: 59, "text-anchor": "middle" }, String(total));
  centre.setAttribute("style", "font-size:19px;fill:#e7f0f2");
  box.append(centre);
  node.replaceChildren(el("div", { className: "chart" }, box), el("table", {}, el("tbody", {}, parts.map(part => {
    const swatch = el("i", {});
    swatch.style.cssText = "display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:6px;background:" + part.colour;
    return el("tr", {}, el("td", {}, swatch, part.name),
      el("td", { className: "num", textContent: total ? Math.round(part.value / total * 100) + "%" : "–" }));
  }))));
}

/* The last camera picture, dimmed, as the ground for what follows. Returns the context. */
function ground(canvas, picture) {
  const width = canvas.clientWidth || 280;
  const shape = picture.naturalWidth ? picture.naturalHeight / picture.naturalWidth : 9 / 16;
  canvas.width = width; canvas.height = Math.round(width * shape);
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#04080a"; ctx.fillRect(0, 0, canvas.width, canvas.height);
  if (picture.naturalWidth) {
    ctx.globalAlpha = 0.32; ctx.drawImage(picture, 0, 0, canvas.width, canvas.height); ctx.globalAlpha = 1;
  }
  return ctx;
}

/* grid: rows of counts. One hue: faint where things rarely were, bright where they often were. */
function heatmap(canvas, picture, grid) {
  const ctx = ground(canvas, picture);
  const most = Math.max(1, ...grid.map(row => Math.max(...row)));
  const wide = canvas.width / grid[0].length, high = canvas.height / grid.length;
  ctx.globalCompositeOperation = "lighter";
  grid.forEach((row, y) => row.forEach((n, x) => {
    if (!n) return;
    const share = Math.pow(n / most, 0.45), cx = (x + 0.5) * wide, cy = (y + 0.5) * high, reach = wide * 2.2;
    const glow = ctx.createRadialGradient(cx, cy, 0, cx, cy, reach);
    glow.addColorStop(0, `rgba(${Math.round(150 + 105 * share)},${Math.round(60 + 150 * share)},36,${0.18 + share * 0.5})`);
    glow.addColorStop(1, "rgba(150,60,36,0)");
    ctx.fillStyle = glow; ctx.fillRect(cx - reach, cy - reach, reach * 2, reach * 2);
  }));
  ctx.globalCompositeOperation = "source-over";
}

/* counts: how many things passed through each part of the picture, row by row. */
function zoneMap(canvas, picture, counts, across = 4) {
  const ctx = ground(canvas, picture);
  const down = counts.length / across, wide = canvas.width / across, high = canvas.height / down;
  const busiest = counts.map((n, i) => [n, i]).filter(z => z[0]).sort((a, b) => b[0] - a[0]).slice(0, 2);
  ctx.strokeStyle = "rgba(125,243,228,0.22)";
  for (let i = 0; i < counts.length; i++) ctx.strokeRect(i % across * wide, Math.floor(i / across) * high, wide, high);
  ctx.font = "600 12px 'Segoe UI', sans-serif"; ctx.textAlign = "center";
  busiest.forEach(([n, i], rank) => {
    const x = i % across * wide, y = Math.floor(i / across) * high;
    ctx.fillStyle = "rgba(231,102,36,0.28)"; ctx.fillRect(x, y, wide, high);
    ctx.strokeStyle = "#e76624"; ctx.lineWidth = 2; ctx.strokeRect(x + 1, y + 1, wide - 2, high - 2); ctx.lineWidth = 1;
    ctx.fillStyle = "rgba(5,10,13,0.85)"; ctx.fillRect(x + wide / 2 - 30, y + high / 2 - 10, 60, 20);
    ctx.fillStyle = "#e7f0f2"; ctx.fillText("AB"[rank] + ": " + n, x + wide / 2, y + high / 2 + 4);
  });
}
