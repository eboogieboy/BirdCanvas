"""Rate-limited, verified field-guide illustrations; independent of daily art."""
from __future__ import annotations

import base64
import fcntl
import io
import json
import os
import re
import tempfile
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image
import bird_catalog
import bird_images
import generation_ai
from birdnet_go import detection_rows, _timestamp
from paths import DATA_DIR

LOCAL = ZoneInfo("Europe/London")
STATE = DATA_DIR / "field-guide-generation.json"
LOCK = DATA_DIR / "field-guide-generation.lock"
AI_ARTIST = bird_images.LOCAL_DEFAULT_ARTIST
MAX_ATTEMPTS = 3
RETRY_DELAY = timedelta(hours=6)


def _identity(name, scientific):
    return bird_catalog._key(name, scientific)


@contextmanager
def _locked():
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with LOCK.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("Field-guide generation is busy; try again shortly.") from error
        yield


def _load():
    if not STATE.exists():
        return {}
    value = json.loads(STATE.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Invalid field-guide generation state")
    return value


def _save(state):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=STATE.parent, delete=False, encoding="utf-8") as handle:
        temp = Path(handle.name)
        try:
            json.dump(state, handle, indent=2)
            handle.write("\n")
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(STATE)
    finally:
        temp.unlink(missing_ok=True)


def _enabled():
    return os.getenv("BIRDCANVAS_FIELD_GUIDE_AUTO", "true").lower() in {"1", "true", "yes", "on"}


def _confidence():
    return min(1.0, max(0.0, float(os.getenv("BIRDCANVAS_FIELD_GUIDE_MIN_CONFIDENCE", "0.8"))))


def _daily_limit():
    return min(10, max(0, int(os.getenv("BIRDCANVAS_FIELD_GUIDE_DAILY_LIMIT", "2"))))


def _species(name, scientific):
    return bool(name and len(name) <= 90 and
                re.fullmatch(r"[A-Z][a-z]+ [a-z][a-z-]+(?: [a-z][a-z-]+)?", scientific))


def _scan(state, now):
    # Scan continuously, even when the GalleryOS website is not open.
    # A one-day catch-up chunk bounds work after prolonged downtime.
    cursor = state.get("last_scan")
    start = datetime.fromisoformat(cursor) - timedelta(minutes=15) if cursor else now - timedelta(days=1)
    if start >= now:
        start = now - timedelta(minutes=15)
    end = min(now, start + timedelta(days=1))
    grouped = {}
    for row in detection_rows(start, end):
        name = str(row.get("commonName") or row.get("scientificName") or "").strip()
        if name.casefold().startswith("eurasian "):
            name = name[9:].strip()
        scientific = str(row.get("scientificName") or "").strip()
        if not _species(name, scientific):
            continue
        stamp = _timestamp(row).isoformat(timespec="seconds")
        confidence = float(row.get("confidence", 0) or 0)
        key = _identity(name, scientific)
        bird = grouped.setdefault(key, {
            "name": name, "scientific_name": scientific,
            "first_heard": stamp, "last_heard": stamp, "max_confidence": confidence,
        })
        bird["first_heard"] = min(bird["first_heard"], stamp)
        bird["last_heard"] = max(bird["last_heard"], stamp)
        bird["max_confidence"] = max(bird["max_confidence"], confidence)
    bird_catalog.record_birds(list(grouped.values()))
    state["last_scan"] = end.isoformat(timespec="seconds")
    _save(state)


def _eligible(name, scientific, *, manual=False):
    if not _species(name, scientific) or bird_images._override_info(name, scientific):
        return False
    default = bird_images._default_info(name, scientific)
    if default:
        return manual and default["artist"] == AI_ARTIST
    # Do not spend on a functioning historical plate. A failed/missing tile
    # is eligible, regardless of whether a historical source was mapped.
    return bird_images.mirror_tile_info(name, scientific)["status"] != "ready"


