#!/usr/bin/env python3
"""Render a plant entity into a bilingual illustrated A4 PDF identity card.

    python3 scripts/kb-card.py --slug chitah
    python3 scripts/kb-card.py --slug chitah --verify
    python3 scripts/kb-card.py --all --json

English pages first, Hebrew pages second, per docs/plant-identity-cards.md §7.

HTML -> PDF goes through headless Chrome rather than a Python PDF library: the
card is RTL Hebrew with vocalization and embedded Latin binomials, and a real
browser engine is the only thing that lays that out correctly.

Refuses to emit a card when the playbook says one must not exist:
  * identification.confidence == indeterminate            (§4.7)
  * no image carrying creator + license                   (§6)

Requires: pyyaml. --verify additionally needs poppler (pdftoppm, pdfinfo).
"""

import argparse
import html
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome", "chromium", "chromium-browser",
]

UA = {"User-Agent": "mishnah-style/1.0 (entity identity-card generator)"}


def find_chrome():
    for c in CHROME_CANDIDATES:
        if os.path.sep in c:
            if Path(c).exists():
                return c
        elif shutil.which(c):
            return shutil.which(c)
    return None


# --- text helpers -----------------------------------------------------------

def esc(s):
    return html.escape(str(s or ""), quote=True)


def t(node, lang):
    """Pull one language out of a bilingual {en, he} block."""
    if not isinstance(node, dict):
        return ""
    return (node.get(lang) or "").strip()


def isolate(s):
    """Wrap Latin runs so they survive an RTL context.

    Playbook §7: an unwrapped trailing "L." renders as ".L Triticum aestivum".
    The whole run, punctuation included, must sit inside the isolate.
    """
    return f'<span class="lat">{s}</span>' if s else ""


def foreign(s, rtl):
    """Isolate Latin-script text inside an RTL section.

    Without this an English sentence in the Hebrew half has its trailing
    punctuation reordered: ".Durum is the likelier candidate ... the two".
    """
    if not s:
        return ""
    return f'<span class="lat">{s}</span>' if rtl else s


def taxon_html(name, rtl=False):
    if not name:
        return ""
    out = f"<i>{esc(name)}</i>"
    return isolate(out) if rtl else out


# --- card model -------------------------------------------------------------

CLAIM_CONFIDENCE_HE = {
    "accepted": "מקובל", "probable": "מסתבר", "minority": "דעת מיעוט",
    "disputed": "שנוי במחלוקת", "unknown": "לא ידוע",
}

LIFE_FORM_HE = {
    "annual": "חד-שנתי", "biennial": "דו-שנתי", "perennial": "רב-שנתי",
    "tree": "עץ", "shrub": "שיח", "geophyte": "גאופיט",
    "climber": "מטפס", "grass": "עשב", "other": "אחר",
}

EVIDENCE_GROUP_HE = {
    "rabbinic": "רבני", "linguistic": "לשוני", "historical_botany": "בוטניקה היסטורית",
}

TERM_TYPE_HE = {
    "species": "מין", "genus_or_group": "סוג או קבוצה", "folk_category": "קטגוריה עממית",
    "product": "מוצר", "plant_part": "חלק צמח",
}

CONFIDENCE_LABEL = {
    "secure": ("Secure", "ודאית"),
    "probable": ("Probable", "מסתברת"),
    "disputed": ("Disputed", "שנויה במחלוקת"),
    "indeterminate": ("Indeterminate", "בלתי מוכרעת"),
}

BOTANY_ORDER = [
    ("habit", "Growth form", "צורת גידול"),
    ("life_form", "Life form", "צורת חיים"),
    ("roots", "Roots", "שורשים"),
    ("stem", "Stem", "גבעול"),
    ("leaves", "Leaves", "עלים"),
    ("flowers", "Flowers", "פרחים"),
    ("fruit", "Fruit and seed", "פרי וזרע"),
    ("size", "Size", "מידות"),
    ("colour", "Colour", "צבע"),
    ("scent", "Scent", "ריח"),
    ("distinguishing", "Distinguishing features", "סימני היכר"),
]

