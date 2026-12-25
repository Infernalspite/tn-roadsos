"use strict";
/* A raised dot-matrix map of Tamil Nadu on a canvas. No map tiles, so it works with no internet.

   Each dot is a small column. Its colour and height both carry data:
     "cover"   colour: distance to a medical college or district hospital. Height: hospitals nearby.
     "heat"    the same, dimmed, with the ground around each open accident lit red.
     "density" colour and height: how many recorded accidents are around that spot. */

const shield = colour => '<path fill="' + colour + '" d="M12 2l8 3v6c0 5-3.400 9-8 11-4.600-2-8-6-8-11V5z"/><path fill="#0a1115" d="M10.600 7h2.800v3.600H17v2.800h-3.600V17h-2.800v-3.600H7v-2.800h3.600z"/>';
/* Hospital colours: red medical college or district, blue any other, green checked by phone. */
const HOSPITAL = { major: "#ff6b6f", other: "#6aa8ff", checked: "#a5e65f" };
const ICONS = {
  hospital: shield(HOSPITAL.other),
  hospital_major: shield(HOSPITAL.major),
  hospital_checked: shield(HOSPITAL.checked),
  police: '<path fill="#9887ef" d="M12 2l8 3v6c0 5-3.400 9-8 11-4.600-2-8-6-8-11V5z"/><path fill="#1c1030" d="M12 7l1.500 3.200 3.500.4-2.600 2.400.7 3.500-3.100-1.800-3.100 1.800.7-3.500L7 10.600l3.500-.4z"/>',
  fire: '<circle cx="12" cy="12" r="10" fill="#ffd84d"/><path fill="#3a2a00" d="M12.500 5c1 3 4.500 4.500 4.500 8.500a5 5 0 01-10 0c0-2 1-3.300 2.200-4.300.1 1.400.8 2.200 1.700 2.500C10.300 9 11 6.800 12.500 5z"/>',
  camera: '<circle cx="12" cy="12" r="10" fill="#1d3037"/><path fill="#e7f0f2" d="M6 9h8v6H6zm9 2l4-2v6l-4-2z"/>',
  hotspot: '<circle cx="12" cy="12" r="9" fill="rgba(239,90,100,.35)" stroke="#ef5a64" stroke-width="2"/><circle cx="12" cy="12" r="3" fill="#ef5a64"/>',
  ambulance: '<circle cx="12" cy="12" r="10" fill="#f2a33c"/><path fill="#2a1a04" d="M10.500 6.500h3v4h4v3h-4v4h-3v-4h-4v-3h4z"/>',
  puncture: '<circle cx="12" cy="12" r="8" fill="none" stroke="#f2a33c" stroke-width="4"/><circle cx="12" cy="12" r="2" fill="#f2a33c"/>',
  repair: '<path fill="#f2a33c" d="M21 6.500a5.500 5.500 0 01-7.300 5.200l-7.400 8.600-3-3 8.600-7.400A5.500 5.500 0 0118.500 3L15 6.500 17.500 9 21 5.500z"/>',
  showroom: '<path fill="#c9bcf7" d="M3 9l2-5h14l2 5v2h-1v9H4v-9H3zm5 4v5h8v-5z"/>',
  accident: '<path fill="#ef5a64" d="M12 2l11 19H1z"/><path fill="#2a0607" d="M11 9h2v6h-2zm0 7.500h2v2h-2z"/>',
  closed: '<circle cx="12" cy="12" r="9" fill="#5f747b"/><path stroke="#0a1115" stroke-width="2.500" fill="none" d="M7 7l10 10M17 7L7 17"/>',
  you: '<circle cx="12" cy="12" r="9" fill="#e7f0f2"/><circle cx="12" cy="12" r="4" fill="#ef5a64"/>'
};
/* What stands inside a marker: drawn in the marker's own colour. */
const GLYPHS = {
  accident: "M12 3l10 17H2zM11 9v6h2V9zm0 7.5v2h2v-2z",
  hospital: "M9.5 4h5v5.5H20v5h-5.5V20h-5v-5.5H4v-5h5.5z",
  police: "M12 3l7 3v5c0 4.500-3 8-7 10-4-2-7-5.500-7-10V6zm0 4l-1.300 2.700-3 .4 2.200 2.100-.5 3 2.6-1.400 2.6 1.400-.5-3 2.200-2.100-3-.4z",
  fire: "M12.500 2c1.2 4 6 5.500 6 11a6.500 6.500 0 01-13 0c0-2.500 1.300-4.300 3-5.500.1 1.800 1 2.800 2.2 3.200C9.800 7.500 10.800 4.500 12.500 2z",
  camera: "M3 7h11v10H3zm12.500 3.500L21 7.500v9l-5.500-3z",
  ambulance: "M2 7h12v10H2zm13 3h4l3 3v4h-7zM6 9v2H4v2h2v2h2v-2h2v-2H8V9z"
};
const marker = glyph => '<svg viewBox="0 0 46 58" aria-hidden="true"><path fill="currentColor" d="M23 57S4 35 4 21a19 19 0 0138 0c0 14-19 36-19 36z"/>' +
  '<circle cx="23" cy="21" r="14" fill="#0a1115"/><path fill="currentColor" fill-rule="evenodd" transform="translate(12.200 10.200) scale(.9)" d="' + glyph + '"/></svg>';