def queue_regeneration(name, scientific):
    """Only queue real catalogue entries; never accept arbitrary image prompts."""
    with _locked():
        state = _load()
        match = next((b for b in bird_catalog.catalogue()["birds"]
                      if b["name"] == name and b["scientific_name"] == scientific), None)
        if not match or not _eligible(name, scientific, manual=True):
            raise ValueError("Only missing or AI field-guide images can be generated.")
        pending = state.setdefault("manual", {})
        key = _identity(name, scientific)
        if len(pending) >= 20 and key not in pending:
            raise ValueError("The field-guide queue is full.")
        pending.setdefault(key, {"name": name, "scientific_name": scientific, "attempts": 0})
        _save(state)


def _verify(name, scientific, tile):
    buf = io.BytesIO()
    tile.save(buf, "PNG")
    image_url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    response = generation_ai._responses_create(
        "field_guide_verification", model=generation_ai.UTILITY_MODEL,
        effort=generation_ai.UTILITY_REASONING,
        input=[{"role": "user", "content": [
            {"type": "input_text", "text": (
                "Conservatively verify this final field-guide illustration of "
                f"{name} ({scientific}). Inspect plumage, bill, feet, body proportions, "
                "tail, diagnostic field marks and confusion species. Require one complete "
                "adult bird, accurate anatomy, species-specific colours, no text, and a "
                "clean neutral background. If uncertain, reject. Return ONLY JSON "
                'with keys "passed" (boolean), "scientific_name" (exact supplied taxon), '
                'and "reason" (short string).'
            )},
            {"type": "input_image", "image_url": image_url},
        ]}],
    )
    result = json.loads(generation_ai._clean_json_text(response.output_text))
    return isinstance(result, dict) and result.get("passed") is True and result.get("scientific_name") == scientific


class VerificationFailed(ValueError):
    """The generated bird did not pass the species review."""


def _generate(name, scientific, *, manual=False):
    prompt = (
        f"One scientifically accurate adult {name} ({scientific}) for a British bird field guide. "
        "Traditional natural-history gouache and fine coloured pencil illustration, natural "
        "proportions and true plumage, crisp diagnostic feather detail, side or three-quarter "
        "view. For a sexually dimorphic bird use the recognisable adult male in typical "
        "breeding plumage. Show the complete bird including bill, legs and tail where appropriate. "
        "Minimal natural perch or ground only if necessary. Plain warm ivory background "
        "(#faf9f5), evenly lit, centered with generous empty margins; no text, labels, borders, "
        "watermarks, other birds or scenery. Accuracy takes precedence over artistic licence."
    )
    payload = generation_ai.generate_image(prompt, size="1024x1024", quality="medium")
    with Image.open(io.BytesIO(payload)) as source:
        tile = bird_images._clean_field_guide_tile(source)
    if not _verify(name, scientific, tile):
        raise VerificationFailed("Field-guide species verification did not pass")
    if not _eligible(name, scientific, manual=manual):
        return False
    destination, metadata = bird_images._default_paths(name, scientific)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".jpg", delete=False) as handle:
        temp = Path(handle.name)
    try:
        tile.save(temp, "JPEG", quality=92, optimize=True)
        if manual:
            temp.replace(destination)
        else:
            # Atomic create, never replace an existing curated default.
            try:
                os.link(temp, destination)
            except FileExistsError:
                return False
        bird_images._write_tile_metadata(metadata, {
            "status": "ready", "has_mapping": True, "problem": "",
            "artist": AI_ARTIST, "source_url": "", "overridden": False,
            "local_default": True, "auto_generated": True,
            "model": generation_ai.IMAGE_MODEL,
        })
        return True
    finally:
        temp.unlink(missing_ok=True)


