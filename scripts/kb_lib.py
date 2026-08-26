"""Shared library for the entities knowledge base: round-trip YAML I/O and the
§8 merge rules. Importers (kb-import-*.py) are thin wrappers — fetch, transform,
then call these upserts.

Every write obeys docs/entities-knowledge-base.md §8:
  - additive, idempotent upserts: re-running an import produces zero churn
  - NEVER auto-overwrite a `confirmed: true` claim — conflicts go to a review
    queue (entities/conflicts.log), never the field
  - appearances dedupe by ref
  - single-valued fields: at most one claim per source (updatable in place)
  - multi-valued fields (coordinates, candidates): append per (value, source)

Round-trip YAML (ruamel) preserves comments and adjudication notes on write.

Requires: ruamel.yaml.
"""

from datetime import date as _date
from pathlib import Path

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq

KIND_DIR = {"person": "people", "place": "places", "plant": "plants"}
DIR_KIND = {v: k for k, v in KIND_DIR.items()}
# canonical key order when a claim is first written
_CLAIM_ORDER = ["value", "source", "confidence", "asserted_by", "date", "confirmed", "note"]


def make_yaml():
    y = YAML()
    y.preserve_quotes = True
    y.width = 4096  # don't wrap long Hebrew/URLs
    y.indent(mapping=2, sequence=2, offset=0)
    return y


def today():
    return _date.today().isoformat()


def load_entity(path):
    with open(path, encoding="utf-8") as f:
        return make_yaml().load(f)


def save_entity(path, data):
    with open(path, "w", encoding="utf-8") as f:
        make_yaml().dump(data, f)


def entity_path(data_dir, kind, slug):
    """kind may be singular ('person') or a folder ('people')."""
    folder = KIND_DIR.get(kind, kind)
    return Path(data_dir) / folder / f"{slug}.yaml"


def flow_map(d):
    """A small mapping rendered inline (`{a: 1, b: 2}`) to match the hand-written
    style of coordinate and taxon values."""
    m = CommentedMap(d)
    m.fa.set_flow_style()
    return m


def _plain(x):
    """Strip ruamel wrappers so values compare by content."""
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_plain(v) for v in x]
    return x


def _ensure_path_list(data, field):
    """Navigate a dotted path, creating intermediate maps, and return the list
    at the leaf (creating it if absent)."""
    parts = field.split(".")
    node = data
    for p in parts[:-1]:
        if node.get(p) is None:
            node[p] = CommentedMap()
        node = node[p]
    last = parts[-1]
    if node.get(last) is None:
        node[last] = CommentedSeq()
    return node[last]


def _make_claim(value, source, confidence, asserted_by, date, note, confirmed, extra):
    c = CommentedMap()
    c["value"] = value
    c["source"] = source
    if confidence is not None:
        c["confidence"] = confidence
    if asserted_by is not None:
        c["asserted_by"] = asserted_by
    if date is not None:
        c["date"] = date
    for k, v in (extra or {}).items():
        c[k] = v
    c["confirmed"] = bool(confirmed)
    if note is not None:
        c["note"] = note
    return c


def upsert_claim(data, field, value, source, *, mode, conflicts, entity_slug="",
                 confidence=None, asserted_by=None, date=None, note=None,
                 confirmed=False, extra=None):
    """Upsert a claim into the list at `field`. Returns one of
    'unchanged' | 'added' | 'updated' | 'conflict'.

    mode='multi': append iff (value, source) is new; never overwrites.
    mode='single': at most one claim per source. Same value -> no-op.
        Different value -> update in place, UNLESS the existing claim is
        confirmed, in which case record a conflict and leave it untouched.
    """
    lst = _ensure_path_list(data, field)
    pv = _plain(value)

    if mode == "multi":
        for c in lst:
            if c.get("source") == source and _plain(c.get("value")) == pv:
                return "unchanged"
        lst.append(_make_claim(value, source, confidence, asserted_by, date,
                               note, confirmed, extra))
        return "added"

    if mode == "single":
        for c in lst:
            if c.get("source") != source:
                continue
            if _plain(c.get("value")) == pv:
                return "unchanged"
            if c.get("confirmed"):
                conflicts.append({
                    "entity": entity_slug, "field": field, "source": source,
                    "kept": _plain(c.get("value")), "rejected": pv,
                })
                return "conflict"
            c["value"] = value
            if confidence is not None:
                c["confidence"] = confidence
            if date is not None:
                c["date"] = date
            return "updated"
        lst.append(_make_claim(value, source, confidence, asserted_by, date,
                               note, confirmed, extra))
        return "added"

    raise ValueError(f"unknown mode: {mode}")


