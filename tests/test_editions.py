import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

import almanac
import artwork_store
import production_pipeline as pipeline
from editions import gallery_title, coastal_scene, occasion


class Editions(unittest.TestCase):
    def test_old_titles_keep_manual_names(self):
        m = dict(title="Garden Birds — 22 Dec–23 Dec 2026", observation_date="2026-12-23")
        self.assertEqual(gallery_title(m), "Into the Blue")
        self.assertEqual(gallery_title(dict(m, title_edited=True)), m["title"])
        self.assertEqual(gallery_title(dict(m, collection="custom")), m["title"])
        self.assertEqual(gallery_title(dict(m, title="My own title")), "My own title")

    def test_titles_respect_names_already_in_use(self):
        from editions import distinct_title
        taken = {"blue shadows"}
        for _ in range(12):
            result = distinct_title("Blue Shadows", ["Robin"], taken)
            self.assertNotIn(result.casefold(), taken)
            taken.add(result.casefold())

    def test_rotation(self):
        state = dict(coast_count=1, coast_date="2026-12-29")
        self.assertFalse(coastal_scene(state, date(2027,1,11)))
        self.assertIn("Lighthouse", coastal_scene(state, date(2027,1,12))["place"])

    def test_milestones(self):
        args = [date(2027,4,1), date(2027,4,2), ["Robin"], [], {"Blue Tit"}]
        self.assertIsNone(occasion({}, *args))
        args[3] = ["Robin"]
        self.assertEqual(occasion({}, *args)[0], "First Encounter")
        self.assertIsNone(occasion({"special_attempt":"2027-03-28"}, *args))
        args[-1] = {str(n) for n in range(99)}
        self.assertEqual(occasion({}, *args)[0], "A Hundred Visitors")
        self.assertEqual(occasion({},date(2027,3,19),date(2027,3,21),[],[],set())[0], "Spring Equinox")

    def test_special_is_archived_once_and_current_untouched(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            image = path / "source.png"
            image.write_bytes(b"sample")
            now = datetime(2027,3,20,4,tzinfo=pipeline.LOCAL)
            with (patch.object(pipeline, "ARCHIVE_DIR",path),
                  patch.object(artwork_store, "ARCHIVE_DIR",path),
                  patch.object(artwork_store, "CURRENT_DIR",path/"current"),
                  patch.object(pipeline, "STATE_FILE",path/"state.json"),
                  patch.object(artwork_store, "create_gallery_presentation",side_effect=lambda src,dst,style: dst.touch() or {}),
                  patch("gallery_library.build_library"),
                  patch.object(pipeline,"compose",return_value=dict(birds=["Robin"],brief={},output=str(image))) as call):
                manifest = artwork_store.publish_artwork(image,"2027-03-20",["Robin"],{})
                original = (path/"current"/"manifest.json").read_bytes()
                state = {}
                pipeline._queue_special(state,manifest,date_time(19),now)
                pipeline._publish_special(state,{"excluded_birds":[]},now)
                self.assertEqual(state.get("special_count"),1,state)
                self.assertNotIn("special_queue",pipeline.load_state())
                self.assertEqual(call.call_args.kwargs["commission"]["event"],"Spring Equinox")
                self.assertEqual(original,(path/"current"/"manifest.json").read_bytes())
                special = next(path.glob("*special*/manifest.json"))
                self.assertEqual(json.loads(special.read_text())["generation_frequency"],"special")

    def test_seen_and_heard_separate(self):
        with (patch.object(almanac.board,"_observation_start",return_value=date(2027,3,19)),
              patch.object(almanac.board,"_cached_day",side_effect=[None,{"morning":"06:12","species":[{"name":"Robin","detections":3}]}]),
              patch.object(almanac.board,"_request_missing") as queue,
              patch.object(almanac,"list_sightings",return_value=[{"name":"Eurasian Robin","seen_at":"2027-03-19T10:00"}])):
            data=almanac.almanac(date_time(20))
            queue.assert_called_once_with([date(2027,3,19)])
            self.assertEqual(data["birds"],[dict(name="Robin",heard={"2027-03-20":3},seen=["2027-03-19"])])
            self.assertEqual(data["days"],{"2027-03-20":"06:12"})


def date_time(day):
    return datetime(2027,3,day,4,tzinfo=pipeline.LOCAL)