const CITIES = new Set(["Chennai", "Coimbatore", "Madurai", "Tiruchirappalli", "Salem", "Tirunelveli",
  "Vellore", "Erode", "Thoothukudi", "Thanjavur", "Dindigul", "Nagercoil", "Cuddalore", "Hosur"]);
const COS = Math.cos(11 * Math.PI / 180);
const TILT = 0.82;    // the ground is seen at an angle
const CELL = 0.25;    // degrees, for finding the nearest centre quickly
const BLOCK = 0.1;    // degrees, for counting what is around a spot
const STEP = 6;       // pixels between columns
const NEAR = ["#7df3e4", "#35c9c8", "#2b8893", "#a0815a", "#b8574b"];
const COUNT = ["#223741", "#7a3c46", "#c04a55", "#ff7078"];

class DotMap {
  constructor(root, onPick) {
    this.root = root;
    this.dots = el("canvas", {});
    this.lines = el("canvas", {});
    this.layer = el("div", { className: "pins" });
    root.append(this.dots, this.lines, this.layer);
    this.outline = []; this.roads = []; this.towns = []; this.marks = []; this.paths = [];
    this.centres = new Map(); this.cover = new Map(); this.mode = "cover";
    this.blocks = new Map(); this.full = 1;
    this.view = { lat: 10.7, lon: 78.35, scale: 0 };
    this.onPick = onPick;
    this._events();
    new ResizeObserver(() => this.draw()).observe(root);
  }

  get width() { return this.root.clientWidth; }
  get height() { return this.root.clientHeight; }
  // On a narrow screen the buttons along the bottom take a strip of the map.
  _low() { return this.width < 600 ? 50 : 0; }
  _whole() { return Math.min((this.height - this._low()) / (5.8 * TILT), this.width / (4.5 * COS)); }
  _all() {
    const scale = this._whole() * (this._low() ? 0.86 : 0.92);  // a phone keeps room for the map credit
    return { lat: 10.75 - this._low() / 6 / (scale * TILT), lon: 78.35, scale };
  }

  xy(lat, lon) {
    return [this.width / 2 + (lon - this.view.lon) * COS * this.view.scale,
      this.height / 2 - (lat - this.view.lat) * this.view.scale * TILT];
  }

  latlon(x, y) {
    return { lat: this.view.lat - (y - this.height / 2) / (this.view.scale * TILT),
      lon: this.view.lon + (x - this.width / 2) / this.view.scale / COS };
  }

  setShapes(outline, roads, towns) {
    this.outline = outline; this.roads = roads;
    this.towns = [...towns].sort((a, b) => CITIES.has(b.name) - CITIES.has(a.name));
    this.draw();
  }