def add_appearance(data, work, ref):
    """Append a mishnah/other appearance ref, deduped. Returns True if added."""
    lst = _ensure_path_list(data, f"appearances.{work}")
    if ref in lst:
        return False
    lst.append(ref)
    return True


def set_external_id(data, authority, value):
    """Set an external id (not a claim — no confirmed-protection). Idempotent."""
    if data.get("ids") is None:
        data["ids"] = CommentedMap()
    if data["ids"].get(authority) == value:
        return False
    data["ids"][authority] = value
    return True


def merge_variants(data, field, values):
    """Add string variants to the list at `field`, deduped, order-preserving.
    Returns the count added."""
    lst = _ensure_path_list(data, field)
    added = 0
    for v in values:
        if v not in lst:
            lst.append(v)
            added += 1
    return added


def write_conflicts(conflicts, path):
    """Append conflict records to the review queue (gitignored)."""
    if not conflicts:
        return
    with open(path, "a", encoding="utf-8") as f:
        for c in conflicts:
            f.write(
                f"{today()}\t{c['entity']}\t{c['field']}\tsource={c['source']}\t"
                f"kept={c['kept']!r}\trejected={c['rejected']!r}\n"
            )


# --------------------------------------------------------------------------- #
# Bilingual display vocabulary
#
# Shared by kb-card.py (PDF) and kb-render.py (site) so the two views of the
# same entity cannot drift apart. Each PLANT_SECTIONS entry is
# (key, heading_en, heading_he, [(field, label_en, label_he), ...]).
# --------------------------------------------------------------------------- #

PLANT_SECTIONS = [
    ("botany", "Botanical description", "תיאור בוטני", [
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
    ]),
    ("phenology", "Life cycle and seasonality", "מחזור חיים ועונתיות", [
        ("germination", "Germination", "נביטה"),
        ("vegetative", "Vegetative growth", "צמיחה"),
        ("flowering", "Flowering", "פריחה"),
        ("fruiting", "Fruiting", "חנטה והבשלה"),
        ("harvest", "Harvest", "קציר"),
        ("dormancy", "Dormancy", "תרדמה"),
        ("variation", "Regional variation", "שוני אזורי"),
    ]),
    ("ecology", "Geography and ecology", "גאוגרפיה ואקולוגיה", [
        ("native_range", "Native range", "תפוצה טבעית"),
        ("distribution", "Modern distribution", "תפוצה מודרנית"),
        ("israel_status", "Status in Israel", "מעמד בארץ ישראל"),
        ("israel_notes", "In the Land of Israel", "בארץ ישראל"),
        ("habitat", "Habitat", "בית גידול"),
        ("soil", "Soil", "קרקע"),
        ("moisture", "Moisture", "לחות"),
        ("elevation", "Elevation", "גובה"),
        ("climate", "Climate", "אקלים"),
        ("trade_routes", "Trade", "מסחר"),
        ("conservation", "Conservation", "שימור"),
    ]),
]

# Enum value -> (en, he). Printing the raw slug in a Hebrew view is a defect.
CARD_CONFIDENCE = {
    "secure": ("Secure", "ודאית"),
    "probable": ("Probable", "מסתברת"),
    "disputed": ("Disputed", "שנויה במחלוקת"),
    "indeterminate": ("Indeterminate", "בלתי מוכרעת"),
}

