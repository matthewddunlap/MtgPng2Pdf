"""
Unit tests for MtgPng2Pdf's skin map support (campaign C1) — the repo's
first test suite.  Run with:

    python3 -m unittest test_skin_map -v
    # or
    python3 test_skin_map.py
"""

import json
import os
import tempfile
import unittest

from skin_map import SkinMapError, load_skin_map, normalize_name, resolve_skin


# --------------------------------------------------------------------------
# normalize_name
# --------------------------------------------------------------------------
class TestNormalizeName(unittest.TestCase):
    def test_lowercases_and_strips(self):
        self.assertEqual(normalize_name("  SOL RING  "), "sol ring")

    def test_strips_accents(self):
        self.assertEqual(normalize_name("Ghazbán Ogre"), "ghazban ogre")

    def test_nfkd_compatibility(self):
        self.assertEqual(normalize_name("ﬁre Bolt"), "fire bolt")

    def test_preserves_spaces_and_punctuation(self):
        self.assertEqual(normalize_name("Ka-Zar & Zabu"), "ka-zar & zabu")

    def test_non_string_input(self):
        self.assertEqual(normalize_name(123), "123")


# --------------------------------------------------------------------------
# load_skin_map
# --------------------------------------------------------------------------
def valid_map():
    return {
        "Sol Ring": {
            "default": {"title": "Arc Reactor", "flavor": "Power, in a jar."},
            "sets": {"lea": {"title": "Arc Reactor LEA"}},
        },
        "Serra Angel": {"default": {"title": "Jean Grey"}},
        "Llanowar Elves": {"sets": {"sld": {"title": "Wakandan Guard"}}},
    }


class TestLoadSkinMap(unittest.TestCase):
    def _load(self, obj):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f)
        try:
            return load_skin_map(path)
        finally:
            os.unlink(path)

    def test_valid_map(self):
        m = self._load(valid_map())
        self.assertEqual(set(m), {"sol ring", "serra angel", "llanowar elves"})
        self.assertEqual(m["sol ring"]["default"]["title"], "Arc Reactor")
        self.assertEqual(m["sol ring"]["sets"]["lea"]["title"], "Arc Reactor LEA")
        # Sets-only entry: default is None.
        self.assertIsNone(m["llanowar elves"]["default"])
        self.assertEqual(m["llanowar elves"]["sets"]["sld"]["title"], "Wakandan Guard")

    def test_set_codes_normalized_to_lower(self):
        m = self._load({"Sol Ring": {"sets": {"LEA": {"title": "X"}}}})
        self.assertIn("lea", m["sol ring"]["sets"])

    def test_title_stripped(self):
        m = self._load({"Sol Ring": {"default": {"title": "  Arc Reactor "}}})
        self.assertEqual(m["sol ring"]["default"]["title"], "Arc Reactor")

    def test_missing_file(self):
        with self.assertRaises(SkinMapError):
            load_skin_map("/nonexistent/skin_map.json")

    def test_not_json(self):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w") as f:
            f.write("{ not json")
        try:
            with self.assertRaises(SkinMapError):
                load_skin_map(path)
        finally:
            os.unlink(path)

    def test_top_level_must_be_object(self):
        with self.assertRaises(SkinMapError):
            self._load([{"Sol Ring": {}}])

    def test_empty_object(self):
        with self.assertRaises(SkinMapError):
            self._load({})

    def test_entry_not_object(self):
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": "Arc Reactor"})

    def test_entry_needs_default_or_sets(self):
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": {"foo": 1}})

    def test_skin_not_object(self):
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": {"default": "Arc Reactor"}})

    def test_title_required(self):
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": {"default": {}}})

    def test_title_empty(self):
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": {"default": {"title": "   "}}})

    def test_title_not_string(self):
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": {"default": {"title": 42}}})

    def test_unknown_skin_field(self):
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": {"default": {"title": "X", "bogus": 1}}})

    def test_flavor_non_string(self):
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": {"default": {"title": "X", "flavor": [1]}}})

    # rules_text (D2a): accepted for ccAutomator map compatibility, validated
    # like D1 (present => non-empty non-whitespace string), ignored for PDF.
    def test_rules_text_accepted(self):
        m = self._load({"Sol Ring": {"default": {
            "title": "Arc Reactor",
            "rules_text": "Arc Reactor deals 3 damage to any target.",
        }}})
        self.assertEqual(
            m["sol ring"]["default"]["rules_text"],
            "Arc Reactor deals 3 damage to any target.")
        # Resolution is unchanged: the skin still resolves by title.
        self.assertEqual(resolve_skin(m["sol ring"], None)["title"], "Arc Reactor")

    def test_rules_text_stripped(self):
        m = self._load({"Sol Ring": {"default": {
            "title": "Arc Reactor", "rules_text": "  Deals 3 damage.  "}}})
        self.assertEqual(m["sol ring"]["default"]["rules_text"], "Deals 3 damage.")

    def test_rules_text_on_sets_skin(self):
        m = self._load({"Sol Ring": {"sets": {"lea": {
            "title": "Arc Reactor LEA", "rules_text": "Deals 3."}}}})
        self.assertEqual(m["sol ring"]["sets"]["lea"]["rules_text"], "Deals 3.")

    def test_rules_text_empty_rejected(self):
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": {"default": {"title": "X", "rules_text": ""}}})

    def test_rules_text_whitespace_rejected(self):
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": {"default": {"title": "X", "rules_text": "   "}}})

    def test_rules_text_non_string_rejected(self):
        for bad in (42, None, ["x"], {"t": 1}):
            with self.assertRaises(SkinMapError, msg=repr(bad)):
                self._load({"Sol Ring": {"default":
                                         {"title": "X", "rules_text": bad}}})

    def test_arts_empty_or_non_list(self):
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": {"default": {"title": "X", "arts": []}}})
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": {"default": {"title": "X", "arts": "a.png"}}})

    def test_sets_not_object_or_empty(self):
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": {"sets": ["lea"]}})
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": {"sets": {}}})

    def test_invalid_set_codes(self):
        for bad in ("1", "abcdef", "ab cd"):
            with self.assertRaises(SkinMapError, msg=bad):
                self._load({"Sol Ring": {"sets": {bad: {"title": "X"}}}})

    def test_duplicate_normalized_keys(self):
        with self.assertRaises(SkinMapError):
            self._load({"Sol Ring": {"default": {"title": "A"}},
                        "sol ring": {"default": {"title": "B"}}})


