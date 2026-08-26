"""Display phase 4: kb-card.py (bilingual plant identity cards).

Everything here is offline. The one end-to-end case pre-seeds the image cache
so no network fetch is attempted, and uses --html-only so no browser is needed.
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _util import DATA, SCRIPTS, load_script

card = load_script("kb_card", "kb-card.py")


def plant(**over):
    doc = {
        "slug": "test", "status": "enriched",
        "term": {"he": "חִטָּה", "en_common": "wheat"},
        "term_type": "species",
        "identification": {"confidence": "secure", "display_taxon": "Triticum aestivum"},
        "media": {"images": [{"url": "http://example.invalid/x.jpg",
                              "file": "x.jpg", "creator": "C", "license": "CC BY-SA 4.0"}]},
    }
    for k, v in over.items():
        if v is None:
            doc.pop(k, None)
        else:
            doc[k] = v
    return doc


class TestGate(unittest.TestCase):
    """Playbook refusals: the card must not be produced at all."""

    def test_indeterminate_is_refused(self):
        d = plant(identification={"confidence": "indeterminate"})
        self.assertTrue(any("indeterminate" in r for r in card.gate(d)))

    def test_unattributed_image_is_refused(self):
        d = plant(media={"images": [{"url": "http://x/y.jpg"}]})
        self.assertTrue(any("attributed image" in r for r in card.gate(d)))

    def test_missing_license_is_refused(self):
        d = plant(media={"images": [{"url": "http://x/y.jpg", "creator": "C"}]})
        self.assertTrue(any("attributed image" in r for r in card.gate(d)))

    def test_legacy_photo_url_does_not_satisfy_attribution(self):
        d = plant(media={"photo": "http://commons/whatever"})
        self.assertTrue(any("attributed image" in r for r in card.gate(d)))

    def test_fully_specified_plant_passes(self):
        self.assertEqual(card.gate(plant()), [])


class TestWarnings(unittest.TestCase):
    def test_unset_confidence_warns(self):
        d = plant(identification={"display_taxon": "X"})
        self.assertTrue(any("confidence is unset" in w for w in card.warnings_for(d)))

    def test_missing_hebrew_warns(self):
        d = plant(botany={"habit": {"en": "a grass"}})
        self.assertTrue(any("lack Hebrew" in w for w in card.warnings_for(d)))

    def test_bilingual_prose_does_not_warn(self):
        d = plant(botany={"habit": {"en": "a grass", "he": "עשב"}})
        self.assertFalse(any("lack Hebrew" in w for w in card.warnings_for(d)))

    def test_unverified_claim_warns(self):
        d = plant(identification={"confidence": "secure",
                                  "candidates": [{"value": {}, "source": "low", "confirmed": False}]})
        self.assertTrue(any("unverified" in w for w in card.warnings_for(d)))


class TestBidi(unittest.TestCase):
    """Playbook §7: Latin runs inside RTL must be isolated, punctuation included."""

    def test_foreign_isolates_only_in_rtl(self):
        self.assertIn("lat", card.foreign("L.", True))
        self.assertEqual(card.foreign("L.", False), "L.")

    def test_foreign_of_empty_is_empty(self):
        self.assertEqual(card.foreign("", True), "")

    def test_taxon_isolated_in_rtl(self):
        self.assertIn('class="lat"', card.taxon_html("Triticum aestivum", rtl=True))
        self.assertNotIn('class="lat"', card.taxon_html("Triticum aestivum", rtl=False))

    def test_english_claim_note_is_isolated_in_hebrew_half(self):
        # Regression: an un-isolated note rendered as ".Durum is the likelier ..."
        note = "Durum is the likelier candidate."
        d = plant(identification={
            "confidence": "secure", "display_taxon": "T. aestivum",
            "candidates": [
                {"value": {"taxon": "A"}, "source": "feliks", "note": note},
                {"value": {"taxon": "B"}, "source": "low"},
            ]})
        he = card.render_section(d, "he", [], card.HE)
        self.assertIn(f'<span class="lat">{note}</span>', he)
        en = card.render_section(d, "en", [], card.EN)
        self.assertIn(note, en)
        self.assertNotIn(f'<span class="lat">{note}</span>', en)


class TestLocalisation(unittest.TestCase):
    def test_term_type_localised(self):
        he = card.render_section(plant(), "he", [], card.HE)
        self.assertIn("מין", he)
        self.assertNotIn(">species<", he)

    def test_claim_confidence_localised(self):
        d = plant(identification={"confidence": "secure", "display_taxon": "X",
                                  "candidates": [{"value": {"taxon": "A"}, "confidence": "accepted"},
                                                 {"value": {"taxon": "B"}, "confidence": "probable"}]})
        he = card.render_section(d, "he", [], card.HE)
        self.assertIn("מקובל", he)
        self.assertIn("מסתבר", he)

    def test_mishnah_localised_in_hebrew(self):
        d = plant(evidence={"rabbinic": [{"value": {"work": "Mishnah", "ref": "kilayim 1:1"},
                                          "source": "sefaria"}]})
        self.assertIn("משנה", card.render_section(d, "he", [], card.HE))

    def test_english_title_is_capitalised(self):
        en = card.render_section(plant(), "en", [], card.EN)
        self.assertIn("<h1", en)
        self.assertIn("Wheat", en)


class TestDocument(unittest.TestCase):
    def test_english_precedes_hebrew(self):
        html = card.build_html(plant(), [])
        # anchor on the section tags: the CSS above them also contains dir="rtl"
        self.assertLess(html.index('<section dir="ltr"'), html.index('<section dir="rtl"'),
                        "playbook §7: English first, Hebrew second")

    def test_hebrew_half_is_page_broken(self):
        self.assertIn("pagebreak", card.build_html(plant(), []))

    def test_a4_page_size(self):
        self.assertIn("size: A4", card.build_html(plant(), []))

    def test_bilingual_text_selector(self):
        self.assertEqual(card.t({"en": "a", "he": "ב"}, "he"), "ב")
        self.assertEqual(card.t({"en": "a"}, "he"), "")
        self.assertEqual(card.t(None, "en"), "")


class TestEndToEnd(unittest.TestCase):
    """Real chitah.yaml -> HTML, offline."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _seed_cache(self):
        """Pre-place the image so fetch_image short-circuits before any network call."""
        import yaml
        doc = yaml.safe_load((DATA / "plants" / "chitah.yaml").read_text(encoding="utf-8"))
        img = (doc["media"]["images"])[0]
        cache = self.tmp / ".assets"
        cache.mkdir(parents=True, exist_ok=True)
        # 1x1 PNG is enough; the test asserts on markup, not pixels.
        (cache / img["file"]).write_bytes(bytes.fromhex(
            "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
            "0000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082"))
        return doc

    def test_generates_html_for_chitah(self):
        self._seed_cache()
        r = subprocess.run(
            [sys.executable, str(SCRIPTS / "kb-card.py"), "--slug", "chitah",
             "--data", str(DATA), "--out", str(self.tmp), "--html-only", "--json"],
            capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)["cards"][0]
        self.assertTrue(out["ok"], out)
        html = Path(out["html"]).read_text(encoding="utf-8")

        self.assertLess(html.index('<section dir="ltr"'), html.index('<section dir="rtl"'))
        self.assertIn("Triticum aestivum", html)
        self.assertIn("חיטה", html)           # Mishnaic name survives
        self.assertIn("Ayotte", html)          # image attribution present (§6)
        self.assertIn("CC BY-SA 4.0", html)
        self.assertIn("Secure", html)
        self.assertIn("ודאית", html)           # confidence in both languages

    def test_refuses_missing_plant(self):
        r = subprocess.run(
            [sys.executable, str(SCRIPTS / "kb-card.py"), "--slug", "nosuchplant",
             "--data", str(DATA), "--out", str(self.tmp), "--html-only", "--json"],
            capture_output=True, text=True, timeout=60)
        out = json.loads(r.stdout)["cards"][0]
        self.assertFalse(out["ok"])
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
