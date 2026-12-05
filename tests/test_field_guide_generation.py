import io
import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from PIL import Image
import bird_catalog
import field_guide_generation as guide


class FieldGuideTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.now = datetime(2026, 12, 5, 13, 0, tzinfo=ZoneInfo("Europe/London"))
        for name, value in (("STATE", self.root / "state.json"), ("LOCK", self.root / "lock")):
            p = patch.object(guide, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = patch.dict(os.environ, {"OPENAI_API_KEY": "test",
                                    "BIRDCANVAS_FIELD_GUIDE_AUTO": "true",
                                    "BIRDCANVAS_FIELD_GUIDE_DAILY_LIMIT": "2",
                                    "BIRDCANVAS_FIELD_GUIDE_MIN_CONFIDENCE": "0.8"})
        p.start()
        self.addCleanup(p.stop)

    def test_catalogue_preserves_highest_confidence(self):
        path = self.root / "catalog.json"
        bird = {"name": "Robin", "scientific_name": "Erithacus rubecula",
                "first_heard": "2026-12-05T12:00:00+00:00",
                "last_heard": "2026-12-05T12:00:00+00:00"}
        bird_catalog.record_birds([{**bird, "max_confidence": 0.94}], path=path)
        bird_catalog.record_birds([{**bird, "max_confidence": 0.51}], path=path)
        self.assertEqual(next(iter(json.loads(path.read_text())["birds"].values()))["max_confidence"], 0.94)

    def test_rate_limit_and_confidence(self):
        birds = {"low": {"name": "Robin", "scientific_name": "Erithacus rubecula", "max_confidence": 0.6},
                 "a": {"name": "Brambling", "scientific_name": "Fringilla montifringilla", "max_confidence": 0.92},
                 "b": {"name": "Gadwall", "scientific_name": "Mareca strepera", "max_confidence": 0.91},
                 "c": {"name": "Wren", "scientific_name": "Troglodytes troglodytes", "max_confidence": 0.9}}
        with patch.object(guide, "_scan"), patch.object(guide.bird_catalog, "_load", return_value={"birds": birds}), \
             patch.object(guide, "_eligible", return_value=True), patch.object(guide, "_generate", return_value=True) as gen:
            self.assertEqual(guide.run(self.now)["name"], "Brambling")
            self.assertEqual(guide.run(self.now)["name"], "Gadwall")
            self.assertEqual(guide.run(self.now)["status"], "daily_limit")
            self.assertEqual(gen.call_count, 2)

    def test_failed_review_never_publishes(self):
        buffer = io.BytesIO()
        Image.new("RGB", (1024, 1024), "white").save(buffer, "PNG")
        with patch.object(guide.generation_ai, "generate_image", return_value=buffer.getvalue()), \
             patch.object(guide, "_verify", return_value=False), \
             patch.object(guide.bird_images, "_default_paths") as paths:
            with self.assertRaises(ValueError):
                guide._generate("Brambling", "Fringilla montifringilla")
            paths.assert_not_called()

    def test_existing_override_is_protected(self):
        with patch.object(guide.bird_images, "_override_info", return_value={"status": "ready"}), \
             patch.object(guide.bird_images, "_default_info") as default:
            self.assertFalse(guide._eligible("Brambling", "Fringilla montifringilla", manual=True))
            default.assert_not_called()

    def test_publish_validated_square_image(self):
        buffer = io.BytesIO()
        Image.new("RGB", (1024, 1024), "white").save(buffer, "PNG")
        destination = self.root / "bird.jpg"
        metadata = self.root / "bird.json"
        with patch.object(guide.generation_ai, "generate_image", return_value=buffer.getvalue()), \
             patch.object(guide, "_verify", return_value=True), \
             patch.object(guide, "_eligible", return_value=True), \
             patch.object(guide.bird_images, "_default_paths", return_value=(destination, metadata)):
            self.assertTrue(guide._generate("Brambling", "Fringilla montifringilla"))
            with Image.open(destination) as image:
                self.assertEqual(image.size, (600, 600))
            self.assertFalse(guide._generate("Brambling", "Fringilla montifringilla"))
        self.assertTrue(json.loads(metadata.read_text())["auto_generated"])


    def test_manual_failure_remains_queued_and_can_retry(self):
        from datetime import timedelta
        name, scientific = "Brambling", "Fringilla montifringilla"
        key = guide._identity(name, scientific)
        guide._save({"manual": {key: {"name": name, "scientific_name": scientific}}})
        with patch.object(guide, "_eligible", return_value=True), \
             patch.object(guide, "_generate", side_effect=[guide.VerificationFailed("review"), True]) as gen:
            self.assertEqual(guide.run(self.now)["status"], "failed")
            self.assertIn(key, guide._load()["manual"])
            self.assertEqual(guide._load()["attempts"][key]["error_type"], "VerificationFailed")
            self.assertEqual(guide.run(self.now)["status"], "nothing_due")
            self.assertEqual(guide.run(self.now + timedelta(minutes=15))["status"], "published")
            self.assertNotIn(key, guide._load()["manual"])
            self.assertEqual(gen.call_count, 2)

    def test_missing_api_key_is_visible_without_spend(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            self.assertEqual(guide.run(self.now)["status"], "no_api_key")
        self.assertEqual(guide._load()["last_result"], "no_api_key")
        self.assertEqual(guide._load()["used"], 0)