CLAIM_CONFIDENCE = {
    "accepted": ("accepted", "מקובל"),
    "probable": ("probable", "מסתבר"),
    "minority": ("minority", "דעת מיעוט"),
    "disputed": ("disputed", "שנוי במחלוקת"),
    "unknown": ("unknown", "לא ידוע"),
}

TERM_TYPE = {
    "species": ("species", "מין"),
    "genus_or_group": ("genus or group", "סוג או קבוצה"),
    "folk_category": ("folk category", "קטגוריה עממית"),
    "product": ("product", "מוצר"),
    "plant_part": ("plant part", "חלק צמח"),
}

LIFE_FORM = {
    "annual": ("annual", "חד-שנתי"),
    "biennial": ("biennial", "דו-שנתי"),
    "perennial": ("perennial", "רב-שנתי"),
    "tree": ("tree", "עץ"),
    "shrub": ("shrub", "שיח"),
    "geophyte": ("geophyte", "גאופיט"),
    "climber": ("climber", "מטפס"),
    "grass": ("grass", "עשב"),
    "other": ("other", "אחר"),
}

ISRAEL_STATUS = {
    "wild": ("wild", "בר"),
    "cultivated": ("cultivated", "מגודל"),
    "naturalized": ("naturalized", "מתאזרח"),
    "imported": ("imported", "מיובא"),
    "extinct-local": ("locally extinct", "נכחד מקומית"),
    "unknown": ("unknown", "לא ידוע"),
}

ENTITY_STATUS = {
    "stub": ("stub", "טיוטה"),
    "enriched": ("enriched", "מועשר"),
    "reviewed": ("reviewed", "נבדק"),
    "confirmed": ("confirmed", "מאושר"),
}

EVIDENCE_GROUP = {
    "rabbinic": ("Rabbinic", "רבני"),
    "linguistic": ("Linguistic", "לשוני"),
    "historical_botany": ("Historical botany", "בוטניקה היסטורית"),
}

# Every enum whose value may be printed, for a single lookup helper.
_ENUMS = {}
for _tbl in (CARD_CONFIDENCE, CLAIM_CONFIDENCE, TERM_TYPE, LIFE_FORM,
             ISRAEL_STATUS, EVIDENCE_GROUP, ENTITY_STATUS):
    _ENUMS.update(_tbl)


def enum_label(value, lang):
    """Localized label for an enum value; falls back to the raw value."""
    pair = _ENUMS.get(value)
    if not pair:
        return (value or "").replace("_", " ")
    return pair[1 if lang == "he" else 0]


UI = {
    "identification": ("Identification", "זיהוי"),
    "competing": ("Competing identifications", "זיהויים חלופיים"),
    "names": ("Names", "שמות"),
    "mishnaic_context": ("Mishnaic and halakhic context", "הקשר משנאי והלכתי"),
    "halachic": ("Halakhic categories", "קטגוריות הלכתיות"),
    "safety": ("Safety", "בטיחות"),
    "field_guide": ("Field identification", "זיהוי בשטח"),
    "lookalikes": ("Look-alikes", "מינים דומים"),
    "evidence": ("Evidence", "עדויות"),
    "sources": ("Sources and qualifications", "מקורות והסתייגויות"),
    "appearances": ("Appearances", "מופעים"),
    "unverified": ("[unverified]", "[לא אומת]"),
    "displayed_as": ("Displayed as", "מוצג כ"),
    "forms": ("Forms", "צורות"),
    "download_card": ("Download identity card (PDF)", "הורדת כרטיס זיהוי (PDF)"),
    "botanical": ("Botanical", "שם בוטני"),
    "family": ("Family", "משפחה"),
    "english": ("English", "אנגלית"),
    "modern_he": ("Modern Hebrew", "עברית מודרנית"),
    "arabic": ("Arabic", "ערבית"),
    "external_ids": ("External IDs", "מזהים חיצוניים"),
    "illustrative": ("Illustrative species.", "מין להמחשה."),
}


def ui(key, lang):
    pair = UI.get(key)
    if not pair:
        return key
    return pair[1 if lang == "he" else 0]