PHENOLOGY_ORDER = [
    ("germination", "Germination", "נביטה"),
    ("vegetative", "Vegetative growth", "צמיחה"),
    ("flowering", "Flowering", "פריחה"),
    ("fruiting", "Fruiting", "חנטה והבשלה"),
    ("harvest", "Harvest", "קציר"),
    ("dormancy", "Dormancy", "תרדמה"),
    ("variation", "Regional variation", "שוני אזורי"),
]

ECOLOGY_ORDER = [
    ("native_range", "Native range", "תפוצה טבעית"),
    ("distribution", "Modern distribution", "תפוצה מודרנית"),
    ("israel_notes", "In the Land of Israel", "בארץ ישראל"),
    ("habitat", "Habitat", "בית גידול"),
    ("soil", "Soil", "קרקע"),
    ("moisture", "Moisture", "לחות"),
    ("elevation", "Elevation", "גובה"),
    ("climate", "Climate", "אקלים"),
    ("trade_routes", "Trade", "מסחר"),
    ("conservation", "Conservation", "שימור"),
]


def gate(doc):
    """Playbook refusals. Returns a list of reasons the card must not be made."""
    stop = []
    ident = doc.get("identification") or {}
    if ident.get("confidence") == "indeterminate":
        stop.append("identification.confidence is 'indeterminate' — §4.7 forbids a card")
    images = (doc.get("media") or {}).get("images") or []
    attributed = [i for i in images if i.get("creator") and i.get("license")]
    if not attributed:
        stop.append("no attributed image in media.images — §6 requires creator and license")
    return stop


def warnings_for(doc):
    """Non-fatal shortfalls worth reporting."""
    warn = []
    ident = doc.get("identification") or {}
    if not ident.get("confidence"):
        warn.append("identification.confidence is unset")

    missing_he = []

    def walk(node, path):
        if isinstance(node, dict):
            if "en" in node and set(node) <= {"en", "he"}:
                if not (node.get("he") or "").strip():
                    missing_he.append(path)
                return
            for k, v in node.items():
                walk(v, f"{path}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]")

    for key in ("identification", "botany", "phenology", "ecology",
                "field_marks", "safety", "media"):
        if doc.get(key):
            walk(doc[key], key)
    if missing_he:
        warn.append(f"{len(missing_he)} prose field(s) lack Hebrew (§7): "
                    + ", ".join(missing_he[:5]) + ("..." if len(missing_he) > 5 else ""))
    for c in (ident.get("candidates") or []):
        if c.get("confirmed") is False:
            warn.append(f"unverified identification claim from {c.get('source', '?')} (§3)")

    # claim.note is a plain string KB-wide, so it prints untranslated in the
    # Hebrew half. Flag rather than drop it — §7 forbids losing substance.
    notes = sum(1 for group in ("candidates",) for c in (ident.get(group) or []) if c.get("note"))
    for group in ("rabbinic", "linguistic", "historical_botany"):
        notes += sum(1 for c in ((doc.get("evidence") or {}).get(group) or []) if c.get("note"))
    if notes:
        warn.append(f"{notes} claim note(s) are English-only and print untranslated "
                    f"in the Hebrew half (§7)")
    return warn


def fetch_image(img, cache):
    """Download to a local cache so the PDF never depends on a live fetch."""
    url = img.get("url")
    if not url:
        return None
    name = img.get("file") or url.rsplit("/", 1)[-1].split("?")[0]
    dest = cache / name
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    cache.mkdir(parents=True, exist_ok=True)
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        if not data:
            return None
        dest.write_bytes(data)
        return dest
    except Exception as exc:                                    # noqa: BLE001
        print(f"  ! image fetch failed for {url}: {exc}", file=sys.stderr)
        return None


# --- HTML -------------------------------------------------------------------

