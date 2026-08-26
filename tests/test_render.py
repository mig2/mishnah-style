"""Display phase 2: kb-render.py (static views on the KB)."""

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _util import DATA, SCRIPTS


class RenderCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = Path(tempfile.mkdtemp()) / "site"
        r = subprocess.run(
            [sys.executable, str(SCRIPTS / "kb-render.py"),
             "--data", str(DATA), "--out", str(cls.out)],
            capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        cls.r = r

    def read(self, rel):
        return (self.out / rel).read_text(encoding="utf-8")

    def test_all_pages_written(self):
        for rel in ("index.html", "people.html", "places.html", "plants.html",
                    "people/akiva.html", "places/tzippori.html", "plants/chitah.html"):
            with self.subTest(page=rel):
                self.assertTrue((self.out / rel).exists(), rel)

    def test_home_links_to_aggregates(self):
        home = self.read("index.html")
        for agg in ("people.html", "places.html", "plants.html"):
            self.assertIn(f"href='{agg}'", home)

    def test_person_page_has_name_and_deep_link(self):
        page = self.read("people/akiva.html")
        self.assertIn("רבי עקיבא", page)
        # appearance resolves to the canonical masechet anchor, correct relative depth
        self.assertIn("../../../masechot/brachot.html#mishna-9-5", page)

    def test_plant_page_shows_candidate_with_source(self):
        page = self.read("plants/chitah.html")
        self.assertIn("Triticum aestivum", page)
        self.assertIn("feliks", page)          # candidate source visible (dissent stays visible)
        self.assertIn("../../../masechot/kilayim.html#mishna-1-1", page)

    def test_place_page_has_coordinate_and_osm(self):
        page = self.read("places/tzippori.html")
        self.assertIn("openstreetmap.org", page)
        self.assertIn("pleiades", page)

    def test_aggregate_links_to_entity_pages(self):
        self.assertIn("people/akiva.html", self.read("people.html"))
        self.assertIn("plants/chitah.html", self.read("plants.html"))

    def test_nonentity_relationship_falls_back_to_slug(self):
        # akiva's teachers aren't entities yet -> rendered as bare slug, not a broken link
        page = self.read("people/akiva.html")
        self.assertIn("eliezer-b-hyrcanus", page)
        self.assertNotIn("people/eliezer-b-hyrcanus.html", page)


class LanguageViewCase(RenderCase):
    """The site offers an English view and a Hebrew view, not a mixture."""

    def en_view(self, page):
        """What an English reader actually sees: he-only blocks removed."""
        body = page.split("</style>")[1]
        return re.sub(r'<(span|div|tr|td|th)[^>]*class="he-only"[^>]*>.*?</\1>',
                      "", body, flags=re.S)

    def he_view(self, page):
        body = page.split("</style>")[1]
        return re.sub(r'<(span|div|tr|td|th)[^>]*class="en-only"[^>]*>.*?</\1>',
                      "", body, flags=re.S)

    def test_language_switch_present_and_defaults_to_english(self):
        page = self.read("plants/chitah.html")
        self.assertIn('id="lang-en" class="langsel" checked', page)
        self.assertIn('id="lang-he" class="langsel"', page)
        self.assertIn('<label for="lang-he">', page)

    def test_english_view_has_no_hebrew_prose(self):
        en = self.en_view(self.read("plants/chitah.html"))
        # the Hebrew adaptation of a botany field must not appear in the English view
        self.assertNotIn("עשב חד-שנתי זקוף", en)
        self.assertNotIn("שורשים סיביים ורדודים", en)

    def test_english_view_keeps_hebrew_names_and_quotes(self):
        en = self.en_view(self.read("plants/chitah.html"))
        self.assertIn("חיטה", en)                                    # term name
        self.assertIn("הַחִטִּים וְהַזּוּנִין", en)                          # Mishnah quote
        self.assertIn("חטים", en)                                    # variant forms

    def test_hebrew_view_has_no_english_prose(self):
        he = self.he_view(self.read("plants/chitah.html"))
        self.assertNotIn("An erect annual grass", he)
        self.assertNotIn("Fibrous, shallow", he)

    def test_hebrew_view_localises_labels_and_enums(self):
        he = self.he_view(self.read("plants/chitah.html"))
        for needle in ("תיאור בוטני", "צורת גידול", "חד-שנתי", "ודאית", "זיהוי"):
            self.assertIn(needle, he, needle)

    def test_enum_values_never_printed_raw_in_hebrew_view(self):
        he = self.he_view(self.read("plants/chitah.html"))
        self.assertNotIn(">annual<", he)
        self.assertNotIn(">species<", he)

    def test_card_link_only_when_a_card_exists(self):
        # karti is a stub with no generated card
        self.assertNotIn('href="../cards/', self.read("plants/karti.html"))

    def test_breadcrumb_resolves(self):
        # regression: SITE_FROM_ENTITY was ../../, one level too high
        page = self.read("plants/chitah.html")
        self.assertIn('href="../index.html"', page)


if __name__ == "__main__":
    unittest.main()
