"""Gallery naming and scheduling rules. No network or archive writes."""
from datetime import date, timedelta
from hashlib import sha256
import re

PLACES = (
    ("Tynemouth Priory", "broken Gothic arches on a grassy headland above the sea"),
    ("St Mary's Lighthouse", "white tower on a tidal island and a long stone causeway"),
    ("North Shields Fish Quay", "trawler masts, quayside sheds and blue netting"),
    ("Cullercoats Bay", "curving beach between twin piers, red roof of the Watch House"),
    ("Mouth of the Tyne", "two long stone piers reaching towards the North Sea"),
    ("North Shields High Light", "square white tower above the steep riverside rooftops"),
    ("Northumberland coast", "wind-cut dunes, marram grass and a distant castle"),
)
DECEMBER = dict(enumerate((
    "Flight into Gold", "Electric Waters", "The Painted Estuary", "Into the Blue",
    "A Moment of Stillness", "Threads of Winter", "Beneath the Winter Canopy",
    "Passing Through", "The Last Light of December"), 20))


def gallery_title(m):
    original = str(m.get("title") or m.get("id", ""))
    if (m.get("collection", "birdcanvas") != "birdcanvas" or m.get("title_edited")
            or not re.match(r"^(Garden Birds|Morning Exhibition|Midday Exhibition|Evening Exhibition) [—–-] \d", original)):
        return original
    brief = m.get("creative_brief") or {}
    if not isinstance(brief, dict):
        brief = {}
    day = str(m.get("observation_date", ""))
    title = str(brief.get("artwork_title") or "").strip()[:90]
    if not title and day.startswith("2026-12-") and day[-2:].isdigit():
        title = DECEMBER.get(int(day[-2:]), "")
    if not title:
        seed = int(sha256(str(m.get("id", day)).encode()).hexdigest()[:10], 16)
        bird = next(iter(brief.get("hero_birds") or m.get("species") or []), "Wings")
        bird = str(bird).removeprefix("Eurasian ")
        tone = next((c for c in "Amber Gold Silver Indigo Blue Ochre Rose Green Violet Grey".split()
                     if c.lower() in str(m.get("palette")).lower()), "")
        light = tone or ("Pale", "Soft", "Falling", "Distant", "Quiet", "Shifting", "Early", "Fading")[seed % 8]
        motif = ("Light", "Air", "Sky", "Hours", "Shadows", "Silence", "Weather", "Horizons")[(seed // 8) % 8]
        title = (f"{bird} in {light} {motif}", f"{light} {motif}", f"{light} {motif}, Passing Wings",
                 f"{bird} Under {light} Skies", f"{light} {motif} with {bird}")[(seed // 64) % 5]
    return title + (" (previous observations)" if m.get("observation_fallback") else "")


def coastal_scene(state, day):
    previous = state.get("coast_date")
    if previous and day < date.fromisoformat(previous) + timedelta(days=14):
        return {}
    place, motif = PLACES[state.get("coast_count", 0) % len(PLACES)]
    return {"place": place, "direction": f"North East series. Interpret {place} through its distinctive forms: {motif}. "
            "For abstraction use these contours as the underlying geometry. No lettering or additional birds."}


def occasion(state, start, end, eligible, seen, past, this_year=()):
    """One extra commission per 28 days at most. Only visual records trigger firsts."""
    if state.get("special_attempt") and end < date.fromisoformat(state["special_attempt"]) + timedelta(days=28):
        return None
    def key(name):
        return name.casefold().removeprefix("eurasian ")
    known = {key(n) for n in past}
    new = [n for n in seen if n in eligible and key(n) not in known]
    if known and new and len(known) < 100 <= len(known | {key(n) for n in new}):
        return "A Hundred Visitors", new[0]
    for offset in range(min((end-start).days, 7)+1):
        day = end - timedelta(days=offset)
        event = {(3,20): "Spring Equinox", (6,21): "Midsummer", (9,22): "Autumn Equinox",
                 (12,21): "Midwinter", (10,3): "BirdCanvas Anniversary"}.get((day.month, day.day))
        if event and start < day <= end:
            return event, None
    for name in seen:
        if (name in eligible and name.casefold() in ("barn swallow", "swallow")
                and not {"barn swallow", "swallow"}.intersection(this_year)):
            return "First Swallow of the Year", name
    if known and new:
        return "First Encounter", new[0]
    return None


def distinct_title(title, species, taken):
    """Keep supplied names intact and vary only generated collisions."""
    if title.casefold() not in taken:
        return title
    bird = str(next(iter(species or []), "Wings")).removeprefix("Eurasian ")
    for option in (f"{bird} in Passing", f"A Study in Flight · {bird}",
                   f"Where the {bird} Pauses", f"{title} · {bird}"):
        if option.casefold() not in taken:
            return option
    number = 2
    while f"{title} · {number}".casefold() in taken:
        number += 1
    return f"{title} · {number}"