CSS = """
@page { size: A4; margin: 17mm 15mm 15mm; }
* { box-sizing: border-box; }
body { font-family: "Palatino", "Palatino Linotype", Georgia, serif;
       font-size: 10pt; line-height: 1.5; color: #1a1a1a; margin: 0; }
.he, section[dir="rtl"] { font-family: "Arial Hebrew Scholar", "Arial Hebrew",
       "Times New Roman", serif; }
section[dir="rtl"] { direction: rtl; text-align: right; }
h1 { font-size: 21pt; margin: 0 0 1mm; letter-spacing: -0.2pt; }
h2 { font-size: 13pt; margin: 6mm 0 2mm; padding-bottom: 1mm;
     border-bottom: 1.2pt solid #6b7a4a; break-after: avoid; }
h3 { font-size: 10.5pt; margin: 3mm 0 1mm; break-after: avoid; }
.sub { font-size: 11pt; color: #5a5a5a; margin: 0 0 4mm; }
p { margin: 0 0 2mm; orphans: 3; widows: 3; }
table { border-collapse: collapse; width: 100%; margin: 3mm 0; break-inside: auto; }
tr { break-inside: avoid; }
thead { display: table-header-group; }
th, td { border: 0.6pt solid #c4c4c4; padding: 1.8mm 2.5mm;
         text-align: left; vertical-align: top; }
section[dir="rtl"] th, section[dir="rtl"] td { text-align: right; }
th { background: #f2f3ec; font-weight: 600; width: 38%; hyphens: none; }
.lat { direction: ltr; unicode-bidi: isolate; }
figure { margin: 0 0 3mm; break-inside: avoid; text-align: center; }
figure img { max-width: 54mm; max-height: 100mm; object-fit: contain; }
figcaption { font-size: 7.5pt; color: #5a5a5a; margin-top: 1.5mm;
             text-align: left; line-height: 1.35;
             overflow-wrap: anywhere; word-break: break-word; }
section[dir="rtl"] figcaption { text-align: right; }
.hero { display: flex; gap: 6mm; align-items: flex-start; margin-bottom: 3mm; }
section[dir="rtl"] .hero { flex-direction: row-reverse; }
.hero .identity { flex: 1; }
.badge { display: inline-block; padding: 0.8mm 2.5mm; border-radius: 2pt;
         font-size: 8.5pt; font-weight: 600; }
.c-secure { background: #dfe8cf; color: #33471c; }
.c-probable { background: #e8e5cf; color: #4a431c; }
.c-disputed { background: #f0dfd0; color: #6b3a1c; }
.c-indeterminate { background: #e4e4e4; color: #444; }
.safety { border: 0.8pt solid #b08a6a; background: #fbf5ef;
          padding: 2.5mm 3mm; margin: 3mm 0; break-inside: avoid; }
.safety h3 { margin-top: 0; color: #7a4a20; }
ul { margin: 0 0 2mm; padding-inline-start: 5mm; }
li { margin-bottom: 1mm; }
.q { font-size: 8.5pt; color: #4a4a4a; }
.unverified { color: #8a5a2a; font-style: italic; }
.pagebreak { break-before: page; }
footer { position: fixed; bottom: 6mm; left: 0; right: 0;
         font-size: 7.5pt; color: #888; text-align: center; }
"""


def kv_table(rows, rtl=False):
    if not rows:
        return ""
    out = ["<table>"]
    for label, value in rows:
        if not value:
            continue
        out.append(f"<tr><th>{esc(label)}</th><td>{value}</td></tr>")
    out.append("</table>")
    return "\n".join(out) if len(out) > 2 else ""


def prose_table(doc, section, order, lang, rtl):
    node = doc.get(section) or {}
    rows = []
    for key, en_label, he_label in order:
        v = node.get(key)
        if isinstance(v, dict):
            text = t(v, lang)
        elif isinstance(v, str):
            text = (LIFE_FORM_HE.get(v, v) if rtl else v.replace("_", " ").capitalize())
        else:
            text = ""
        if text:
            rows.append((he_label if rtl else en_label, esc(text)))
    return kv_table(rows, rtl)