def run(now=None):
    """One bounded attempt per production tick, with a persistent daily cap."""
    now = (now or datetime.now(LOCAL)).astimezone(LOCAL)
    with _locked():
        state = _load()
        if state.get("day") != now.date().isoformat():
            state.update(day=now.date().isoformat(), used=0)
        state.update(last_check=now.isoformat(), daily_limit=_daily_limit(), last_result="checking")
        _save(state)
        if not os.getenv("OPENAI_API_KEY"):
            state["last_result"] = "no_api_key"
            _save(state)
            return {"status": "no_api_key"}
        if _enabled() and not state.get("manual"):
            try:
                _scan(state, now)
            except Exception as error:
                # The normal artwork workflow and manual queue remain usable.
                print("Field-guide scan failed:", type(error).__name__, flush=True)
        if state.get("used", 0) >= _daily_limit():
            state["last_result"] = "daily_limit"
            _save(state)
            return {"status": "daily_limit"}
        attempts = state.setdefault("attempts", {})
        manual_queue = state.setdefault("manual", {})
        candidates = [(k, b, True) for k, b in manual_queue.items()]
        if _enabled() and not manual_queue:
            observed = bird_catalog._load()["birds"]
            ordered = sorted(observed.items(), key=lambda item: str(item[1].get("last_seen", "")), reverse=True)
            for key, bird in ordered:
                if key in manual_queue:
                    continue
                # Legacy entries predate confidence persistence. Recheck their
                # last observation day before spending, rather than assume 80%.
                if bird.get("max_confidence") is None:
                    if not _eligible(bird["name"], bird["scientific_name"]):
                        continue
                    if key in state.setdefault("legacy_checked", {}):
                        continue
                    try:
                        end = datetime.fromisoformat(bird["last_seen"]).astimezone(LOCAL)
                        start = end.replace(hour=0, minute=0, second=0, microsecond=0)
                        rows = detection_rows(start, min(start + timedelta(days=1), now))
                        conf = max((float(r.get("confidence", 0) or 0) for r in rows
                                    if str(r.get("scientificName", "")).casefold() ==
                                    bird["scientific_name"].casefold()), default=0.0)
                        bird_catalog.record_birds([{
                            **bird, "first_heard": bird["first_seen"],
                            "last_heard": bird["last_seen"], "max_confidence": conf,
                        }])
                        bird = {**bird, "max_confidence": conf}
                        state["legacy_checked"][key] = True
                        _save(state)
                    except Exception as error:
                        print("Field-guide historical check failed:", type(error).__name__, flush=True)
                        continue
                if float(bird.get("max_confidence") or 0) >= _confidence():
                    candidates.append((key, bird, False))
        for key, bird, manual in candidates:
            name, scientific = bird["name"], bird["scientific_name"]
            previous = attempts.get(key, {})
            if manual:
                if bird.get("attempts", 0) >= MAX_ATTEMPTS:
                    manual_queue.pop(key, None)
                    previous["status"] = "failed"
                    _save(state)
                    continue
                if bird.get("last_attempt") and now - datetime.fromisoformat(bird["last_attempt"]) < timedelta(minutes=15):
                    continue
            if not manual and (previous.get("count", 0) >= MAX_ATTEMPTS or
                               (previous.get("at") and now - datetime.fromisoformat(previous["at"]) < RETRY_DELAY)):
                continue
            if not _eligible(name, scientific, manual=manual):
                if manual:
                    manual_queue.pop(key, None)
                    _save(state)
                continue
            # Reserve the spend before calling the API, including failures and crashes.
            state["used"] = int(state.get("used", 0)) + 1
            attempts[key] = {"count": previous.get("count", 0) + 1,
                             "at": now.isoformat(), "status": "started"}
            if manual:
                bird["attempts"] = int(bird.get("attempts", 0)) + 1
                bird["last_attempt"] = now.isoformat()
            state["last_result"] = "generating"
            _save(state)
            generation_ai.reset_usage()
            try:
                published = _generate(name, scientific, manual=manual)
                attempts[key]["status"] = "published" if published else "already_available"
            except Exception as error:
                attempts[key]["status"] = "failed"
                attempts[key]["error_type"] = type(error).__name__
                http_status = getattr(error, "status_code", None)
                if isinstance(http_status, int):
                    attempts[key]["http_status"] = http_status
            if manual and (attempts[key]["status"] != "failed" or bird.get("attempts", 0) >= MAX_ATTEMPTS):
                manual_queue.pop(key, None)
            state["last_result"] = attempts[key]["status"]
            attempts[key]["usage"] = generation_ai.usage_snapshot()
            _save(state)
            print("Field-guide:", name, attempts[key]["status"],
                  json.dumps(attempts[key]["usage"]), flush=True)
            return {"status": attempts[key]["status"], "name": name, "used_today": state["used"]}
        state["last_result"] = "nothing_due"
        _save(state)
        return {"status": "nothing_due"}
