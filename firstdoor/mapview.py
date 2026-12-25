"""The wrong-door map.

Each grid point takes its nearest listed hospital, whatever that hospital can do:
green if it is confirmed for a head injury, red if it is not, grey if it was never
phoned or the check has expired.
"""
import json
import math
from html import escape

from firstdoor import engine

PERIODS = (("day", "Day"), ("night", "Night"))
POOLS = (("any", "nearest hospital of any kind"),
         ("designated", "nearest PM RAHAT designated hospital"))
STATES = (("red", "Not confirmed for head injury"),
          ("grey", "Not checked, or check expired"),
          ("green", "Confirmed for head injury"))
# Okabe-Ito vermillion and green; each state also has its own texture.
COLOURS = {"red": "#d55e00", "green": "#009e73", "grey": "#cfcfcf"}


def _state(h, period, cfg):
    if engine.is_stale(h, cfg):
        return "grey"
    return "green" if engine.has_head(h, period, cfg) else "red"


def analyse(grid, hospitals, table, cfg):
    """pool -> period -> one state per grid point, or None when the pool is empty."""
    pools = {"any": hospitals,
             "designated": [h for h in hospitals if h.pmrahat_designated == "yes"]}
    result = {}
    for pool, members in pools.items():
        result[pool] = {}
        nearest = [min(members, key=lambda h: (table.minutes(pid, h.id), h.id))
                   for pid, _, _ in grid] if members else None
        for period, _ in PERIODS:
            result[pool][period] = (None if nearest is None
                                    else [_state(h, period, cfg) for h in nearest])
    return result


def shares(states):
    """state -> (count, percent)."""
    total = len(states)
    return {name: (states.count(name), round(states.count(name) * 100 / total) if total else 0)
            for name, _ in STATES}


def _sentence(states):
    s = shares(states)
    return (f"not confirmed {s['red'][1]}%, not checked {s['grey'][1]}%, "
            f"confirmed {s['green'][1]}%")


def summary(result, synthetic):
    lines = ["# Wrong-door map: share of grid points", ""]
    if synthetic:
        lines += ["**SYNTHETIC data. These numbers are invented and are not findings.**", ""]
    lines += ["| Which hospital | When | Not confirmed | Not checked | Confirmed |",
              "| --- | --- | --- | --- | --- |"]
    for pool, title in POOLS:
        for period, label in PERIODS:
            states = result[pool][period]
            if states is None:
                lines.append(f"| {title} | {label} | none recorded | - | - |")
                continue
            s = shares(states)
            cells = " | ".join(f"{s[k][1]}% ({s[k][0]}/{len(states)})"
                               for k, _ in STATES)
            lines.append(f"| {title} | {label} | {cells} |")
    return "\n".join(lines) + "\n"


def _letter(index):
    text = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        text = chr(65 + rest) + text
    return text


def letters(hospitals):
    """id -> map label, in a stable order."""
    ordered = sorted(hospitals, key=lambda h: (len(h.id), h.id))
    return {h.id: _letter(i) for i, h in enumerate(ordered)}


def estimate_note(table, origins, hospitals):
    """A sentence for any output whose times are not all routed."""
    if any(table.source(origin, h.id) == "estimate" for origin in origins for h in hospitals
           if h.lat is not None and h.lon is not None):
        return "Some travel times are straight-line estimates, not road times."
    return ""


PANEL, GAP, TOP = 440, 20, 96