def render_section(doc, lang, imgs, strings):
    """One complete language half of the card."""
    rtl = lang == "he"
    S = strings
    term = doc.get("term") or {}
    ident = doc.get("identification") or {}
    names = doc.get("names") or {}
    out = []

    he_name = esc(term.get("he"))
    taxon = ident.get("display_taxon") or names.get("botanical") or ""
    conf = ident.get("confidence") or ""
    conf_label = CONFIDENCE_LABEL.get(conf, ("", ""))[1 if rtl else 0]

    en_title = (term.get("en_common") or "").strip()
    title = he_name if rtl else esc(en_title[:1].upper() + en_title[1:] if en_title else term.get("he"))
    out.append(f'<h1 class="{"he" if rtl else ""}">{title}</h1>')
    subtitle = f'{he_name} · {taxon_html(taxon, rtl)}' if not rtl else taxon_html(taxon, rtl)
    out.append(f'<p class="sub">{subtitle}</p>')

    # --- hero: image beside the identity table
    hero_img = ""
    for img, local in imgs:
        if img.get("role") in (None, "hero"):
            src = local.as_uri() if local else img.get("url")
            cap = t(img.get("caption") or {}, lang)
            credit = " · ".join(x for x in [esc(img.get("creator")), esc(img.get("license")),
                                            esc(img.get("repository"))] if x)
            illus = S["illustrative"] if img.get("illustrative") else ""
            hero_img = (f'<figure><img src="{esc(src)}" alt="">'
                        f'<figcaption>{esc(cap)}<br>{illus}{credit}</figcaption></figure>')
            break

    id_rows = [
        (S["mishnaic_name"], f'<span class="he">{he_name}</span>'),
        (S["translit"], esc(term.get("transliteration"))),
        (S["english_name"], esc(term.get("en_common"))),
        (S["scientific"], taxon_html(taxon, rtl)),
        (S["family"], isolate(esc(names.get("family"))) if rtl else esc(names.get("family"))),
        (S["modern_he"], f'<span class="he">{esc(", ".join(names.get("modern_he") or []))}</span>'),
        (S["arabic"], esc(", ".join(names.get("arabic") or []))),
        (S["term_type"], esc(TERM_TYPE_HE.get(doc.get("term_type"), doc.get("term_type") or ""))
         if rtl else esc((doc.get("term_type") or "").replace("_", " "))),
        (S["confidence"], f'<span class="badge c-{esc(conf)}">{esc(conf_label)}</span>' if conf else ""),
    ]
    out.append(f'<div class="hero">{hero_img}<div class="identity">{kv_table(id_rows, rtl)}</div></div>')

    # --- identification and caveat
    caveat = t(ident.get("rank_caveat") or {}, lang)
    if caveat:
        out.append(f'<h2>{S["identification"]}</h2><p>{esc(caveat)}</p>')

    cands = ident.get("candidates") or []
    if len(cands) > 1:
        out.append(f'<h3>{S["competing"]}</h3><ul>')
        for c in cands:
            v = c.get("value") or {}
            line = taxon_html(v.get("taxon"), rtl)
            who = foreign(esc(c.get("asserted_by") or c.get("source") or ""), rtl)
            raw_cf = c.get("confidence") or ""
            cf = esc(CLAIM_CONFIDENCE_HE.get(raw_cf, raw_cf) if rtl else raw_cf)
            note = foreign(esc(c.get("note") or ""), rtl)
            unver = f' <span class="unverified">{S["unverified"]}</span>' if c.get("confirmed") is False else ""
            out.append(f'<li>{line} — {who} ({cf}){unver}{"<br>" + note if note else ""}</li>')
        out.append("</ul>")

    # --- Mishnaic context
    ev = doc.get("evidence") or {}
    rab = ev.get("rabbinic") or []
    if rab:
        out.append(f'<h2>{S["mishnaic_context"]}</h2>')
        for c in rab:
            v = c.get("value") or {}
            ref = esc(v.get("ref") or "")
            quote = esc(v.get("quote_he") or "")
            gloss = esc(v.get("gloss_en") or "")
            unver = f' <span class="unverified">{S["unverified"]}</span>' if c.get("confirmed") is False else ""
            work = v.get("work") or ""
            if rtl and work == "Mishnah":
                work = "משנה"
            head = (esc(work) + " " + foreign(ref, rtl)) if rtl else f'{esc(work)} {ref}'
            body = f'<b>{head}</b>{unver}<br>'
            if quote:
                body += f'<span class="he" dir="rtl" style="display:block">{quote}</span>'
            if gloss and not rtl:
                body += f'<span class="q">{gloss}</span>'
            out.append(f"<p>{body}</p>")

    hal = (doc.get("usage") or {}).get("halachic") or []
    if hal:
        out.append(f'<p><b>{S["halachic"]}:</b> {foreign(esc(", ".join(hal)), rtl)}</p>')

    # --- botany / phenology / ecology
    for key, order, heading in (("botany", BOTANY_ORDER, S["botany"]),
                                ("phenology", PHENOLOGY_ORDER, S["phenology"]),
                                ("ecology", ECOLOGY_ORDER, S["ecology"])):
        tbl = prose_table(doc, key, order, lang, rtl)
        if tbl:
            out.append(f"<h2>{heading}</h2>{tbl}")

    # --- safety
    saf = doc.get("safety") or {}
    if saf.get("warnings"):
        items = "".join(f"<li>{esc(t(w, lang))}</li>" for w in saf["warnings"] if t(w, lang))
        if items:
            out.append(f'<div class="safety"><h3>{S["safety"]}</h3><ul>{items}</ul></div>')

    # --- field guide
    fm = doc.get("field_marks") or {}
    feats = [t(f, lang) for f in (fm.get("features") or [])]
    feats = [f for f in feats if f]
    looks = fm.get("lookalikes") or []
    if feats or looks:
        out.append(f'<h2>{S["field_guide"]}</h2>')
        if feats:
            out.append("<ul>" + "".join(f"<li>{esc(f)}</li>" for f in feats) + "</ul>")
        if looks:
            out.append(f'<h3>{S["lookalikes"]}</h3><ul>')
            for lk in looks:
                nm = esc(lk.get("name"))
                tx = taxon_html(lk.get("taxon"), rtl)
                d = esc(t(lk.get("distinguish") or {}, lang))
                out.append(f'<li><b>{nm}</b>{" — " + tx if tx else ""}{"<br>" + d if d else ""}</li>')
            out.append("</ul>")

    # --- sources
    out.append(f'<h2>{S["sources"]}</h2><ul>')
    seen = set()
    for group in ("rabbinic", "linguistic", "historical_botany"):
        for c in (ev.get(group) or []):
            who = c.get("asserted_by") or c.get("source") or "?"
            key = (group, who)
            if key in seen:
                continue
            seen.add(key)
            mark = f' <span class="unverified">{S["unverified"]}</span>' if c.get("confirmed") is False else ""
            label = EVIDENCE_GROUP_HE.get(group, group) if rtl else group.replace("_", " ")
            out.append(f"<li>{foreign(esc(who), rtl)} ({esc(label)}){mark}</li>")
    for img, _ in imgs:
        cred = (f'{esc(img.get("file") or img.get("url"))} — {esc(img.get("creator"))}, '
                f'{esc(img.get("license"))}, {esc(img.get("repository") or "")}')
        out.append(f"<li>{foreign(cred, rtl)}</li>")
    out.append("</ul>")
    out.append(f'<p class="q">{S["disclaimer"]}</p>')

    return "\n".join(out)


