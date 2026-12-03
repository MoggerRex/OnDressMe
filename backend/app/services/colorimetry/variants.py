"""Las 12 estaciones (cada estación del documento tiene tres variantes).

Cada variante se describe con tres dimensiones independientes, como en el modelo de 12 estaciones:
  temperature: -1 frío ... +1 cálido        depth: -1 claro ... +1 profundo        chroma: -1 suave ... +1 vivo
`decide()` calcula esas tres cosas de la persona y elige la variante más cercana. Los colores por variante son
aproximados (no existe una paleta universal); los "a evitar" son los de la variante opuesta (temperatura, profundidad e
intensidad invertidas), que es justo lo que más desentona.
"""

# clave -> datos. `season` es la clave de siempre (Primavera, Verano, Otoño, Invierno).
VARIANTS: dict[str, dict] = {
    "light_spring": {
        "season": "Primavera", "name": "Light Spring", "opposite": "deep_winter",
        "temperature": 0.5, "depth": -0.8, "chroma": 0.0,
        "depth_label": "Light", "chroma_label": "Medium",
        "description": "Light and slightly warm. Delicate, luminous colors with a touch of gold flatter you: peach, soft coral and fresh greens.",
        "signature": "Peach",
        "palette": [("Cream", "#F7EBC8"), ("Peach", "#F7C5A0"), ("Soft coral", "#F6A8A2"), ("Pale apple green", "#C3DCA0"),
                    ("Aqua mint", "#A5D9CC"), ("Light sky blue", "#A9CFE8"), ("Buttercup", "#F5E08A"), ("Light camel", "#D9B98F"),
                    ("Warm pink", "#F2A6A0"), ("Lavender", "#C7B7E0")],
        "lips": ["Peach", "Soft coral", "Warm pink"], "eyes": ["Champagne", "Light bronze", "Soft green"],
    },
    "true_spring": {
        "season": "Primavera", "name": "True Spring", "opposite": "true_winter",
        "temperature": 1.0, "depth": -0.3, "chroma": 0.3,
        "depth_label": "Light to medium", "chroma_label": "Medium-high",
        "description": "Clearly warm. Golden, fresh, vibrant colors look natural on you: sunny yellow, orange, coral and clear greens.",
        "signature": "Golden yellow",
        "palette": [("Golden yellow", "#F5D547"), ("Tangerine", "#F9A74B"), ("Warm coral", "#F07C67"), ("Leaf green", "#93BD4E"),
                    ("Warm turquoise", "#41B5A3"), ("Bright aqua", "#57B8DA"), ("Cream", "#F7EBC8"), ("Camel", "#C9976A"),
                    ("Warm red", "#E2493A"), ("Apricot", "#F8B27C")],
        "lips": ["Coral", "Apricot", "Warm red"], "eyes": ["Golden brown", "Warm olive", "Copper"],
    },
    "bright_spring": {
        "season": "Primavera", "name": "Bright Spring", "opposite": "soft_summer",
        "temperature": 0.5, "depth": -0.2, "chroma": 1.0,
        "depth_label": "Medium", "chroma_label": "High",
        "description": "Warm-leaning and vivid. Clean, saturated colors suit you, especially with strong contrast: turquoise, hot coral and lime.",
        "signature": "Hot coral",
        "palette": [("Lemon yellow", "#FFDD27"), ("Bright orange", "#FF7240"), ("Hot coral", "#FF5282"), ("Lime green", "#74C928"),
                    ("Vivid teal", "#00B8A9"), ("Clear azure", "#1990E0"), ("Warm white", "#FBF6E8"), ("Bright turquoise", "#27C5D0"),
                    ("Poppy red", "#F0392B"), ("Orchid", "#C25AD4")],
        "lips": ["Hot coral", "Poppy red", "Bright pink"], "eyes": ["Turquoise", "Bronze", "Warm teal"],
    },
    "light_summer": {
        "season": "Verano", "name": "Light Summer", "opposite": "deep_autumn",
        "temperature": -0.5, "depth": -0.8, "chroma": -0.2,
        "depth_label": "Light", "chroma_label": "Low to medium",
        "description": "Light and slightly cool. Delicate pastel colors flatter you: powder blue, soft pink and lilac.",
        "signature": "Powder blue",
        "palette": [("Ice blue", "#DEE9F2"), ("Powder blue", "#A9CBE2"), ("Lilac", "#BFC0E2"), ("Soft pink", "#F2C6DC"),
                    ("Mint", "#BBD9D0"), ("Cool grey", "#C6CAD3"), ("Rose", "#E4A2BC"), ("Periwinkle", "#9CA9DC"),
                    ("Soft white", "#F4F1F3"), ("Seafoam", "#A6D3C5")],
        "lips": ["Soft pink", "Rose", "Cool peach"], "eyes": ["Soft grey", "Lavender", "Taupe"],
    },
    "true_summer": {
        "season": "Verano", "name": "True Summer", "opposite": "true_autumn",
        "temperature": -1.0, "depth": -0.3, "chroma": -0.3,
        "depth_label": "Light to medium", "chroma_label": "Medium-low",
        "description": "Clearly cool and delicate. Bluish, rosy colors look natural on you: slate blue, orchid, rose and teal.",
        "signature": "Slate blue",
        "palette": [("Slate blue", "#789FC9"), ("Periwinkle", "#8A8DBF"), ("Orchid", "#B27CAC"), ("Rose pink", "#D68CA9"),
                    ("Sea teal", "#6C9F9B"), ("Blue grey", "#6A7B8F"), ("Cool white", "#F2F3F7"), ("Berry", "#A04A78"),
                    ("Soft navy", "#44546E"), ("Lavender grey", "#A9A5BC")],
        "lips": ["Rose", "Berry", "Cool pink"], "eyes": ["Slate", "Plum", "Soft navy"],
    },
    "soft_summer": {
        "season": "Verano", "name": "Soft Summer", "opposite": "bright_spring",
        "temperature": -0.5, "depth": -0.1, "chroma": -1.0,
        "depth_label": "Medium", "chroma_label": "Low",
        "description": "Cool-leaning and muted. Soft, greyish colors suit you; avoid anything too sharp: dusty blue, mauve and sage.",
        "signature": "Dusty blue",
        "palette": [("Dusty blue", "#9FACB9"), ("Steel blue", "#8795A8"), ("Mauve", "#AA8AA0"), ("Dusty rose", "#BA9DA2"),
                    ("Sage", "#8FA7A3"), ("Heather", "#A9A2B4"), ("Soft taupe", "#B5A8A4"), ("Misty teal", "#7E9C9E"),
                    ("Soft white", "#F1EEEA"), ("Grey plum", "#8A7387")],
        "lips": ["Dusty rose", "Mauve", "Soft berry"], "eyes": ["Taupe", "Smoky blue", "Soft plum"],
    },
    "soft_autumn": {
        "season": "Otoño", "name": "Soft Autumn", "opposite": "bright_winter",
        "temperature": 0.5, "depth": 0.0, "chroma": -1.0,
        "depth_label": "Medium", "chroma_label": "Low",
        "description": "Warm-leaning and muted. Natural, earthy, softened colors suit you: sand, moss, dusty terracotta and soft teal.",
        "signature": "Moss green",
        "palette": [("Sand", "#C5B39C"), ("Moss green", "#A1A07A"), ("Dusty terracotta", "#B88E80"), ("Sage teal", "#889A8F"),
                    ("Mushroom", "#A99A89"), ("Wheat", "#C4AE82"), ("Warm cream", "#EFE3C5"), ("Soft olive", "#8C8A5E"),
                    ("Muted peach", "#DDB59B"), ("Dusty teal", "#6F8E8A")],
        "lips": ["Muted peach", "Dusty terracotta", "Soft rose"], "eyes": ["Warm taupe", "Olive", "Soft bronze"],
    },
    "true_autumn": {
        "season": "Otoño", "name": "True Autumn", "opposite": "true_summer",
        "temperature": 1.0, "depth": 0.3, "chroma": 0.2,
        "depth_label": "Medium", "chroma_label": "Medium",
        "description": "Clearly warm. Golden, coppery, earthy colors look natural on you: mustard, rust, olive and camel.",
        "signature": "Rust",
        "palette": [("Mustard", "#DBAB3E"), ("Rust", "#BC724B"), ("Burnt orange", "#D3722C"), ("Olive", "#82833F"),
                    ("Camel", "#B58B5C"), ("Warm ivory", "#EFE2B7"), ("Teal green", "#3F7E73"), ("Brick red", "#A33F2E"),
                    ("Chocolate", "#5F3D2B"), ("Pumpkin", "#E08A2A")],
        "lips": ["Brick", "Terracotta", "Warm brown"], "eyes": ["Copper", "Olive", "Chocolate"],
    },
    "deep_autumn": {
        "season": "Otoño", "name": "Deep Autumn", "opposite": "light_summer",
        "temperature": 0.5, "depth": 0.8, "chroma": 0.3,
        "depth_label": "Deep", "chroma_label": "Medium-high",
        "description": "Deep and warm-leaning. Dark, rich, warm colors flatter you most: forest green, deep teal, burgundy and chocolate.",
        "signature": "Forest green",
        "palette": [("Espresso", "#412E2B"), ("Forest green", "#264F38"), ("Deep teal", "#255A62"), ("Burgundy", "#702B38"),
                    ("Burnt sienna", "#8C422B"), ("Dark olive", "#575F30"), ("Warm cream", "#EDE0C0"), ("Aubergine", "#4D2B3B"),
                    ("Deep mustard", "#B07F1E"), ("Charcoal brown", "#3A3230")],
        "lips": ["Brick red", "Deep berry", "Warm brown"], "eyes": ["Espresso", "Forest green", "Bronze"],
    },
    "deep_winter": {
        "season": "Invierno", "name": "Deep Winter", "opposite": "light_spring",
        "temperature": -0.5, "depth": 0.8, "chroma": 0.3,
        "depth_label": "Deep", "chroma_label": "Medium-high",
        "description": "Deep and cool-leaning. Dark, rich, cool colors flatter you most: midnight navy, emerald, plum and black.",
        "signature": "Emerald",
        "palette": [("Midnight navy", "#171C2B"), ("Dark indigo", "#252F5E"), ("Emerald", "#1B5846"), ("Wine", "#691E43"),
                    ("Deep purple", "#552870"), ("Ruby", "#A4173E"), ("Optic white", "#F6F6F4"), ("Black", "#141414"),
                    ("Dark teal", "#16505A"), ("Charcoal", "#363A44")],
        "lips": ["Ruby", "Wine", "Deep plum"], "eyes": ["Black", "Charcoal", "Deep navy"],
    },
    "true_winter": {
        "season": "Invierno", "name": "True Winter", "opposite": "true_spring",
        "temperature": -1.0, "depth": 0.3, "chroma": 0.6,
        "depth_label": "Medium to deep", "chroma_label": "High",
        "description": "Clearly cool and crisp. Sharp, icy, high-contrast colors look natural on you: pure white, black, royal blue and magenta.",
        "signature": "Royal blue",
        "palette": [("Pure white", "#F7F7F7"), ("Black", "#161616"), ("Royal blue", "#254BA6"), ("Crimson", "#C81E4D"),
                    ("Magenta", "#A81E92"), ("Emerald teal", "#008F7B"), ("Icy grey", "#C5CBD6"), ("Navy", "#1E2A55"),
                    ("Fuchsia", "#D1357F"), ("Pine green", "#0F5A45")],
        "lips": ["Crimson", "Fuchsia", "Cool berry"], "eyes": ["Charcoal", "Navy", "Silver"],
    },
    "bright_winter": {
        "season": "Invierno", "name": "Bright Winter", "opposite": "soft_autumn",
        "temperature": -0.5, "depth": 0.2, "chroma": 1.0,
        "depth_label": "Medium", "chroma_label": "Very high",
        "description": "Cool-leaning and vivid. Clean, electric colors suit you, especially with strong contrast: cobalt, hot pink and emerald.",
        "signature": "Cobalt",
        "palette": [("Cobalt", "#0056FF"), ("Hot pink", "#F5008A"), ("Vivid emerald", "#00C28C"), ("Cherry red", "#EE1648"),
                    ("Violet", "#7B3AE5"), ("Lemon", "#F4F52D"), ("Icy white", "#FAFAFC"), ("Electric teal", "#00A9C9"),
                    ("Raspberry", "#D01A6E"), ("Jet black", "#0F0F12")],
        "lips": ["Cherry red", "Hot pink", "Raspberry"], "eyes": ["Black", "Cobalt", "Violet"],
    },
}

