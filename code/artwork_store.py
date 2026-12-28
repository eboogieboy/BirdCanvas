from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from paths import OUTPUT_DIR

from presentation import DEFAULT_STYLE, create_gallery_presentation


CURRENT_DIR = OUTPUT_DIR / "current"
ARCHIVE_DIR = OUTPUT_DIR / "archive"
LEGACY_IMAGE = OUTPUT_DIR / "final_scene.png"


def _safe_date(value: str) -> str:
    value = (value or "").strip()
    if len(value) == 10 and value[4] == "-" and value[7] == "-":
        return value
    return datetime.now().date().isoformat()


def _safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").strip().lower()).strip("-")
    return slug or "daily"


def artwork_id_for(observation_date: str, edition: str) -> str:
    """Return the canonical archive ID used by publish_artwork()."""
    return f"birdcanvas-{_safe_date(observation_date)}-{_safe_slug(edition)}"


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def publish_artwork(
    source_image: Path,
    observation_date: str,
    birds: list[str],
    brief: dict,
    presentation_style: str = DEFAULT_STYLE,
    edition: str = "daily",
    title: str | None = None,
    observation_window: str = "",
    generation: dict | None = None,
    observation_started_at: str = "",
    observation_ended_at: str = "",
    detections_total: int = 0,
    species_detected: list[str] | None = None,
    species_sighted: list[str] | None = None,
    species_observed: list[str] | None = None,
    sightings_total: int = 0,
    species_eligible: list[str] | None = None,
    species_used: list[str] | None = None,
    species_not_featured: list[str] | None = None,
    species_excluded: list[str] | None = None,
    generation_frequency: str = "",
    observation_fallback: dict | None = None,
) -> dict:
    if not source_image.exists():
        raise FileNotFoundError(f"Artwork image not found: {source_image}")

    date_text = _safe_date(observation_date)
    edition_slug = _safe_slug(edition)
    artwork_id = artwork_id_for(date_text, edition_slug)
    created_at = datetime.now().astimezone().isoformat(timespec="seconds")

    archive_folder = ARCHIVE_DIR / artwork_id
    archive_folder.mkdir(parents=True, exist_ok=True)
    original_path = archive_folder / "original.png"
    presented_path = archive_folder / "artwork.png"
    shutil.copy2(source_image, original_path)
    presentation = create_gallery_presentation(
        original_path,
        presented_path,
        style=presentation_style,
    )

    edition_names = {
        "morning": "Morning Exhibition",
        "midday": "Midday Exhibition",
        "evening": "Evening Exhibition",
        "daily": "Garden Birds",
    }
    default_title = f"{edition_names.get(edition_slug, 'Garden Birds')} — {date_text}"

    detected_species = [str(item) for item in (species_detected if species_detected is not None else birds)]
    seen_species = [str(item) for item in (species_sighted or [])]
    observed_species = [str(item) for item in (species_observed if species_observed is not None else detected_species + seen_species)]
    featured_species = [str(item) for item in (species_used if species_used is not None else birds)]
    eligible_species = [str(item) for item in (species_eligible if species_eligible is not None else featured_species)]
    not_featured_species = [
        str(item)
        for item in (
            species_not_featured
            if species_not_featured is not None
            else [item for item in eligible_species if item not in featured_species]
        )
    ]
    excluded_species = [str(item) for item in (species_excluded or [])]

    manifest = {
        "schema_version": 3,
        "id": artwork_id,
        "provider": "birdcanvas",
        "collection": "birdcanvas",
        "title": title or default_title,
        "observation_date": date_text,
        "observation_window": observation_window,
        "observation_started_at": observation_started_at,
        "observation_ended_at": observation_ended_at,
        "detections_total": detections_total,
        "species_detected": detected_species,
        "species_sighted": seen_species,
        "species_observed": observed_species,
        "sightings_total": int(sightings_total),
        "species_eligible": eligible_species,
        "species_used": featured_species,
        "species_not_featured": not_featured_species,
        "species_excluded": excluded_species,
        "generation_frequency": generation_frequency,
        "observation_fallback": observation_fallback,
        "edition": edition_slug,
        "created_at": created_at,
        "image": "artwork.png",
        "original_image": "original.png",
        "orientation": "portrait",
        "species": featured_species,
        "season": "",
        "style": brief.get("visual_language", ""),
        "palette": brief.get("palette", ""),
        "mood": brief.get("mood", ""),
        "favourite": False,
        "hidden": False,
        "creative_brief": brief,
        "generation": generation or {},
        "presentation": presentation,
    }

    _write_json(archive_folder / "manifest.json", manifest)

    if generation_frequency == "special":
        from gallery_library import build_library
        build_library()
        return manifest

    CURRENT_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(presented_path, CURRENT_DIR / "artwork.png")
    shutil.copy2(original_path, CURRENT_DIR / "original.png")
    _write_json(CURRENT_DIR / "manifest.json", manifest)

    from gallery_library import build_library

    build_library()
    return manifest


def migrate_legacy_artwork() -> bool:
    if not LEGACY_IMAGE.exists():
        return False

    current_image = CURRENT_DIR / "artwork.png"
    if current_image.exists():
        return False

    created_at = datetime.fromtimestamp(LEGACY_IMAGE.stat().st_mtime).astimezone()
    date_text = created_at.date().isoformat()

    publish_artwork(
        source_image=LEGACY_IMAGE,
        observation_date=date_text,
        birds=[],
        brief={"note": "Migrated from output/final_scene.png"},
        edition="legacy",
    )
    return True
