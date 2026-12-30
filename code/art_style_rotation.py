"""Rotate BirdCanvas gallery art across distinct artistic families.

The selector is entirely local; it adds no AI calls or generation cost.
Historical artwork and old style names remain untouched.
"""
from __future__ import annotations

from collections import Counter
import random

STYLE_FAMILIES = {
    "animation": [
        ("Playful cartoon", "Hand-drawn cartoon with bold confident contours, expressive bird poses, graphic shapes and flat colour; affectionate humour, not mascots or clip art."),
        ("Cel-shaded anime", "Cinematic hand-drawn anime still with clean inked silhouettes, two-tone cel shading, atmospheric painted backgrounds and striking light; no panels or lettering."),
    ],
    "monochrome": [
        ("Black-and-white ink", "Strictly black and white archival ink on white paper; brush silhouettes, restrained dry brush or hatching, and decisive negative space; no tint or accent colours."),
        ("Charcoal drawing", "Strictly monochrome graphite-grey, charcoal black and white paper; textured smudged charcoal, lifted highlights, soft edges and legible bird silhouettes; no tint."),
    ],
    "modern_graphic": [
        ("Pop art", "Luminous saturated screenprint colour, bold comic-style contours, flat graphic shapes and striking contrast."),
        ("Constructivist modernism", "Asymmetric modernist diagonal blocks, dynamic geometry, strong colours and radical poster composition; no lettering."),
        ("Mid-century modern", "Confident retro modernist illustration, crisp flat shapes and wonderfully considered vintage graphic colour."),
        ("Bauhaus geometric design", "Primary-colour planes, circles, bars, functional Bauhaus geometry and lively negative space."),
        ("Swiss graphic modernism", "Crisp asymmetrical grid, precise graphic elements, colour-field design and purposeful spatial rhythm; no typography."),
    ],
    "abstract_experimental": [
        ("Abstract expressionism", "An energetic non-representational painting with expressive gestures, layered pigment, bold movement and subtle bird identity."),
        ("Geometric abstraction", "Non-literal intersecting geometric shapes, bold colour planes and balanced spatial tension."),
        ("Cubism", "Fragmented prismatic planes, shifting simultaneous perspectives and transformed bird shapes."),
        ("Minimalism", "Reduced sculptural geometry, exceptionally purposeful negative space and tiny recognisable bird accents."),
        ("Surrealism", "Intentional dream logic, impossible relationships and poetic visual surprises rather than literal fantasy postcard scenery."),
        ("Colour-field abstraction", "Broad luminous regions of colour, softly contrasting edges and minimal integrated bird forms."),
    ],
    "illustration_print": [
        ("Japanese woodblock", "Ukiyo-e-inspired woodblock shapes, hand-carved linework and exquisite flat printed colour."),
        ("Folk art", "Handmade decorative motifs, flattened stylised birds and lively considered folkloric colour."),
        ("Graphic novel", "Sophisticated graphic-novel inks, cinematic negative space and expressive illustrated shapes without comic panels."),
        ("Editorial illustration", "Sophisticated conceptual magazine illustration, playful metaphor and graphic visual clarity, never children's-book art."),
        ("Screenprint", "Silkscreen spot-colour layers, bold silhouettes, deliberate overprinting and tactile ink imperfections."),
        ("Risograph", "Distinctive two-to-four spot-ink riso printing, grain, colour overprint and misregistration."),
        ("Linocut", "Expressive carved gouges, black-and-colour relief ink, bold positive/negative forms and tactile print edges."),
    ],
    "material_sculptural": [
        ("Stained glass", "Contemporary stained-glass art with true translucent jewel-colour panes, lead cames and stylised bird forms within the glass."),
        ("Paper collage", "Torn and cut paper planes, visible handmade fibres, layered edges and sophisticated graphic juxtaposition."),
        ("Cut-paper relief", "Dimensional hand-cut stacked paper, real cast shadows, sculptural layering and elegantly formed bird silhouettes."),
        ("Ceramic mural", "Contemporary ceramic tile relief, individual glazed tiles, geometric joints and integrated stylised bird forms."),
        ("Mosaic mural", "Modern mosaic tesserae, visible individual pieces, confident blocks of ceramic/stone colour and rhythmic shapes."),
    ],
    "textile_fibre": [
        ("Textile tapestry", "Woven tapestry with conspicuous yarn texture, large graphic textile fields and birds worked into the weave."),
        ("Contemporary embroidery", "Fine and coarse expressive embroidery stitches, linen ground, stitched bird contours and abstract thread gestures."),
        ("Modern art quilt", "Contemporary pieced and appliqued textile composition with confident fabric blocks and tactile stitching."),
        ("Batik fabric artwork", "Wax-resist batik with characteristic crackled dyes, saturated cloth colour and integrated bird shapes."),
        ("Woven fibre abstraction", "Sculptural fibre-art relief with visible warp and weft, asymmetric weaving and textural bird suggestions."),
    ],
    "photographic_process": [
        ("Cyanotype", "Deep Prussian-blue photographic contact print with white bird silhouettes, organic exposure marks and tonal chemical variation."),
        ("Photogram", "Darkroom camera-less photogram: luminous object and bird-shaped impressions on dramatic tonal photographic paper."),
        ("Solarised darkroom print", "Experimental solarised photographic art with reversed contour tones, surprising tonal fields and graphic bird forms."),
        ("Lumen print", "Organic sun-exposed photographic paper, shifting pink/rust/ochre tones and ghostly bird and plant silhouettes."),
        ("Gum bichromate print", "Handmade multi-layer gum-bichromate photographic process with visible pigment grains, painterly registration and silhouettes."),
    ],
    "kinetic_optical": [
        ("Op art", "Mesmerising optical black-and-colour linework, geometric repetition and subtle bird silhouettes embedded in pattern."),
        ("Moiré optical print", "Overlapping high-contrast line grids that create moiré rhythm, with stylised bird-shaped negative spaces."),
        ("Kinetic sculpture study", "Museum-quality visual rendering of hanging moving abstract shapes, dynamic balance and delicate bird-inspired structures."),
        ("Optical stripe abstraction", "Confident stripe oscillations, warped colour bands and hypnotic rhythmic geometry incorporating discreet bird contours."),
    ],
    "digital_new_media": [
        ("Generative algorithmic art", "Collectible computational artwork with intricate procedural lines, point systems, colourful networks and bird-motif emergence."),
        ("Pixel mosaic art", "Sophisticated large-pixel digital mosaic, limited intentional palette, crisp square geometry and recognisable bird shapes; not video-game clip art."),
        ("Glitch collage", "Considered contemporary glitch-based composition: fractured signals, strong digital colour and deliberately integrated bird silhouettes."),
        ("Low-poly digital sculpture", "Faceted three-dimensional geometric sculptures, bold architectural lighting and bird-inspired angular forms."),
        ("Vector isometric design", "Crisp isometric vector geometry, clean colour fields, inventive spatial construction and small readable bird motifs."),
    ],
    "decorative_heritage": [
        ("Art Deco", "Genuine Art Deco ornamental geometry, streamlined curved forms, decorative metallic rhythm and strongly stylised birds."),
        ("Art Nouveau", "Whiplash botanical curves, elegant organic ornament, flowing lines and decorative stylised bird forms."),
        ("Arts and Crafts print", "Handcrafted ornamental botanical pattern, carved repeat motifs and detailed integrated bird decoration."),
        ("Cloisonné enamel", "Jewelled enamel colour cells, fine metallic outlines, ornamental symmetry and richly worked abstract bird imagery."),
    ],
    "atmospheric": [
        ("Oil painting", "Expressive authentic oil brushwork, richly nuanced colour and original contemporary painted composition."),
        ("Impressionism", "Luminous broken-colour brushwork, painterly sunlight and loose energetic mark-making."),
        ("Watercolour", "Transparent flowing pigments, granulation, atmospheric washes and lively unpainted space."),
        ("Pastel", "Powdery soft pastel marks, rich chalked layers and bold but gentle colour relationships."),
        ("Atmospheric mixed media", "Premium restrained mixed media with layered tactile surfaces and original subject matter; avoid generic moody seaside architecture."),
    ],
}