def svg(result, grid, hospitals, stands, cfg, synthetic, note=""):
    """Four panels that open in any browser with no internet."""
    label = letters(hospitals)
    scale = (PANEL - 40) / (2 * cfg.radius_km)
    km_lon = 111.32 * math.cos(math.radians(cfg.center_lat))
    cell = cfg.grid_spacing_m / 1000 * scale
    width = 2 * PANEL + 3 * GAP
    key_rows = math.ceil(len(hospitals) / 2)
    height = TOP + 2 * (PANEL + 44) + 40 + key_rows * 17 + 50

    def xy(lat, lon, left, top):
        return (left + PANEL / 2 + (lon - cfg.center_lon) * km_lon * scale,
                top + PANEL / 2 - (lat - cfg.center_lat) * 111.32 * scale)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" font-family="Segoe UI, Arial, sans-serif" '
           'fill="#111">',
           '<defs><pattern id="red" width="6" height="6" patternUnits="userSpaceOnUse" '
           f'patternTransform="rotate(45)"><rect width="6" height="6" fill="{COLOURS["red"]}"/>'
           '<rect width="1.5" height="6" fill="#fff" opacity=".55"/></pattern>'
           '<pattern id="grey" width="6" height="6" patternUnits="userSpaceOnUse">'
           f'<rect width="6" height="6" fill="{COLOURS["grey"]}"/>'
           '<circle cx="3" cy="3" r="1.1" fill="#555"/></pattern></defs>',
           f'<rect width="{width}" height="{height}" fill="#fff"/>',
           f'<text x="{GAP}" y="30" font-size="21" font-weight="700">If a head-injury victim '
           'is driven to the nearest hospital, can it treat them?</text>']
    fill = {"red": "url(#red)", "grey": "url(#grey)", "green": COLOURS["green"]}
    x = GAP
    for name, text in STATES:
        out.append(f'<rect x="{x}" y="46" width="16" height="16" fill="{fill[name]}"/>'
                   f'<text x="{x + 22}" y="59" font-size="13">{text}</text>')
        x += 40 + len(text) * 6.6
    out.append(f'<text x="{GAP}" y="82" font-size="13">Letters are hospitals. Triangles are '
               'auto stands.</text>')
    if synthetic:
        out.append(f'<text x="{width - GAP}" y="82" text-anchor="end" font-size="15" '
                   'font-weight="700" fill="#b3001b">SYNTHETIC DATA, NOT A FINDING</text>')

    for row, (period, when) in enumerate(PERIODS):
        for column, (pool, title) in enumerate(POOLS):
            left, top = GAP + column * (PANEL + GAP), TOP + row * (PANEL + 44) + 40
            states = result[pool][period]
            out.append(f'<text x="{left}" y="{top - 22}" font-size="15" font-weight="700">'
                       f'{when}: {title}</text>')
            out.append(f'<rect x="{left}" y="{top}" width="{PANEL}" height="{PANEL}" '
                       'fill="none" stroke="#bbb"/>')
            if states is None:
                out.append(f'<text x="{left + PANEL / 2}" y="{top + PANEL / 2}" font-size="15" '
                           'text-anchor="middle">No designated hospital recorded</text>')
                continue
            out.append(f'<text x="{left}" y="{top - 6}" font-size="13">{_sentence(states)}'
                       '</text>')
            for (_, lat, lon), state in zip(grid, states):
                cx, cy = xy(lat, lon, left, top)
                out.append(f'<rect x="{cx - cell / 2:.1f}" y="{cy - cell / 2:.1f}" '
                           f'width="{max(cell - 1, 1):.1f}" height="{max(cell - 1, 1):.1f}" '
                           f'fill="{fill[state]}"/>')
            for s in stands:
                cx, cy = xy(s.lat, s.lon, left, top)
                if left <= cx <= left + PANEL and top <= cy <= top + PANEL:
                    out.append(f'<path d="M{cx:.1f} {cy - 8:.1f}l8 14h-16z" fill="#111" '
                               'stroke="#fff" stroke-width="2"/>')
            for h in hospitals:
                if pool == "designated" and h.pmrahat_designated != "yes":
                    continue
                cx, cy = xy(h.lat, h.lon, left, top)
                if left <= cx <= left + PANEL and top <= cy <= top + PANEL:
                    out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="10" fill="#fff" '
                               f'stroke="#111" stroke-width="2"/><text x="{cx:.1f}" '
                               f'y="{cy + 4:.1f}" font-size="11" font-weight="700" '
                               f'text-anchor="middle">{label[h.id]}</text>')

    base = TOP + 2 * (PANEL + 44) + 30
    for i, h in enumerate(sorted(hospitals, key=lambda h: (len(h.id), h.id))):
        x = GAP + (i // max(key_rows, 1)) * (PANEL + GAP)
        name = h.name if len(h.name) <= 58 else h.name[:57].rstrip() + "…"
        out.append(f'<text x="{x}" y="{base + (i % max(key_rows, 1)) * 17}" font-size="12">'
                   f'<tspan font-weight="700">{label[h.id]}</tspan>  {escape(name)}</text>')
    out.append(f'<text x="{GAP}" y="{height - 16}" font-size="11" fill="#444">Points every '
               f'{cfg.grid_spacing_m:g} m within {cfg.radius_km:g} km. As at {cfg.as_of}. '
               f'Map data © OpenStreetMap contributors. {note}</text></svg>')
    return "".join(out)


_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Wrong-door map</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
html, body, #map { height: 100%; margin: 0; }
body { font: 14px 'Segoe UI', Arial, sans-serif; }
.box { background: #fff; padding: 8px 12px; border: 2px solid #111; max-width: 300px; }
.box i { display: inline-block; width: 14px; height: 14px; margin-right: 6px; vertical-align: -2px; }
.tag { background: #fff; border: 2px solid #111; border-radius: 50%; width: 22px; height: 22px;
       text-align: center; line-height: 22px; font-weight: 700; }
.note { position: fixed; bottom: 24px; right: 12px; z-index: 1000; background: #fff; padding: 4px 8px; }
.banner { position: fixed; bottom: 24px; left: 12px; z-index: 1000; background: #fff;
          border: 3px solid #b3001b; color: #b3001b; font-weight: 700; padding: 6px 10px; }
</style></head><body>
<div id="map"></div>__BANNER____NOTE__
<script type="application/json" id="data">__DATA__</script>
<script>
const D = JSON.parse(document.getElementById("data").textContent);
const map = L.map("map", { maxZoom: __ZOOM__ });
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: __ZOOM__,
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
}).addTo(map);

const layers = {}, notes = {};
for (const view of D.views) {
  const group = L.layerGroup();
  if (view.states) view.states.forEach((state, i) => {
    const [lat, lon] = D.grid[i];
    L.rectangle([[lat - D.half[0], lon - D.half[1]], [lat + D.half[0], lon + D.half[1]]], {
      stroke: state === "red", color: "#7a3500", weight: 1, fillColor: D.colours[state],
      fillOpacity: state === "grey" ? 0.45 : 0.55, interactive: false
    }).addTo(group);
  });
  layers[view.title] = group;
  notes[view.title] = view;
}

const legend = L.control({ position: "topright" });
function describe(view) {
  const box = legend.getContainer();
  box.textContent = "";
  const head = document.createElement("strong");
  head.textContent = view.title;
  box.append(head);
  if (!view.states) {
    const p = document.createElement("div");
    p.textContent = "No designated hospital recorded";
    box.append(p);
    return;
  }
  for (const [key, text] of D.states) {
    const line = document.createElement("div");
    const swatch = document.createElement("i");
    swatch.style.background = D.colours[key];
    line.append(swatch, text + ": " + view.shares[key][1] + "%");
    box.append(line);
  }
}
legend.onAdd = () => L.DomUtil.create("div", "box");
legend.addTo(map);
L.control.layers(layers, null, { collapsed: false, position: "topleft" }).addTo(map);
map.on("baselayerchange", e => describe(notes[e.name]));

for (const h of D.hospitals) {
  const tag = document.createElement("div");
  tag.textContent = h.label;
  const name = document.createElement("span");
  name.textContent = h.label + ": " + h.name;
  L.marker([h.lat, h.lon], { icon: L.divIcon({ html: tag, className: "tag", iconSize: [22, 22] }) })
    .bindTooltip(name).addTo(map);
}
for (const s of D.stands) {
  const name = document.createElement("span");
  name.textContent = s.name;
  L.circleMarker([s.lat, s.lon], { radius: 6, color: "#fff", weight: 2, fillColor: "#111",
                                   fillOpacity: 1 }).bindTooltip(name).addTo(map);
}
map.fitBounds(D.bounds);
layers[D.views[0].title].addTo(map);
describe(D.views[0]);
</script></body></html>
"""


def html(result, grid, hospitals, stands, cfg, synthetic, max_zoom=18, note=""):
    """The same map on OpenStreetMap tiles. Needs internet."""
    label = letters(hospitals)
    half = (cfg.grid_spacing_m / 2 / 111320,
            cfg.grid_spacing_m / 2 / (111320 * math.cos(math.radians(cfg.center_lat))))
    views = [{"title": f"{when}: {title}", "states": result[pool][period],
              "shares": shares(result[pool][period]) if result[pool][period] else None}
             for period, when in PERIODS for pool, title in POOLS]
    lats, lons = [g[1] for g in grid], [g[2] for g in grid]
    payload = {
        "grid": [[round(lat, 6), round(lon, 6)] for _, lat, lon in grid],
        "half": half, "views": views, "states": STATES, "colours": COLOURS,
        "bounds": [[min(lats), min(lons)], [max(lats), max(lons)]],
        "hospitals": [{"label": label[h.id], "name": h.name, "lat": h.lat, "lon": h.lon}
                      for h in hospitals],
        "stands": [{"name": s.name, "lat": s.lat, "lon": s.lon} for s in stands],
    }
    banner = '<div class="banner">SYNTHETIC DATA, NOT A FINDING</div>' if synthetic else ""
    caption = f'<div class="note">{escape(note)}</div>' if note else ""
    return (_PAGE.replace("__ZOOM__", str(int(max_zoom))).replace("__BANNER__", banner)
            .replace("__NOTE__", caption)
            .replace("__DATA__", json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")))