# --------------------------------------------------------------------------
# resolve_skin
# --------------------------------------------------------------------------
class TestResolveSkin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(valid_map(), f)
        cls.map = load_skin_map(path)
        os.unlink(path)

    def test_default(self):
        self.assertEqual(resolve_skin(self.map["sol ring"], None)["title"], "Arc Reactor")

    def test_sets_pin_hit(self):
        self.assertEqual(resolve_skin(self.map["sol ring"], "lea")["title"], "Arc Reactor LEA")
        self.assertEqual(resolve_skin(self.map["sol ring"], "LEA")["title"], "Arc Reactor LEA")

    def test_sets_pin_miss_falls_back_to_default(self):
        self.assertEqual(resolve_skin(self.map["sol ring"], "m10")["title"], "Arc Reactor")

    def test_sets_only_no_pin_is_none(self):
        self.assertIsNone(resolve_skin(self.map["llanowar elves"], None))

    def test_sets_only_pin_miss_is_none(self):
        self.assertIsNone(resolve_skin(self.map["llanowar elves"], "lea"))

    def test_entry_none_is_none(self):
        self.assertIsNone(resolve_skin(None, None))
        self.assertIsNone(resolve_skin(None, "lea"))


# --------------------------------------------------------------------------
# process_deck_list with and without a skin map
# --------------------------------------------------------------------------
from card_processing import process_deck_list
from image_handler import ImageSource
from parsing_utils import parse_variant_filename


def make_cards_map(filenames):
    all_cards = {}
    for filename in filenames:
        key, _, _ = parse_variant_filename(filename)
        all_cards.setdefault(key, []).append(ImageSource(f"/fake/{filename}"))
    return all_cards


def run_deck(deck_text, filenames, skin_map=None):
    fd, path = tempfile.mkstemp(suffix=".dek")
    with os.fdopen(fd, "w") as f:
        f.write(deck_text)
    try:
        images, missing, manifest = process_deck_list(
            path, make_cards_map(filenames),
            False,          # skip_basic_land
            True,           # skip_tokens
            set(),          # token_sets
            None, "prefer", # basic land sets
            None, "prefer", # spell sets
            None, None,     # exclusions
            {},             # overrides
            False,          # debug
            skin_map=skin_map,
        )
        return images, missing, manifest
    finally:
        os.unlink(path)


def sol_ring_map():
    fd, path = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump({
            "Sol Ring": {
                "default": {"title": "Arc Reactor"},
                "sets": {"lea": {"title": "Arc Reactor LEA"}},
            },
            "Memory Lapse": {
                "default": {"title": "Time Heist"},
                "sets": {"m10": {"title": "Time Heist M10"}},
            },
            "Llanowar Elves": {"sets": {"sld": {"title": "Wakandan Guard"}}},
        }, f)
    return path


