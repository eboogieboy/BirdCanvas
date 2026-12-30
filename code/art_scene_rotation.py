"""Independent Frame composition and motif rotation, with no extra model call."""
from datetime import date

COMPOSITIONS = (
    "Close crop, intimate bird portrait; integrate the other species at smaller scales",
    "Diagonal rhythm of birds in motion, with open space in front of the movement",
    "Wide environmental view with the birds small but recognisable",
    "Low viewpoint with foreground shapes framing a pocket of clear space",
    "Overhead arrangement, using recognisable bird poses and layered ground textures",
    "Tall asymmetric silhouette with a strong field of negative space",
    "Alternating near and far planes with an off-centre focal point",
)
SETTINGS = (
    "steam drifting through the iron ribs of a railway station at dawn",
    "bare twigs and translucent sky",
    "a half-finished jigsaw on a windowsill, birds investigating the missing piece",
    "hedgerow and seed heads",
    "a ferry deck where a gust lifts a paper napkin into the birds’ flight path",
    "wet grass and rain reflections",
    "a night-time arcade reflected in the puddles beneath a shuttered pier",
    "leaf litter and dappled shadow",
    "the view from inside a clock tower as the mechanism begins to turn",
    "open sky and moving air",
    "a sunlit bakery before opening, tiny tracks crossing spilled flour",
    "moss and rough natural stone",
    "a city skyline seen upside down in a polished trumpet bell",
    "grasses and a quiet water edge",
    "a theatre seen from the rafters just as the house lights dim",
    "layered foliage and muted light",
    "an abandoned greenhouse where climbing vines have taken over the tools",
    "dunes rippling like an ocean beneath a thin crescent moon",
    "a market closing in a downpour, striped awnings folding one by one",
)
PROPS = {
    "cold frame": ("cold frame", "cold-frame", "glazed garden box"),
    "terracotta pot": ("terracotta pot", "terracotta planter"),
    "birdbath": ("birdbath", "bird bath"),
    "garden gate": ("garden gate", "gate latch"),
    "watering can": ("watering can",),
    "garden bench": ("garden bench",),
}
# The old brief log did not explicitly tag props; this scene was visually
# confirmed on the Frame's 18 December 2026 edition.
KNOWN_RECENT_PROPS = {"cold frame": date(2026, 12, 18)}
PROP_COOLDOWN_DAYS = 30


def choose_scene(history, *, today, allow_prop):
    normal = [row for row in history if isinstance(row, dict)
              and row.get("edition") != "style_test"]
    previous = next((row.get("scene_rotation") for row in reversed(normal)
                     if isinstance(row.get("scene_rotation"), dict)), {})
    step = previous.get("step", -1) + 1
    last_used = dict(KNOWN_RECENT_PROPS)
    for row in normal:
        try:
            used_date = date.fromisoformat(row.get("date", ""))
        except (TypeError, ValueError):
            continue
        scene = row.get("scene_rotation")
        if isinstance(scene, dict):
            matched = [scene.get("prop")]
        else:
            legacy = " ".join(str(row.get(key, "")) for key in
                              ("movement", "composition", "creative_dna")).casefold()
            matched = [prop for prop, aliases in PROPS.items()
                       if any(alias in legacy for alias in aliases)]
        for prop in matched:
            if prop in PROPS and used_date <= today:
                last_used[prop] = max(used_date, last_used.get(prop, date.min))

    blocked = [prop for prop in PROPS if prop in last_used
               and 0 <= (today - last_used[prop]).days < PROP_COOLDOWN_DAYS]
    prop = None
    if allow_prop and step % 4 == 3:
        available = [p for p in PROPS if p not in blocked]
        if available:
            prop = min(available, key=lambda p: last_used.get(p, date.min))
    return {
        "step": step,
        "composition": COMPOSITIONS[step % len(COMPOSITIONS)],
        "setting": SETTINGS[step % len(SETTINGS)],
        "prop": prop,
        "blocked_props": blocked,
    }


def scene_contract(scene):
    contract = (
        f"COMPOSITION: {scene['composition']}.\n"
        f"SETTING OR ABSTRACT MOTIF: {scene['setting']}. "
        "Use this as a literal environment only when appropriate to the medium; "
        "otherwise translate it into shapes, textures or gesture.\n"
    )
    if scene["prop"]:
        contract += f"If it suits the scene, the only distinct man-made prop permitted is a {scene['prop']}. "
    else:
        contract += "Allow purposeful man-made objects, interiors and architecture that serve the idea. "
    if scene["blocked_props"]:
        contract += "Do not depict recently featured props, even in the background: " + ", ".join(scene["blocked_props"]) + "."
    return contract