EN = dict(
    mishnaic_name="Mishnaic name", translit="Transliteration", english_name="English name",
    scientific="Scientific name", family="Family", modern_he="Modern Hebrew", arabic="Arabic",
    term_type="Term denotes", confidence="Identification confidence",
    identification="Identification", competing="Competing identifications",
    mishnaic_context="Mishnaic and halakhic context", halachic="Halakhic categories",
    botany="Botanical description", phenology="Life cycle and seasonality",
    ecology="Geography and ecology", safety="Safety", field_guide="Field identification",
    lookalikes="Look-alikes", sources="Sources and qualifications",
    unverified="[unverified]", illustrative="Illustrative species. ",
    disclaimer="Historical and ethnobotanical information only. Not medical guidance. "
               "Do not uproot, taste or handle protected or potentially harmful plants.",
)

HE = dict(
    mishnaic_name="שם משנאי", translit="תעתיק", english_name="שם אנגלי",
    scientific="שם מדעי", family="משפחה", modern_he="עברית מודרנית", arabic="ערבית",
    term_type="המונח מציין", confidence="רמת ודאות הזיהוי",
    identification="זיהוי", competing="זיהויים חלופיים",
    mishnaic_context="הקשר משנאי והלכתי", halachic="קטגוריות הלכתיות",
    botany="תיאור בוטני", phenology="מחזור חיים ועונתיות",
    ecology="גאוגרפיה ואקולוגיה", safety="בטיחות", field_guide="זיהוי בשטח",
    lookalikes="מינים דומים", sources="מקורות והסתייגויות",
    unverified="[לא אומת]", illustrative="מין להמחשה. ",
    disclaimer="מידע היסטורי ואתנו-בוטני בלבד. אינו מהווה הדרכה רפואית. "
               "אין לעקור, לטעום או לגעת בצמחים מוגנים או מסוכנים.",
)


