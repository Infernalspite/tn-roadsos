"""A6 cards, four to an A4 sheet: day on the front, night on the back."""
import json
import os
import subprocess
import tempfile
from html import escape
from pathlib import Path

from firstdoor import engine
from firstdoor.data import DataError, read_text

# Line drawings made for this project. Each sits in a 24x24 box.
ICONS = {
    "airway_bleeding": '<path d="M12 2v9M12 8l-3 3M12 8l3 3"/>'
                       '<path d="M9 8C5 8 3 13 3 18q0 4 3 3l3-1.5zM15 8c4 0 6 5 6 10q0 4-3 3l-3-1.5z"/>'
                       '<path class="solid" d="M12 14q2.5 3.5 2.5 5a2.5 2.5 0 01-5 0q0-1.500 2.500-5z"/>',
    "head": '<path d="M7 22v-4C4 16 3 14 3 11a8 8 0 0113-6M16 13l2 3h-2v3h-4v3"/>'
            '<path class="solid" d="M18 1l1.200 4L23 4l-2.500 3.500L23 11l-4-1-1.500 3.500L16.500 9 13 8l3.500-2z"/>',
    "fracture": '<path d="M5 19l5-5 0.500 2.500M19 5l-5 5-0.500-2.500"/>'
                '<circle cx="3.500" cy="18" r="1.800"/><circle cx="6" cy="20.500" r="1.800"/>'
                '<circle cx="18" cy="3.500" r="1.800"/><circle cx="20.500" cy="6" r="1.800"/>'
                '<path d="M8 8l3 2M13 16l3 2"/>',
    "unsure": '<circle cx="12" cy="12" r="10"/><path d="M9 9a3 3 0 116 0c0 2-3 2-3 5"/>'
              '<circle class="solid" cx="12" cy="18" r="1.200"/>',
}
SUN = ('<circle class="solid" cx="12" cy="12" r="5"/><path d="M12 1v4M12 19v4M1 12h4M19 12h4'
       'M4 4l3 3M17 17l3 3M20 4l-3 3M7 17l-3 3"/>')
MOON = '<path class="solid" d="M20 15A9 9 0 019 4a9 9 0 1011 11z"/>'
NUMBERS = {"airway_bleeding": "1", "head": "2", "fracture": "3", "unsure": "?"}

STYLE = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; margin: 0; padding: 0;
    -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: 'Nirmala UI', 'Segoe UI', Arial, sans-serif; color: #000; background: #fff; }
.sheet { width: 210mm; height: 296.6mm; display: grid; grid-template-columns: 105mm 105mm;
         grid-template-rows: 148.3mm 148.3mm; page-break-after: always; overflow: hidden; }