# Pesos de cada dimensión al comparar a la persona con las variantes: la temperatura manda; la intensidad (la más difícil
# de medir con una foto) pesa menos.
WEIGHTS = {"temperature": 1.5, "depth": 1.0, "chroma": 0.5}


def colors(pairs) -> list[dict]:
    return [{"name": name, "hex": hex_} for name, hex_ in pairs]


def closest_variants(temperature: float, depth: float, chroma: float) -> list[tuple[str, float]]:
    """Variantes ordenadas de la más cercana a la más lejana (distancia ponderada)."""
    out = []
    for key, v in VARIANTS.items():
        dist = (
            WEIGHTS["temperature"] * (temperature - v["temperature"]) ** 2
            + WEIGHTS["depth"] * (depth - v["depth"]) ** 2
            + WEIGHTS["chroma"] * (chroma - v["chroma"]) ** 2
        ) ** 0.5
        out.append((key, dist))
    return sorted(out, key=lambda item: item[1])


# Por qué esos colores desentonan: según el rasgo que define a la variante (la propia y su opuesta son lo contrario).
AVOID_NOTE = {
    "Deep": "Very light, cool and muted colors like these can reduce your natural depth and make your complexion look less defined.",
    "Light": "Very dark, heavy colors like these can overpower your light, delicate coloring and make you look tired.",
    "Bright": "Dull, muted colors like these can flatten your natural clarity and make your complexion look less vivid.",
    "Soft": "Very bright, high-contrast colors like these can overpower your soft coloring and take the attention away from your face.",
    "True Spring": "Cool, dark and icy colors like these can drain the warmth from your face and make your skin look dull.",
    "True Autumn": "Cool, pale and icy colors like these can drain the warmth from your face and make your skin look dull.",
    "True Summer": "Warm, golden and earthy colors like these can clash with your cool undertone and make your skin look sallow.",
    "True Winter": "Warm, soft and earthy colors like these can clash with your cool undertone and make your skin look sallow.",
}