class TestProcessDeckListSkinMap(unittest.TestCase):
    def test_without_map_unchanged(self):
        images, missing, _ = run_deck("2 Sol Ring\n", ["sol-ring_lea_269.png"], None)
        self.assertEqual(len(images), 2)
        self.assertEqual(missing, [])

    def test_themed_line_remapped_via_default(self):
        path = sol_ring_map()
        try:
            m = load_skin_map(path)
            images, missing, manifest = run_deck(
                "2 Sol Ring\n", ["arc-reactor_lea_269.png"], m)
            self.assertEqual(len(images), 2)
            self.assertEqual(missing, [])
            self.assertEqual(manifest["Deck"]["Arc Reactor"]["arc-reactor_lea_269.png"], 2)
        finally:
            os.unlink(path)

    def test_unskinned_line_unchanged(self):
        path = sol_ring_map()
        try:
            m = load_skin_map(path)
            images, missing, _ = run_deck(
                "2 Sol Ring\n1 Lightning Bolt\n",
                ["arc-reactor_lea_269.png", "arc-reactor_lea_269.png",
                 "lightning-bolt_m10_12.png"],
                m)
            self.assertEqual(len(images), 3)
            self.assertEqual(missing, [])
        finally:
            os.unlink(path)

    def test_set_pin_selects_sets_skin(self):
        path = sol_ring_map()
        try:
            m = load_skin_map(path)
            images, missing, _ = run_deck(
                "1 Memory Lapse | M10 | 12\n",
                ["time-heist-m10_m10_12.png"],
                m)
            self.assertEqual(len(images), 1)
            self.assertEqual(missing, [])
        finally:
            os.unlink(path)

    def test_count_set_num_preserved(self):
        path = sol_ring_map()
        try:
            m = load_skin_map(path)
            # Fully-specific request (SET + NUM) must hit the pinned print
            # of the SKIN title — proves count/SET/NUM survive the remap.
            images, missing, _ = run_deck(
                "2 Memory Lapse (M10) 12\n",
                # The sets-pin skin title is "Time Heist M10" -> key
                # 'time-heist-m10'; the PNG must carry that name.
                ["time-heist-m10_m10_12.png", "time-heist-m10_m10_12.png"],
                m)
            self.assertEqual(len(images), 2)
            self.assertEqual(missing, [])
        finally:
            os.unlink(path)

    def test_sets_only_no_pin_passes_through_original(self):
        path = sol_ring_map()
        try:
            m = load_skin_map(path)
            # 'Llanowar Elves' has only a per-set skin and the line is
            # unpinned -> no skin -> original name is looked up.
            images, missing, _ = run_deck(
                "1 Llanowar Elves\n", ["llanowar-elves_sld_11.png"], m)
            self.assertEqual(len(images), 1)
            self.assertEqual(missing, [])
        finally:
            os.unlink(path)

    def test_rules_text_in_map_is_ignored_for_remapping(self):
        # D2a: a map carrying rules_text must drive the themed-PDF path
        # exactly like a map without it — the field is accepted, unused.
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"Sol Ring": {"default": {
                "title": "Arc Reactor",
                "rules_text": "Arc Reactor deals 3 damage to any target.",
            }}}, f)
        try:
            m = load_skin_map(path)
            images, missing, manifest = run_deck(
                "2 Sol Ring\n", ["arc-reactor_lea_269.png"], m)
            self.assertEqual(len(images), 2)
            self.assertEqual(missing, [])
            self.assertEqual(manifest["Deck"]["Arc Reactor"]["arc-reactor_lea_269.png"], 2)
        finally:
            os.unlink(path)

    def test_headings_and_comments_untouched(self):
        path = sol_ring_map()
        try:
            m = load_skin_map(path)
            deck = (
                "# my themed deck\n"
                "2 Sol Ring\n"
                "Sideboard\n"
                "1 Memory Lapse\n"
            )
            images, missing, manifest = run_deck(
                deck,
                ["arc-reactor_lea_269.png"] * 2 + ["time-heist_m10_12.png"],
                m)
            self.assertEqual(len(images), 3)
            self.assertEqual(missing, [])
            self.assertEqual(manifest["Deck"]["Arc Reactor"]["arc-reactor_lea_269.png"], 2)
            self.assertEqual(manifest["Sideboard"]["Time Heist"]["time-heist_m10_12.png"], 1)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