.sheet:last-child { page-break-after: auto; }
.card { width: 105mm; height: 148.3mm; padding: 5mm; overflow: hidden; position: relative;
        display: flex; flex-direction: column; border: 0.2mm dashed #999; }
svg { fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round;
      stroke-linejoin: round; }
svg .solid { fill: currentColor; stroke: none; }
header { display: flex; align-items: center; gap: 2mm; padding: 1.5mm 2mm; border: 0.6mm solid #000; }
.night header { background: #000; color: #fff; }
.call { flex: 1; font-size: 13pt; font-weight: 700; line-height: 1.1; }
.call b { font-size: 24pt; }
.when { width: 20mm; text-align: center; font-size: 6.5pt; font-weight: 700; line-height: 1.2;
        white-space: pre-line; }
.when svg { width: 8mm; height: 8mm; display: block; margin: 0 auto 0.5mm; }
.go { font-size: 10pt; font-weight: 700; margin: 1.2mm 0 0.3mm; }
.rows { flex: 1; display: flex; flex-direction: column; min-height: 0; }
.row { flex: 1 0 auto; display: flex; align-items: center; gap: 2.5mm; border-top: 0.3mm solid #000;
       padding: 0.6mm 0; }
.mark { width: 11mm; flex: none; display: flex; flex-direction: column; align-items: center; gap: 0.6mm; }
.num { width: 7mm; height: 7mm; border-radius: 50%; color: #fff; background: #333;
       display: flex; align-items: center; justify-content: center;
       font-weight: 700; font-size: 13pt; line-height: 1; }
.mark svg { width: 10mm; height: 10mm; }
.airway_bleeding .mark { color: #b3001b; }
.head .mark { color: #0b3d91; }
.fracture .mark { color: #7a4b00; }
.unsure .mark { color: #333; }
.airway_bleeding .num { background: #b3001b; }
.head .num { background: #0b3d91; }
.fracture .num { background: #7a4b00; }
.what { flex: 1; min-width: 0; line-height: 1.18; overflow-wrap: break-word; }
.cond { font-size: 8pt; }
.name { font-size: 13pt; font-weight: 700; }
.name.long { font-size: 11pt; }
.name.longer { font-size: 9.5pt; }
.info { font-size: 8pt; }
.info b { font-size: 12pt; }
.then { font-size: 8pt; font-weight: 700; }
.none { font-size: 10pt; font-weight: 700; }
.backup { border: 0.6mm solid #000; padding: 0.8mm 2mm; font-size: 8pt; line-height: 1.25; }
.backup b { font-size: 9.5pt; }
footer { font-size: 6.3pt; line-height: 1.3; margin-top: 1mm; }
footer .police { font-size: 8pt; font-weight: 700; }
.synthetic { position: absolute; top: 68mm; left: -5mm; width: 115mm; text-align: center;
             transform: rotate(-24deg); font-size: 16pt; font-weight: 700; color: rgba(179,0,27,0.4);
             border-top: 0.6mm solid rgba(179,0,27,0.4); border-bottom: 0.6mm solid rgba(179,0,27,0.4); }
@media screen { body { background: #777; } .sheet { background: #fff; margin: 6mm auto; } }
"""


def load_strings(root, language):
    """strings/<language>.json over the English text, so no line is ever missing."""
    folder = Path(root) / "strings"
    strings = json.loads(read_text(folder / "en.json"))
    if language != "en":
        path = folder / f"{language}.json"
        if not path.exists():
            raise DataError(f"config language is '{language}' but {path} does not exist")
        strings.update(json.loads(read_text(path)))
    return strings


def _svg(paths):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{paths}</svg>'


def _size(name):
    return "name longer" if len(name) > 48 else "name long" if len(name) > 28 else "name"


def _side(stand, period, hospitals, table, cfg, strings, synthetic):
    by_id = {h.id: h for h in hospitals}
    text = {k: escape(v) for k, v in strings.items() if isinstance(v, str)}
    used, estimated = [], []

    def note(option):
        used.append(by_id[option.id].checked_on)
        estimated.append(option.source == "estimate")
        return by_id[option.id]

    def minutes(option):
        return text["minutes"].replace("{n}", str(max(1, round(option.minutes))))

    rows, backup = [], None
    for category in engine.CARD_ROWS:
        rec = engine.recommend(stand.id, category, period, hospitals, table, cfg)
        if rec.primary is None:
            body = f'<div class="none">{text["none"]}</div>'
        else:
            h = note(rec.primary)
            landmark = f" · {escape(h.landmark)}" if h.landmark else ""
            body = (f'<div class="{_size(h.name)}">{escape(h.name)}</div>'
                    f'<div class="info"><b>{minutes(rec.primary)}</b>{landmark}</div>')
            if rec.next_door:
                then = text["then"].replace("{name}", escape(note(rec.next_door).name))
                body += f'<div class="then">{then} · {minutes(rec.next_door)}</div>'
            if category == "airway_bleeding":
                backup = rec.backup  # the next nearest emergency
        rows.append(
            f'<div class="row {category}"><div class="mark">'
            f'<span class="num">{NUMBERS[category]}</span>{_svg(ICONS[category])}</div>'
            f'<div class="what"><div class="cond">{text[category]}</div>{body}</div></div>')

    closed = ""
    if backup:
        h = note(backup)
        closed = (f'<div class="backup">{text["backup"]} <b>{escape(h.name)}</b> · '
                  f'{minutes(backup)}</div>')

    foot = [f'<div class="police">{text["police"]}</div>']
    where = f"{escape(stand.name)}"
    if used:
        where += " · " + text["checked"].replace("{date}", f"{min(used):%d %b %Y}")
    foot.append(f"<div>{where}</div>")
    foot.append(f"<div><b>{text['prototype']}</b></div>")
    if not cfg.doctor_reviewed:
        foot.append(f"<div>{text['unreviewed']}</div>")
    if any(estimated):
        foot.append(f"<div>{text['estimate']}</div>")
    foot.append(f"<div>{text['map_credit']}</div>")

    stamp = f'<div class="synthetic">{text["synthetic"]}</div>' if synthetic else ""
    call = text["call"].replace("112", "<b>112</b>")
    return (f'<div class="card"><header><div class="call">{call}</div>'
            f'<div class="when">{_svg(SUN if period == "day" else MOON)}{text[period]}</div></header>'
            f'<div class="go">{text["go"]}</div><div class="rows">{"".join(rows)}</div>'
            f'{closed}<footer>{"".join(foot)}</footer>{stamp}</div>')


def card_html(stand, hospitals, table, cfg, strings, synthetic=False):
    sheets = "".join(
        f'<section class="sheet {period}">'
        + _side(stand, period, hospitals, table, cfg, strings, synthetic) * 4
        + "</section>"
        for period in ("day", "night"))
    return (f'<!doctype html><html lang="{escape(cfg.language)}"><head><meta charset="utf-8">'
            f"<title>Cards for {escape(stand.name)}</title><style>{STYLE}</style></head>"
            f"<body>{sheets}</body></html>")


def find_edge():
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        folder = os.environ.get(variable)
        if folder:
            exe = Path(folder) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if exe.exists():
                return exe
    return None


def print_pdf(edge, html_path, pdf_path):
    """Print with Edge headless. True if a PDF was written."""
    pdf_path = Path(pdf_path).resolve()
    try:
        pdf_path.unlink(missing_ok=True)
    except PermissionError:
        raise DataError(f"cannot replace {pdf_path}. Close it and run again.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        try:
            subprocess.run(
                [str(edge), "--headless", "--disable-gpu", "--no-pdf-header-footer",
                 f"--user-data-dir={profile}", f"--print-to-pdf={pdf_path}",
                 Path(html_path).resolve().as_uri()],
                capture_output=True, timeout=90)
        except (OSError, subprocess.TimeoutExpired):
            return False
    return pdf_path.exists()


def build_cards(stands, hospitals, table, cfg, strings, folder, synthetic=False, edge=None):
    """One HTML (and PDF, when Edge is there) per stand. Returns (made, pdfs)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    pdfs = 0
    for stand in stands:
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in stand.id)
        page = folder / f"{safe}.html"
        page.write_text(card_html(stand, hospitals, table, cfg, strings, synthetic),
                        encoding="utf-8")
        if edge and print_pdf(edge, page, page.with_suffix(".pdf")):
            pdfs += 1
    return len(stands), pdfs