# Compatibility with existing imports and saved history.
STYLES = [entry for entries in STYLE_FAMILIES.values() for entry in entries]
STYLE_LOOKUP = {
    name: {"name": name, "guidance": guidance, "family": family}
    for family, entries in STYLE_FAMILIES.items()
    for name, guidance in entries
}

# Some visually close media live in different catalogue families.
STYLE_NEIGHBOURS = {
    "Japanese woodblock": "relief_print",
    "Linocut": "relief_print",
    "Arts and Crafts print": "relief_print",
    "Pop art": "screenprint",
    "Screenprint": "screenprint",
}


# Separate from the shuffled media deck so a feature never consumes a daily style.
FEATURES = {
    "Birds off duty": [
        ("The book club", "A quiet library lit by a brass reading lamp. A bird studies an upside-down book with grave concentration, one claw keeping the page. Use an inverted tree illustration instead of print."),
        ("Card night", "A green baize card table. A bird peeks at the reflection of a rival's cards in a silver teapot. Use spots and suits without letters. For a lone bird, show an extravagant game of patience."),
        ("The art critic", "In a hushed white gallery a bird leans in to inspect a tiny framed painting of a particularly fine worm. Let the vast empty wall sell the joke."),
        ("The great biscuit heist", "In a moonlit kitchen, a bird pulls a biscuit twice its size out of a tipped tin. A trail of crumbs betrays the getaway."),
        ("The night shift", "A bird has fallen asleep at the controls of a vast recording studio. One foot nudges the only glowing fader."),
        ("Wash day", "A bird watches a single red sock tumble in a circular laundrette window as intently as a spectator at a tennis final."),
    ],
    "In the style of": [
        ("Vincent van Gogh", "In the style of Vincent van Gogh. Thick directional oil strokes and vibrating complementary colours carry the rush of wind through sheets on a rooftop washing line as birds brace against it."),
        ("Katsushika Hokusai", "In the style of Katsushika Hokusai. Crisp carved lines, indigo gradients and daring diagonals. Seen from below, birds skim past a giant paper parasol opening in a shower."),
        ("Edward Hopper", "In the style of Edward Hopper. Hard rectangles of light and a spare oil palette. An empty cinema after the last show, birds gathering popcorn in the projector beam."),
        ("Henri Matisse", "In the style of Henri Matisse. Cut gouache paper, saturated colour and lively negative space. Birds weave through a still life of lemons and a curling tablecloth."),
        ("Claude Monet", "In the style of Claude Monet. Broken touches of luminous paint. A canal lock opens and the birds' reflected colours unravel in the current."),
        ("Gustav Klimt", "In the style of Gustav Klimt. Gilded tesserae, spirals and jewel colours. Birds tug a loose thread from a sumptuous theatre curtain."),
    ],
    "Film poster spoofs": [
        ("Beaks", "A Jaws poster spoof. From below the surface of a teacup, a tiny floating biscuit faces a huge curious bird beak descending from above. Reverse the familiar threat."),
        ("The Great Eggscape", "A Great Escape poster spoof. A bird makes a daring leap over a picket fence on a wind-up toy motorcycle, scattering feathers behind it."),
        ("Mission Impeckable", "A Mission Impossible poster spoof. A bird dangling from a single strand of wool reaches for the last crumb between beams of red light in a pantry."),
    ],
}
FEATURE_RULES = {
    "Birds off duty": "An elegant narrative illustration with deadpan humour. Show the action mid-gesture. Use beaks, wings and feet, never human hands.",
    "In the style of": "Create an original composition in the named artist's medium and visual language throughout. No copied painting or signature.",
    "Film poster spoofs": "A wordless, full-bleed vintage cinema poster with dramatic scale and bold printed shapes. Make the visual joke clear without titles, actors, credits or logos.",
}
FEATURE_LOOKUP = {
    name: dict(name=name, family=group, guidance=idea)
    for group, entries in FEATURES.items() for name, idea in entries
}


