"""Regression tests for the gallery's curated artistic-style rotation."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))

from art_style_rotation import STYLES, choose_style


class ArtStyleRotationTests(unittest.TestCase):
    def test_storybook_illustration_is_not_a_selectable_style(self):
        names = [name for name, _ in STYLES]
        self.assertNotIn("Storybook illustration", names)
        self.assertEqual(len(names), len(set(names)))

    def test_old_storybook_history_does_not_restore_removed_style(self):
        history = [
            {"art_style": "Pop art"},
            {"art_style": "Oil painting"},
            {"art_style": "Storybook illustration"},
        ]
        self.assertNotEqual(choose_style(history)["name"], "Storybook illustration")

    def test_new_families_add_styles_without_removing_existing_ones(self):
        from art_style_rotation import STYLE_FAMILIES
        self.assertEqual(len(STYLE_FAMILIES), 12)
        self.assertGreaterEqual(len(STYLES), 50)
        names = [name for name, _ in STYLES]
        for preserved in (
            "Pop art", "Oil painting", "Japanese woodblock", "Art Deco",
            "Stained glass", "Graphic novel", "Paper collage", "Surrealism",
            "Linocut", "Impressionism", "Folk art", "Geometric abstraction",
            "Playful cartoon", "Cel-shaded anime", "Black-and-white ink", "Charcoal drawing",
        ):
            self.assertIn(preserved, names)

    def test_deals_every_style_once_in_each_deck_across_restarts(self):
        from art_style_rotation import STYLE_NEIGHBOURS
        names = {name for name, _ in STYLES}
        previous = None
        for legacy in ("Pop art", "Linocut", "Oil painting", "Charcoal drawing"):
            history = [{"art_style": legacy, "edition": "daily"}]
            for _ in range(4):
                seen = set()
                for __ in range(len(names)):
                    choice = choose_style(history[-100:])
                    self.assertNotIn(choice["name"], seen)
                    seen.add(choice["name"])
                    if previous:
                        self.assertNotEqual(choice["family"], previous["family"])
                        neighbour = STYLE_NEIGHBOURS.get(choice["name"])
                        if neighbour:
                            self.assertNotEqual(neighbour, STYLE_NEIGHBOURS.get(previous["name"]))
                    previous = choice
                    history.append({"art_style": choice["name"], "edition": "daily",
                                    "style_deck": choice["style_deck"]})
                self.assertEqual(seen, names)
            previous = None

    def test_legacy_history_avoids_repeating_last_family(self):
        for name, _ in STYLES:
            prior = choose_style([], preferred_style=name)
            actual = choose_style([{"art_style": name, "edition": "daily"}])
            self.assertNotEqual(actual["family"], prior["family"])

    def test_manual_style_tests_do_not_advance_daily_rotation(self):
        daily = [
            {"art_style": "Pop art", "edition": "daily"},
            {"art_style": "Abstract expressionism", "edition": "daily"},
        ]
        preview = daily + [
            {"art_style": "Ceramic mural", "edition": "style_test"},
            {"art_style": "Cyanotype", "edition": "style_test", "style_deck": ["Photogram"]},
        ]
        self.assertEqual(choose_style(daily), choose_style(preview))

    def test_explicit_pop_art_and_geometric_abstraction(self):
        self.assertEqual(choose_style([], preferred_style="Pop art")["family"], "modern_graphic")
        self.assertEqual(
            choose_style([], preferred_style="Geometric abstraction")["family"],
            "abstract_experimental",
        )
        with self.assertRaises(ValueError):
            choose_style([], preferred_style="Storybook illustration")

    def test_all_selected_styles_remain_in_active_collection(self):
        history = []
        for _ in range(len(STYLES) * 2):
            selected = choose_style(history)["name"]
            self.assertIn(selected, {name for name, _ in STYLES})
            history.append({"art_style": selected})


if __name__ == "__main__":
    unittest.main()