  /* What makes the columns stand up: usually every hospital on the map. */
  setHeights(points) {
    const cells = new Map();
    for (const p of points) {
      const key = Math.floor(p.lat / BLOCK) + ":" + Math.floor(p.lon / BLOCK);
      cells.set(key, (cells.get(key) || 0) + 1);
    }
    const counts = [...cells.values()].sort((a, b) => a - b);
    this.blocks = cells;
    this.full = Math.max(1, (counts[Math.floor(counts.length * 0.96)] || 1) * 3);
    this.draw();
  }

  /* mode "cover": distance to a major hospital. "heat": the same, lit around accidents.
     "density": the points are recorded accidents. */
  setCentres(points, mode, cover) {
    const index = list => {
      const cells = new Map();
      for (const p of list) {
        const key = Math.floor(p.lat / CELL) + ":" + Math.floor(p.lon / CELL);
        if (!cells.has(key)) cells.set(key, []);
        cells.get(key).push(p);
      }
      return cells;
    };
    this.centres = index(points); this.mode = mode;
    this.cover = cover ? index(cover) : this.centres;
    this.draw();
  }

  _around(lat, lon) {
    const row = Math.floor(lat / BLOCK), col = Math.floor(lon / BLOCK);
    let total = 0;
    for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) total += this.blocks.get((row + i) + ":" + (col + j)) || 0;
    return total;
  }

  _distance(cells, lat, lon) {
    const row = Math.floor(lat / CELL), col = Math.floor(lon / CELL);
    let best = 99;
    for (let ring = 0; ring <= 2; ring++) {
      if (ring && best < (ring - 1) * CELL * 108) break;
      for (let i = -ring; i <= ring; i++) for (let j = -ring; j <= ring; j++) {
        if (Math.max(Math.abs(i), Math.abs(j)) !== ring) continue;
        for (const p of cells.get((row + i) + ":" + (col + j)) || []) {
          const d = Math.hypot((p.lat - lat) * 110.6, (p.lon - lon) * 108.9);
          if (d < best) best = d;
        }
      }
    }
    return best;
  }

  /* [colour, height from 0 to 1, opacity] of the column at a spot. */
  _column(lat, lon) {
    const pixel = 110.6 / this.view.scale;  // km
    if (this.mode === "density") {
      const reach = Math.max(4, 20 * pixel);  // wide enough to be seen from the whole state
      let n = 0;
      const row = Math.floor(lat / CELL), col = Math.floor(lon / CELL);
      for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++)
        for (const p of this.centres.get((row + i) + ":" + (col + j)) || [])
          if (Math.hypot((p.lat - lat) * 110.6, (p.lon - lon) * 108.9) < reach) n++;
      return [COUNT[n === 0 ? 0 : n === 1 ? 1 : n < 4 ? 2 : 3], n ? Math.min(0.35 + n * 0.16, 1) : 0, n ? 1 : 0.75];
    }
    const far = this._distance(this.cover, lat, lon);
    const colour = NEAR[far < 4 ? 0 : far < 10 ? 1 : far < 18 ? 2 : far < 25 ? 3 : 4];
    const tall = Math.pow(Math.min(this._around(lat, lon) / this.full, 1), 0.6);
    if (this.mode !== "heat") return [colour, tall, 1];
    const d = this._distance(this.centres, lat, lon);
    if (d < Math.max(0.6, 16 * pixel)) return ["#ef5a64", Math.max(tall, 0.75), 1];
    if (d < Math.max(1.6, 36 * pixel)) return ["#f2a33c", Math.max(tall, 0.4), 0.95];
    return [colour, tall * 0.8, 0.55];
  }

  draw() {
    if (this.pending) return;
    this.pending = requestAnimationFrame(() => { this.pending = 0; this._paint(); });
  }

  /* The curve of the earth behind the state, and lines of latitude and longitude. */
  _globe(ctx, w, h) {
    const radius = Math.max(w, h) * 0.92, cx = w / 2, cy = h * 0.12 + radius;
    const sphere = ctx.createRadialGradient(cx, cy, radius * 0.55, cx, cy, radius * 1.06);
    sphere.addColorStop(0, "rgba(10,24,30,0.9)");
    sphere.addColorStop(0.88, "rgba(15,44,52,0.85)");
    sphere.addColorStop(0.94, "rgba(53,201,200,0.34)");
    sphere.addColorStop(1, "rgba(53,201,200,0)");
    ctx.fillStyle = sphere;
    ctx.beginPath(); ctx.arc(cx, cy, radius * 1.06, 0, 7); ctx.fill();

    const top = this.latlon(0, 0), bottom = this.latlon(w, h);
    const gap = this.view.scale > 900 ? 0.1 : this.view.scale > 300 ? 0.5 : 1;
    ctx.strokeStyle = "rgba(125,243,228,0.07)"; ctx.lineWidth = 1; ctx.beginPath();
    for (let lat = Math.ceil(bottom.lat / gap) * gap; lat <= top.lat; lat += gap) {
      const y = this.xy(lat, 0)[1]; ctx.moveTo(0, y); ctx.lineTo(w, y);
    }
    for (let lon = Math.ceil(top.lon / gap) * gap; lon <= bottom.lon; lon += gap) {
      const x = this.xy(0, lon)[0]; ctx.moveTo(x, 0); ctx.lineTo(x, h);
    }
    ctx.stroke();
  }

  _trace(ctx, drop) {
    ctx.beginPath();
    for (const ring of this.outline) {
      ring.forEach(([lon, lat], n) => {
        const [x, y] = this.xy(lat, lon);
        ctx[n ? "lineTo" : "moveTo"](x, y + drop);
      });
    }
  }

  /* The state as a slab with a lit edge. */
  _slab(ctx) {
    ctx.save();
    ctx.lineJoin = "round";
    for (let drop = 12; drop > 0; drop -= 3) {
      this._trace(ctx, drop);
      ctx.strokeStyle = "rgba(53,201,200," + (0.22 - drop * 0.014).toFixed(3) + ")";
      ctx.lineWidth = 1.2; ctx.stroke();
    }
    this._trace(ctx, 0);
    ctx.fillStyle = "rgba(9,26,32,0.88)"; ctx.fill("evenodd");
    ctx.shadowColor = "rgba(53,201,200,0.95)"; ctx.shadowBlur = 14;
    ctx.strokeStyle = "rgba(160,250,240,0.75)"; ctx.lineWidth = 1.3; ctx.stroke();
    ctx.restore();
  }

  _roads(ctx, w, h, alpha) {
    ctx.strokeStyle = "rgba(190,240,240," + alpha + ")";
    ctx.lineWidth = this.view.scale > 600 ? 1.6 : 0.6;
    ctx.beginPath();
    for (const road of this.roads) {
      let pen = false;
      for (const [lon, lat] of road) {
        const [x, y] = this.xy(lat, lon);
        if (x < -40 || y < -40 || x > w + 40 || y > h + 40) { pen = false; continue; }
        if (pen) ctx.lineTo(x, y); else ctx.moveTo(x, y);
        pen = true;
      }
    }
    ctx.stroke();
  }

  _paint() {
    const w = this.width, h = this.height, ratio = window.devicePixelRatio || 1;
    if (!w || !h) return;
    if (!this.view.scale) this.view = this._all();
    for (const c of [this.dots, this.lines]) { c.width = w * ratio; c.height = h * ratio; }
    const ctx = this.dots.getContext("2d");
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    this._globe(ctx, w, h);
    this._slab(ctx);

    const zoomed = this.view.scale / this._whole();
    // Close up, the columns sit lower so that the roads can be read.
    const lift = zoomed < 2.5 ? 1 : zoomed < 7 ? 0.55 : 0.28;
    const fade = zoomed < 2.5 ? 1 : zoomed < 7 ? 0.62 : 0.34;  // and dimmer, so pins stand out
    if (zoomed < 2.5) this._roads(ctx, w, h, 0.16);

    const start = v => ((v % STEP) + STEP) % STEP;
    const origin = this.xy(0, 0);
    for (let y = start(origin[1]); y < h + 24; y += STEP) {  // far rows first, near rows over them
      const lat = this.latlon(0, y).lat, crossings = [];
      for (const ring of this.outline) {
        for (let i = 1; i < ring.length; i++) {
          const [x1, y1] = ring[i - 1], [x2, y2] = ring[i];
          if ((y1 > lat) !== (y2 > lat)) crossings.push(this.xy(lat, x1 + (lat - y1) / (y2 - y1) * (x2 - x1))[0]);
        }
      }
      crossings.sort((a, b) => a - b);
      let passed = 0;
      for (let x = start(origin[0]); x < w; x += STEP) {
        while (passed < crossings.length && crossings[passed] < x) passed++;
        if (passed % 2 === 0) continue;
        const at = this.latlon(x, y);
        const [colour, tall, alpha] = this._column(at.lat, at.lon);
        const rise = (1 + tall * (this.mode === "density" ? 34 : 20)) * lift;
        ctx.fillStyle = colour;
        ctx.globalAlpha = alpha * 0.34 * fade;
        ctx.fillRect(x - 1.5, y - rise, 3, rise);
        ctx.globalAlpha = alpha * (0.62 + tall * 0.38) * fade;
        ctx.fillRect(x - 1.8, y - rise - 1.6, 3.6, 2.8);
      }
    }
    ctx.globalAlpha = 1;
    if (zoomed >= 2.5) this._roads(ctx, w, h, 0.4);

    const taken = [];
    ctx.font = "12px 'Segoe UI', sans-serif";
    ctx.textAlign = "center";
    for (const town of this.towns) {
      if (zoomed < 3 && !CITIES.has(town.name)) continue;
      const [x, y] = this.xy(town.lat, town.lon);
      if (x < 0 || y < 0 || x > w || y > h) continue;
      const half = ctx.measureText(town.name).width / 2 + 6;
      if (taken.some(t => Math.abs(t.x - x) < t.half + half && Math.abs(t.y - y) < 17)) continue;
      taken.push({ x, y, half });
      ctx.fillStyle = "rgba(6,12,16,0.74)";
      ctx.fillRect(x - half, y - 9, half * 2, 16);
      ctx.fillStyle = "#d5e8ea";
      ctx.fillText(town.name, x, y + 3);
    }
    this._overlay();
  }

  setMarks(marks) { this.marks = marks; this._overlay(); }
  setPaths(paths) { this.paths = paths; this._overlay(); }

  _overlay() {
    if (!this.view.scale) return;
    const ctx = this.lines.getContext("2d"), ratio = window.devicePixelRatio || 1;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, this.width, this.height);
    for (const path of this.paths) {
      ctx.strokeStyle = path.colour; ctx.lineWidth = path.wide || 3;
      ctx.shadowColor = path.colour; ctx.shadowBlur = 8;
      ctx.setLineDash(path.dash || []);
      ctx.beginPath();
      // A road route is a list of [lon, lat]; without one, a straight line.
      const line = path.line || [[path.from.lon, path.from.lat], [path.to.lon, path.to.lat]];
      line.forEach(([lon, lat], n) => ctx[n ? "lineTo" : "moveTo"](...this.xy(lat, lon)));
      ctx.stroke();
    }
    // Pins that would sit on one another are left out; the ones that matter go on top.
    const rank = m => m.drop || m.kind === "you" || m.kind === "accident" || /picked|big|named/.test(m.cls || "") ? 0 : 1;
    const placed = [];
    const shown = [...this.marks].sort((a, b) => rank(a) - rank(b)).filter(m => {
      const [x, y] = this.xy(m.lat, m.lon);
      if (x < -30 || y < -30 || x > this.width + 30 || y > this.height + 60) return false;
      const room = /small/.test(m.cls || "") ? 8 : 28;
      if (rank(m) && placed.some(p => Math.hypot(p[0] - x, p[1] - y) < room)) return false;
      placed.push([x, y]);
      return true;
    });
    this.layer.replaceChildren(...shown.reverse().map(m => {
      const [x, y] = this.xy(m.lat, m.lon);
      const pin = el("button", { className: "pin " + (m.drop ? "drop " + m.drop + " " : "") + (m.cls || ""), type: "button" });
      pin.style.left = x + "px"; pin.style.top = y + "px";
      pin.setAttribute("aria-label", m.label || m.kind);
      const glyph = GLYPHS[m.kind.startsWith("hospital") ? "hospital" : m.kind];
      pin.innerHTML = m.drop && glyph ? marker(glyph) : '<svg viewBox="0 0 24 24" aria-hidden="true">' + ICONS[m.kind] + "</svg>";
      if (m.label) pin.append(el("span", { className: "tag", textContent: m.label }));
      if (m.onClick) pin.onclick = event => { event.stopPropagation(); m.onClick(); };
      return pin;
    }));
  }

  /* Show every point. closest is the most it will zoom in: 5000 shows a few kilometres.
     covered is how many pixels on the left are hidden under a panel. */
  fit(points, pad = 70, closest = 5000, covered = 0) {
    if (!points.length || !this.width) return;
    const lats = points.map(p => p.lat), lons = points.map(p => p.lon);
    const south = Math.min(...lats), north = Math.max(...lats), west = Math.min(...lons), east = Math.max(...lons);
    this.view.lat = (south + north) / 2; this.view.lon = (west + east) / 2;
    this.view.scale = Math.max(this._whole() * 0.6, Math.min((this.width - covered - 2 * pad) / Math.max((east - west) * COS, 0.02),
      (this.height - 2 * pad) / Math.max((north - south) * TILT, 0.02), closest));
    this.view.lon -= covered / 2 / this.view.scale / COS;
    this.draw();
  }

  whole() { this.view = this._all(); this.draw(); }

  zoom(factor, x = this.width / 2, y = this.height / 2) {
    const before = this.latlon(x, y);
    this.view.scale = Math.min(12000, Math.max(this._whole() * 0.6, this.view.scale * factor));
    const after = this.latlon(x, y);
    this.view.lat += before.lat - after.lat; this.view.lon += before.lon - after.lon;
    this.draw();
  }

  _events() {
    let drag = null;
    const move = (dx, dy) => {
      for (const node of [this.dots, this.lines, this.layer]) node.style.transform = dx || dy ? `translate(${dx}px,${dy}px)` : "";
    };
    this.root.addEventListener("pointerdown", e => {
      if (e.target.closest(".pin")) return;
      drag = { x: e.clientX, y: e.clientY, moved: false };
      this.root.setPointerCapture(e.pointerId);
    });
    this.root.addEventListener("pointermove", e => {
      if (!drag) return;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (Math.hypot(dx, dy) > 5) drag.moved = true;
      if (drag.moved) { this.root.classList.add("dragging"); move(dx, dy); }
    });
    this.root.addEventListener("pointerup", e => {
      if (!drag) return;
      const done = drag; drag = null;
      this.root.classList.remove("dragging");
      move(0, 0);
      if (done.moved) {
        this.view.lon -= (e.clientX - done.x) / this.view.scale / COS;
        this.view.lat += (e.clientY - done.y) / (this.view.scale * TILT);
        this._paint();
      } else if (this.onPick) {
        const box = this.root.getBoundingClientRect();
        this.onPick(this.latlon(e.clientX - box.left, e.clientY - box.top));
      }
    });
    this.root.addEventListener("pointercancel", () => { drag = null; move(0, 0); });
    this.root.addEventListener("wheel", e => {
      e.preventDefault();
      const box = this.root.getBoundingClientRect();
      this.zoom(e.deltaY < 0 ? 1.25 : 0.8, e.clientX - box.left, e.clientY - box.top);
    }, { passive: false });
  }
}