def feature_at(step):
    """Every third regular picture is a feature. Cycle each group independently."""
    if step % 3 != 1:
        return None
    groups = ("Birds off duty", "In the style of", "Birds off duty",
              "Film poster spoofs", "In the style of")
    cycle, index = divmod(step // 3, len(groups))
    group = groups[index]
    turn = cycle * groups.count(group) + groups[:index].count(group)
    entries = FEATURES[group]
    return get_style(entries[turn % len(entries)][0])


def get_style(name: str) -> dict[str, str]:
    """Return a validated active style; removed Storybook cannot be selected."""
    try:
        key = str(name).strip()
        return dict(FEATURE_LOOKUP[key] if key in FEATURE_LOOKUP else STYLE_LOOKUP[key])
    except KeyError as error:
        raise ValueError(f"Unsupported artistic style: {name}") from error


def choose_style(history, preferred_style=None):
    """Deal each active medium once; persist the unused cards in creative history."""
    if preferred_style and preferred_style != "surprise":
        return get_style(preferred_style)

    normal = [
        item for item in history if isinstance(item, dict)
        and item.get("edition") != "style_test"
        and item.get("art_style") in STYLE_LOOKUP
    ]
    previous = next(
        (item for item in reversed(normal) if isinstance(item.get("style_deck"), list)),
        {},
    )
    remaining = list(dict.fromkeys(
        name for name in previous.get("style_deck", [])
        if isinstance(name, str) and name in STYLE_LOOKUP
    ))
    if not remaining:
        # Build the entire order before saving it, so a close pairing at the
        # tail can be reshuffled instead of being forced on the final days.
        used = [item["art_style"] for item in normal]
        seed = "|".join(f"{item.get('date', '')}:{item['art_style']}" for item in normal[-12:])
        rng = random.Random("birdcanvas-frame-v1:" + seed)
        best = (len(STYLE_LOOKUP) + 1, [])
        for _ in range(24):
            pool = list(STYLE_LOOKUP)
            rng.shuffle(pool)
            order, clashes = _deal_order(pool, used)
            if clashes < best[0]:
                best = (clashes, order)
            if not clashes:
                break
        remaining = best[1]

    selected, *unused = remaining
    return {**get_style(selected), "style_deck": unused}


def _deal_order(pool, used):
    order = []
    recent = used[-3:]
    clashes = 0
    while pool:
        families = [STYLE_LOOKUP[name]["family"] for name in recent]
        counts = Counter(STYLE_LOOKUP[name]["family"] for name in pool)

        def priority(name):
            family = STYLE_LOOKUP[name]["family"]
            neighbour = STYLE_NEIGHBOURS.get(name)
            return (
                bool(recent and (family == families[-1] or name == recent[-1]
                     or (neighbour and neighbour == STYLE_NEIGHBOURS.get(recent[-1])))),
                family in families,
                -counts[family],
            )

        selected = min(pool, key=priority)
        clashes += priority(selected)[0]
        pool.remove(selected)
        order.append(selected)
        recent = (recent + [selected])[-3:]
    return order, clashes