def build_html(doc, imgs):
    en = render_section(doc, "en", imgs, EN)
    he = render_section(doc, "he", imgs, HE)
    term = doc.get("term") or {}
    title = f'{term.get("en_common") or term.get("he")} — identity card'
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<title>{esc(title)}</title><style>{CSS}</style></head><body>
<section dir="ltr">
{en}
</section>
<section dir="rtl" class="he pagebreak">
{he}
</section>
</body></html>
"""


# --- PDF --------------------------------------------------------------------

def html_to_pdf(html_path, pdf_path, chrome):
    cmd = [chrome, "--headless", "--disable-gpu", "--no-sandbox",
           "--no-pdf-header-footer", "--run-all-compositor-stages-before-draw",
           "--virtual-time-budget=10000",
           f"--print-to-pdf={pdf_path}", html_path.as_uri()]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if not pdf_path.exists():
        raise RuntimeError(f"Chrome produced no PDF: {r.stderr[-400:]}")
    return pdf_path


def verify_pdf(pdf_path, work_dir):
    """Playbook §9-10: reopen, count pages, extract text, rasterise, check."""
    report = {"pages": 0, "text_extractable": False, "images": [], "problems": []}

    info = subprocess.run(["pdfinfo", str(pdf_path)], capture_output=True, text=True)
    for line in info.stdout.splitlines():
        if line.startswith("Pages:"):
            report["pages"] = int(line.split()[1])
        if line.startswith("Page size:") and "A4" not in line:
            report["problems"].append(f"page size is not A4: {line.split(':',1)[1].strip()}")
    if report["pages"] == 0:
        report["problems"].append("PDF reports zero pages")

    txt = subprocess.run(["pdftotext", str(pdf_path), "-"], capture_output=True, text=True).stdout
    report["text_extractable"] = len(txt.strip()) > 100
    if not report["text_extractable"]:
        report["problems"].append("little or no extractable text")
    if "�" in txt or "□" in txt:
        report["problems"].append("replacement/missing-glyph characters in extracted text")

    work_dir.mkdir(parents=True, exist_ok=True)
    for old in work_dir.glob("page-*.png"):
        old.unlink()
    subprocess.run(["pdftoppm", "-png", "-r", "110", str(pdf_path),
                    str(work_dir / "page")], capture_output=True)
    pages = sorted(work_dir.glob("page-*.png"))
    report["images"] = [str(p) for p in pages]
    if len(pages) != report["pages"]:
        report["problems"].append(f"rasterised {len(pages)} page(s) but PDF reports {report['pages']}")

    # near-blank page detection via ImageMagick's standard deviation
    if shutil.which("magick"):
        for p in pages:
            r = subprocess.run(["magick", str(p), "-colorspace", "Gray",
                                "-format", "%[fx:standard_deviation]", "info:"],
                               capture_output=True, text=True)
            try:
                sd = float(r.stdout.strip())
            except ValueError:
                continue
            if sd < 0.02:
                report["problems"].append(f"{p.name} looks blank or near-blank (sd={sd:.4f})")
    return report


# --- main -------------------------------------------------------------------

def make_card(slug, data_dir, out_dir, chrome, do_pdf=True, do_verify=False):
    path = Path(data_dir) / "plants" / f"{slug}.yaml"
    if not path.exists():
        return {"slug": slug, "ok": False, "refused": [f"no such plant: {path}"]}
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))

    stop = gate(doc)
    if stop:
        return {"slug": slug, "ok": False, "refused": stop}

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cache = out_dir / ".assets"

    imgs = []
    for img in ((doc.get("media") or {}).get("images") or []):
        if img.get("creator") and img.get("license"):
            imgs.append((img, fetch_image(img, cache)))
    if not any(local for _, local in imgs):
        return {"slug": slug, "ok": False,
                "refused": ["could not retrieve any attributed image (§6)"]}

    taxon = ((doc.get("identification") or {}).get("display_taxon") or "").replace(" ", "_")
    stem = f"{slug.capitalize()}" + (f"_{taxon}" if taxon else "") + "_Identity_Card"
    html_path = out_dir / f"{stem}.html"
    html_path.write_text(build_html(doc, imgs), encoding="utf-8")

    result = {"slug": slug, "ok": True, "html": str(html_path),
              "warnings": warnings_for(doc), "refused": []}

    if do_pdf:
        if not chrome:
            result["ok"] = False
            result["refused"].append("no Chrome/Chromium found for PDF rendering")
            return result
        pdf_path = out_dir / f"{stem}.pdf"
        html_to_pdf(html_path, pdf_path, chrome)
        result["pdf"] = str(pdf_path)
        if do_verify:
            result["verify"] = verify_pdf(pdf_path, out_dir / ".render" / slug)
    return result


def main():
    ap = argparse.ArgumentParser(description="Render plant identity cards (see docs/plant-identity-cards.md).")
    ap.add_argument("--slug", action="append", help="plant slug; repeatable")
    ap.add_argument("--all", action="store_true", help="every plant in the data dir")
    ap.add_argument("--data", default=str(ROOT / "entities" / "data"))
    ap.add_argument("--out", default=str(ROOT / "output" / "pdf"))
    ap.add_argument("--site", action="store_true",
                    help="write cards into entities/site/cards/ and record a manifest "
                         "so kb-render.py can link them")
    ap.add_argument("--html-only", action="store_true", help="skip PDF generation")
    ap.add_argument("--verify", action="store_true", help="rasterise and check every page")
    ap.add_argument("--json", action="store_true", help="machine-readable summary")
    args = ap.parse_args()

    data_dir = Path(args.data)
    slugs = list(args.slug or [])
    if args.all:
        slugs = sorted(p.stem for p in (data_dir / "plants").glob("*.yaml"))
    if not slugs:
        ap.error("give --slug SLUG or --all")

    out_dir = Path(ROOT / "entities" / "site" / "cards") if args.site else Path(args.out)
    chrome = None if args.html_only else find_chrome()
    results = [make_card(s, data_dir, out_dir, chrome,
                         do_pdf=not args.html_only, do_verify=args.verify)
               for s in slugs]

    if args.site:
        # Manifest keyed by slug: kb-render links a card only when one exists,
        # so a site rendered before any card is generated has no dead links.
        manifest_path = out_dir / "index.json"
        manifest = {}
        if manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                manifest = {}
        for r in results:
            if r.get("ok") and r.get("pdf"):
                manifest[r["slug"]] = Path(r["pdf"]).name
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                 encoding="utf-8")

    if args.json:
        json.dump({"cards": results}, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
    else:
        for r in results:
            if not r["ok"]:
                print(f"✗ {r['slug']}: refused")
                for x in r["refused"]:
                    print(f"    - {x}")
                continue
            print(f"✓ {r['slug']} -> {r.get('pdf') or r['html']}")
            for w in r.get("warnings", []):
                print(f"    ! {w}")
            v = r.get("verify")
            if v:
                print(f"    {v['pages']} page(s), "
                      f"text {'extractable' if v['text_extractable'] else 'NOT extractable'}, "
                      f"{len(v['images'])} raster(s)")
                for p in v["problems"]:
                    print(f"    ✗ {p}")

    return 0 if all(r["ok"] and not r.get("verify", {}).get("problems") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
