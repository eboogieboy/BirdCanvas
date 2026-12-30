from datetime import date
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import compose
from art_style_rotation import FEATURE_LOOKUP, feature_at, choose_style
from art_scene_rotation import choose_scene, scene_contract


class SceneRotationTests(unittest.TestCase):
    def test_feature_frequency_variety_and_manual_selection(self):
        features = [feature_at(step) for step in range(45)]
        self.assertEqual([i for i, item in enumerate(features) if item], list(range(1, 45, 3)))
        self.assertEqual({item["name"] for item in features if item}, set(FEATURE_LOOKUP))
        for name, item in FEATURE_LOOKUP.items():
            self.assertEqual(choose_style([], preferred_style=name), item)

    def test_feature_preserves_the_pending_deck(self):
        daily = {"art_style": "Pop art", "style_deck": ["Watercolour", "Linocut"]}
        self.assertEqual(choose_style([daily, {"art_style": "Card night"}]), choose_style([daily]))

    def test_compositions_and_settings_move_independently(self):
        history = []
        pairs = set()
        for _ in range(7 * 8):
            scene = choose_scene(history, today=date(2027, 2, 1), allow_prop=False)
            self.assertNotIn((scene["composition"], scene["setting"]), pairs)
            pairs.add((scene["composition"], scene["setting"]))
            history.append({"edition": "daily", "scene_rotation": scene})
        self.assertEqual(len(pairs), 56)

    def test_cooldown_counts_calendar_days_and_ignores_manual_tests(self):
        history = [
            {"date": "2027-02-01", "scene_rotation": {"step": 2, "prop": "birdbath"}},
            {"date": "2027-02-25", "edition": "style_test",
             "scene_rotation": {"step": 8, "prop": "cold frame"}},
        ]
        before = choose_scene(history, today=date(2027, 3, 2), allow_prop=True)
        self.assertEqual(before["step"], 3)
        self.assertIn("birdbath", before["blocked_props"])
        self.assertNotIn("cold frame", before["blocked_props"])
        self.assertNotEqual(before["prop"], "birdbath")
        after = choose_scene(history, today=date(2027, 3, 3), allow_prop=True)
        self.assertNotIn("birdbath", after["blocked_props"])

    def test_recent_cold_frame_is_explicitly_excluded(self):
        scene = choose_scene([], today=date(2026, 12, 19), allow_prop=False)
        self.assertIn("cold frame", scene["blocked_props"])
        self.assertIn("Allow purposeful man-made objects", scene_contract(scene))
        self.assertIn("cold frame", scene_contract(scene))

    def test_compose_passes_scene_to_both_models_and_saves_deck_on_review_error(self):
        brief = {}
        direction = {"brief": brief, "image_prompt": "Existing details.",
                     "movement_options": [], "selected_movement": {}}
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(compose, "HISTORY_FILE", Path(temp) / "history.json"),
            patch.object(compose, "save_image"),
            patch.object(compose.generation_ai, "select_featured_birds",
                         return_value=(["Robin", "Blackbird"], "")),
            patch.object(compose.generation_ai, "create_bird_plan", return_value=[]),
            patch.object(compose.generation_ai, "create_art_direction", return_value=direction) as plan,
            patch.object(compose.generation_ai, "generate_image", return_value=b"image") as image,
            patch.object(compose.generation_ai, "review_artwork", side_effect=ValueError("test")),
        ):
            result = compose.compose(birds=["Robin", "Blackbird"], excluded_terms=[])
            row = compose.load_creative_history()[0]
            compose.compose(birds=["Robin"], excluded_terms=[], edition="style_test",
                            style_override="Card night")
            self.assertIn("teapot", image.call_args.args[0])
            self.assertNotIn("scene_rotation", compose.load_creative_history()[-1])
            compose.compose(birds=["Robin"], excluded_terms=[])
            self.assertIn("upside-down book", plan.call_args.kwargs["visual_plan"])
            self.assertIn("upside-down book", image.call_args.args[0])
            self.assertEqual(compose.load_creative_history()[-1]["scene_rotation"]["variety_step"], 1)
        self.assertEqual(result["birds"], ["Robin", "Blackbird"])
        self.assertIn(plan.call_args.kwargs["visual_plan"], image.call_args.args[0])
        self.assertTrue(row["style_deck"])
        self.assertEqual(row["scene_rotation"]["step"], 0)
        self.assertNotIn(row["art_style"], row["style_deck"])
