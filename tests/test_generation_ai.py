import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))

import generation_ai


class GenerationAITests(unittest.TestCase):
    def setUp(self):
        generation_ai.reset_usage()

    def test_creative_model_upgrade_and_existing_overrides(self):
        self.assertEqual(generation_ai._resolve_creative_model(None), "gpt-6.1-sol")
        self.assertEqual(generation_ai._resolve_creative_model(""), "gpt-6.1-sol")
        self.assertEqual(
            generation_ai._resolve_creative_model("gpt-5.6-sol"),
            "gpt-6.1-sol",
        )
        self.assertEqual(
            generation_ai._resolve_creative_model("custom-creative-model"),
            "custom-creative-model",
        )

    def test_image_model_upgrade_and_existing_overrides(self):
        for legacy in (None, "", "gpt-image-2", "gpt-image-2-2026-04-21"):
            with self.subTest(legacy=legacy):
                self.assertEqual(
                    generation_ai._resolve_image_model(legacy),
                    "gpt-image-2.6-sunburst",
                )
        self.assertEqual(
            generation_ai._resolve_image_model("gpt-image-2.6-flare"),
            "gpt-image-2.6-flare",
        )
        self.assertEqual(
            generation_ai._resolve_image_model("custom-image-model"),
            "custom-image-model",
        )

    def test_image_generation_uses_resolved_model_and_existing_render_settings(self):
        import base64

        expected_image = b"test-png-bytes"
        response = SimpleNamespace(
            data=[SimpleNamespace(b64_json=base64.b64encode(expected_image).decode("ascii"))],
            usage=None,
        )
        calls = []
        client = SimpleNamespace(
            images=SimpleNamespace(generate=lambda **kwargs: calls.append(kwargs) or response)
        )
        with patch.object(generation_ai, "_client", return_value=client):
            image = generation_ai.generate_image(
                "A blackbird in a gallery print",
                size="1024x1536",
                quality="medium",
            )

        self.assertEqual(image, expected_image)
        self.assertEqual(calls, [{
            "model": generation_ai.IMAGE_MODEL,
            "prompt": "A blackbird in a gallery print",
            "size": "1024x1536",
            "quality": "medium",
        }])
        self.assertEqual(
            generation_ai.usage_snapshot()[0]["model"],
            generation_ai.IMAGE_MODEL,
        )

    def test_model_roles_remain_separate(self):
        profile = generation_ai.model_profile()
        self.assertEqual(profile["creative_model"], generation_ai.CREATIVE_MODEL)
        self.assertEqual(profile["utility_model"], generation_ai.UTILITY_MODEL)
        self.assertEqual(profile["image_model"], generation_ai.IMAGE_MODEL)
        self.assertEqual(profile["creative_reasoning"], "low")

    def test_feature_selection_uses_cheap_model_and_no_reasoning(self):
        reply = SimpleNamespace(
            output_text=json.dumps({
                "birds": ["Curlew", "Blackbird"],
                "reason": "Strong contrast.",
            }),
            usage=SimpleNamespace(model_dump=lambda: {"input_tokens": 10, "output_tokens": 5}),
        )
        calls = []

        def create(**kwargs):
            calls.append(kwargs)
            return reply

        client = SimpleNamespace(responses=SimpleNamespace(create=create))
        with patch.object(generation_ai, "_client", return_value=client):
            selected, _ = generation_ai.select_featured_birds(
                ["Curlew", "Blackbird", "Robin"],
                history=[],
            )

        self.assertEqual(selected, ["Curlew", "Blackbird"])
        self.assertEqual(calls[0]["model"], generation_ai.UTILITY_MODEL)
        self.assertEqual(calls[0]["reasoning"], {"effort": "none"})

    def test_recognition_guide_is_reused_from_local_cache(self):
        reply = SimpleNamespace(
            output_text=json.dumps({
                "birds": [{
                    "species": "Robin",
                    "art_cue": "compact warm-breasted form with alert upright posture",
                    "recognition_cues": ["orange-red breast", "small rounded brown form"],
                    "avoid_confusions": ["avoid a finch-like bill"],
                }]
            }),
            usage=None,
        )
        calls = []
        client = SimpleNamespace(
            responses=SimpleNamespace(create=lambda **kwargs: calls.append(kwargs) or reply)
        )

        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder) / "bird-cache.json"
            with patch.object(generation_ai, "_client", return_value=client):
                first = generation_ai.create_bird_plan(["Robin"], cache_path=cache)
                second = generation_ai.create_bird_plan(["Robin"], cache_path=cache)

        self.assertEqual(len(calls), 1)
        self.assertEqual(first, second)
        self.assertIn("orange-red breast", second[0]["recognition_cues"])

    def test_creative_direction_forces_requested_subject_balance(self):
        reply = SimpleNamespace(
            output_text=json.dumps({
                "movement_options": [{
                    "name": "Architectural Quiet",
                    "creative_direction": "Interior-led composition",
                    "materials": "wood and glass",
                    "composition": "vertical room study",
                    "why_it_is_distinct": "environment first",
                }],
                "selected_index": 1,
                "selection_reason": "Best contrast.",
                "brief": {
                    "collection": "Room and Wing",
                    "style": "material interior study",
                    "style_guidance": "Keep the room dominant.",
                    "curator_notes": "",
                    "mood": "quiet",
                    "visual_language": "architectural",
                    "palette": "muted",
                    "composition": "vertical",
                    "subject_balance": "wrong-value",
                    "bird_integration": "birds integrated into the room",
                    "materials": "wood and glass",
                    "visual_focus": "light and structure",
                    "hero_birds": [],
                    "supporting_birds": ["Robin"],
                    "avoid": [],
                },
                "creative_dna": {"dominant_family": "interior"},
                "image_prompt": "Create a quiet architectural interior with one transformed robin.",
            }),
            usage=None,
        )
        client = SimpleNamespace(responses=SimpleNamespace(create=lambda **kwargs: reply))
        plan = [{
            "index": 1,
            "species": "Robin",
            "art_cue": "compact warm-breasted form",
            "recognition_cues": ["orange breast"],
            "avoid_confusions": [],
        }]
        with patch.object(generation_ai, "_client", return_value=client):
            result = generation_ai.create_art_direction(
                ["Robin"],
                plan,
                history=[],
                season="autumn",
                edition="twice_weekly",
                observation_window="test",
                subject_balance="environment-led",
            )

        self.assertEqual(result["brief"]["subject_balance"], "environment-led")

    def test_art_direction_preserves_style_and_grounded_authenticity_on_fallback(self):
        plan = [{
            "species": "Blackbird",
            "art_cue": "dark compact silhouette",
        }]
        with patch.object(
            generation_ai,
            "_responses_create",
            return_value=SimpleNamespace(output_text="{}"),
        ) as create:
            result = generation_ai.create_art_direction(
                ["Blackbird"],
                plan,
                history=[],
                season="autumn",
                edition="daily",
                observation_window="test",
                subject_balance="subtle-wildlife",
                art_style={
                    "name": "Pop art",
                    "guidance": "Strong graphic shapes and exuberant print colour.",
                    "family": "modern_graphic",
                },
            )

        director_input = create.call_args.kwargs["input"]
        self.assertIn("REQUIRED ARTISTIC MEDIUM: Pop art", director_input)
        self.assertIn("Authenticity and restraint", director_input)
        self.assertIn("not photorealism", director_input.lower())
        self.assertIn("not posed", director_input)
        self.assertIn("MANDATORY FAMILY VISUAL CONTRACT", director_input)
        self.assertIn("photographic sky", director_input)
        self.assertIn("graphic", result["brief"]["art_family"])
        self.assertEqual(result["brief"]["art_style"], "Pop art")
        self.assertEqual(result["brief"]["style"], "Pop art")
        self.assertIn("Pop art", result["selected_movement"]["name"])
        self.assertEqual(create.call_args.kwargs["model"], generation_ai.CREATIVE_MODEL)
        self.assertEqual(result["brief"]["subject_balance"], "subtle-wildlife")
        self.assertIn("Pop art", result["image_prompt"])
        self.assertIn("postcard montage", result["image_prompt"])
        self.assertIn("Blackbird", result["image_prompt"])

    def test_all_new_medium_families_reach_director_and_fallback(self):
        plan = [{"species": "Robin", "art_cue": "compact warm-breasted form"}]
        for family, name, required_term in (
            ("illustration_print", "Risograph", "PRINTMAKING"),
            ("material_sculptural", "Ceramic mural", "MATERIAL ART OBJECT"),
            ("textile_fibre", "Textile tapestry", "FIBRE ART"),
            ("photographic_process", "Cyanotype", "PHOTOGRAPHIC PROCESS"),
            ("kinetic_optical", "Op art", "OPTICAL/KINETIC"),
            ("digital_new_media", "Glitch collage", "COMPUTATIONAL ARTWORK"),
            ("decorative_heritage", "Art Nouveau", "HERITAGE DECORATIVE"),
            ("animation", "Cel-shaded anime", "HAND-DRAWN ANIMATION"),
            ("monochrome", "Black-and-white ink", "Strict MONOCHROME"),
        ):
            with self.subTest(family=family):
                with patch.object(
                    generation_ai,
                    "_responses_create",
                    return_value=SimpleNamespace(output_text="{}"),
                ) as mocked:
                    result = generation_ai.create_art_direction(
                        ["Robin"], plan, history=[], season="autumn",
                        edition="daily", observation_window="test",
                        subject_balance="subtle-wildlife",
                        art_style={
                            "name": name,
                            "guidance": "Distinct premium art medium.",
                            "family": family,
                        },
                    )
                director_input = mocked.call_args.kwargs["input"]
                self.assertIn(required_term, director_input)
                self.assertEqual(result["brief"]["art_family"], family)
                self.assertEqual(result["brief"]["art_style"], name)
                self.assertIn(name, result["image_prompt"])

    def test_retry_reuses_original_art_direction(self):
        base = "Original art direction."
        retry = generation_ai.build_retry_prompt(base, "- Curlew: missing.")
        self.assertTrue(retry.startswith(base))
        self.assertIn("same artwork", retry)
        self.assertIn("Curlew: missing", retry)


if __name__ == "__main__":
    unittest.main()