def avoid_note(variant_name: str) -> str:
    return AVOID_NOTE.get(variant_name) or AVOID_NOTE[variant_name.split()[0]]


def _lab(hex_: str) -> tuple[float, float, float]:
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    x = 0.4124 * lin[0] + 0.3576 * lin[1] + 0.1805 * lin[2]
    y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    z = 0.0193 * lin[0] + 0.1192 * lin[1] + 0.9505 * lin[2]

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(x / 0.95047), f(y), f(z / 1.08883)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def color_profile(hex_: str) -> tuple[float, float, float, float]:
    """(temperatura, profundidad, intensidad, croma) de un color, en las mismas escalas que la persona (-1 a 1)."""
    import math

    lightness, a, b = _lab(hex_)
    chroma = math.hypot(a, b)
    warmth = math.cos(math.radians(math.degrees(math.atan2(b, a)) - 60.0))  # naranja = cálido, azul = frío
    clamp = lambda v: max(-1.0, min(1.0, v))  # noqa: E731
    return clamp(warmth), clamp((50.0 - lightness) / 30.0), clamp((chroma - 35.0) / 30.0), chroma


def best_color_for(palette: list[dict], temperature: float, depth: float, chroma: float) -> dict:
    """El color de la paleta que más se acerca al perfil de la persona (no uno fijo por variante).

    Solo cuentan los colores con color (los neutros como el crema o el negro no sirven de "color estrella").
    """
    candidates = [c for c in palette if color_profile(c["hex"])[3] >= 12] or palette

    def distance(color):
        w, d, s, _ = color_profile(color["hex"])
        return WEIGHTS["temperature"] * (temperature - w) ** 2 + WEIGHTS["depth"] * (depth - d) ** 2 + WEIGHTS["chroma"] * (chroma - s) ** 2

    return min(candidates, key=distance)
