"""Build the garden calendar from the same accepted observations as the rankings."""
from datetime import datetime, timedelta
import visitor_leaderboard as board
from manual_sightings import list_sightings


def almanac(now=None):
    now = (now or datetime.now(board.LOCAL)).astimezone(board.LOCAL)
    today = now.date()
    first = board._observation_start(today)
    minimum = board.birdnet_go._minimum_confidence()
    missing, refresh, days, birds = [], [], {}, {}

    def entry(name):
        name = str(name).strip()
        if name.lower().startswith("eurasian "):
            name = name[9:].strip()
        return birds.setdefault(name.casefold(), {"name": name, "heard": {}, "seen": []})

    for i in range((today - first).days + 1):
        day = first + timedelta(days=i)
        snapshot = board._cached_day(day, now, minimum)
        if snapshot is None:
            missing.append(day)
            continue
        if "morning" not in snapshot:
            refresh.append(day)
        stamp = day.isoformat()
        days[stamp] = snapshot.get("morning")
        for bird in snapshot["species"]:
            if bird.get("name"):
                entry(bird["name"])["heard"][stamp] = bird["detections"]
    if missing or refresh:
        board._request_missing(missing + refresh)
    for item in list_sightings():
        if item.get("name") and item.get("seen_at"):
            stamp = item["seen_at"][:10]
            if stamp <= today.isoformat():
                entry(item["name"])["seen"].append(stamp)
    return {"first": first.isoformat(), "today": today.isoformat(), "days": days,
            "missing": len(missing), "refresh": len(refresh), "birds": sorted(birds.values(), key=lambda b: b["name"].casefold())}
