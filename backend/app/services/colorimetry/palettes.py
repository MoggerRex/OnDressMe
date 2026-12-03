"""Datos de colorimetría: estaciones, paletas y guía de maquillaje.

Fuente de las reglas: documento "Colorimetría personal: subtonos y estaciones" (basado en el video de Kelvin Siso).
  - Subtono cálido = más pigmento amarillo; frío = más pigmento azul; neutro = sin predominio claro.
  - Cálido -> Primavera (rasgos más claros) u Otoño (más oscuros).
  - Frío   -> Verano (rasgos más claros) o Invierno (más oscuros).
Los hex son aproximados (tomados de las plantillas del documento). Las claves `season` y `undertone` se quedan en español
porque ya son parte del contrato con el frontend; los textos que ve el usuario van en inglés (el idioma de la interfaz).
"""

# Estación -> subtono y profundidad (rasgos claros u oscuros)
SEASON_BY_UNDERTONE_AND_DEPTH = {
    ("warm", "light"): "Primavera",
    ("warm", "deep"): "Otoño",
    ("cool", "light"): "Verano",
    ("cool", "deep"): "Invierno",
}

UNDERTONE_KEY = {"warm": "Cálido", "cool": "Frío", "neutral": "Neutro"}
UNDERTONE_NAME = {"warm": "Warm", "cool": "Cool", "neutral": "Neutral"}

SEASONS: dict[str, dict] = {
    "Primavera": {
        "name": "Spring",
        "undertone": "warm",
        "depth": "light",
        "description": (
            "Warm and light. Bright, vibrant warm colors bring light and energy to your face. Think peach, coral, "
            "apple green and warm creams."
        ),
        "signature": "Coral",
        "palette": [
            {"name": "Cream", "hex": "#FDF9D6"},
            {"name": "Butter yellow", "hex": "#FED66C"},
            {"name": "Peach", "hex": "#F2B48A"},
            {"name": "Coral", "hex": "#EA6685"},
            {"name": "Apple green", "hex": "#6DAB5B"},
            {"name": "Turquoise", "hex": "#86C0BD"},
            {"name": "Sky blue", "hex": "#84BCD9"},
            {"name": "Violet", "hex": "#7E3F97"},
            {"name": "Salmon pink", "hex": "#F4A196"},
            {"name": "Caramel", "hex": "#B97F47"},
        ],
        "avoid": [
            {"name": "Charcoal", "hex": "#4B4D50"},
            {"name": "Burgundy", "hex": "#5D2531"},
            {"name": "Icy blue", "hex": "#C6D4DF"},
            {"name": "Cool grey", "hex": "#AEB2B6"},
            {"name": "Black", "hex": "#2D2A2D"},
            {"name": "Dark navy", "hex": "#1F2A4A"},
            {"name": "Plum", "hex": "#5B2B4A"},
            {"name": "Dusty mauve", "hex": "#8C6B80"},
            {"name": "Optic white", "hex": "#F5F5F2"},
            {"name": "Deep teal", "hex": "#1F4F55"},
        ],
        "lips": ["Coral", "Peach", "Warm pink"],
        "eyes": ["Golden brown", "Peach", "Warm green"],
    },
    "Verano": {
        "name": "Summer",
        "undertone": "cool",
        "depth": "light",
        "description": (
            "Cool and light. Soft, pastel shades with a touch of blue or white flatter you most: sky blue, rose, "
            "lavender, mauve and mint."
        ),
        "signature": "Mauve",
        "palette": [
            {"name": "Soft white", "hex": "#F0F3EF"},
            {"name": "Sky blue", "hex": "#A2CBE5"},
            {"name": "Pastel pink", "hex": "#F6C8DC"},
            {"name": "Greyed lavender", "hex": "#9496B8"},
            {"name": "Mauve", "hex": "#9A6E92"},
            {"name": "Mint green", "hex": "#64B890"},
            {"name": "Blue grey", "hex": "#9AABAA"},
            {"name": "Burgundy", "hex": "#76404A"},
            {"name": "Dusty rose", "hex": "#B48793"},
            {"name": "Steel blue", "hex": "#5489A9"},
        ],
        "avoid": [
            {"name": "Orange", "hex": "#D46B3A"},
            {"name": "Golden yellow", "hex": "#D1A329"},
            {"name": "Black", "hex": "#292B30"},
            {"name": "Bright coral", "hex": "#ED635A"},
            {"name": "Mustard", "hex": "#B8892B"},
            {"name": "Rust", "hex": "#A65838"},
            {"name": "Olive", "hex": "#77794D"},
            {"name": "Tomato red", "hex": "#D6402B"},
            {"name": "Burnt orange", "hex": "#D3742E"},
            {"name": "Terracotta", "hex": "#BD7347"},
        ],
        "lips": ["Rose", "Soft berry", "Mauve"],
        "eyes": ["Taupe", "Lilac", "Soft blue grey"],
    },
    "Otoño": {
        "name": "Autumn",
        "undertone": "warm",
        "depth": "deep",
        "description": (
            "Warm and deep. Dark, rich colors with more yellow pigment bring out your natural depth: browns, beiges, "
            "mustard, burnt orange, olive and wine."
        ),
        "signature": "Terracotta",
        "palette": [
            {"name": "Cream", "hex": "#EEE2B2"},
            {"name": "Golden mustard", "hex": "#D9A93B"},
            {"name": "Terracotta", "hex": "#BD7347"},
            {"name": "Burnt orange", "hex": "#D3742E"},
            {"name": "Wine red", "hex": "#A81F36"},
            {"name": "Olive green", "hex": "#959A6E"},
            {"name": "Pine green", "hex": "#3C6554"},
            {"name": "Chocolate brown", "hex": "#3E2D2A"},
            {"name": "Jade green", "hex": "#2E947F"},
            {"name": "Camel", "hex": "#D2AA73"},
        ],
        "avoid": [
            {"name": "Icy pink", "hex": "#E6CED2"},
            {"name": "Cool grey", "hex": "#B5B7B9"},
            {"name": "Lilac", "hex": "#C8C0D3"},
            {"name": "Optic white", "hex": "#F5F5F2"},
            {"name": "Icy blue", "hex": "#C6D4DF"},
            {"name": "Baby pink", "hex": "#F6C8DC"},
            {"name": "Mint", "hex": "#BFE3D0"},
            {"name": "Pastel lavender", "hex": "#C9C3E6"},
            {"name": "Fuchsia", "hex": "#E4278C"},
            {"name": "Silver grey", "hex": "#C0C4C8"},
        ],
        "lips": ["Terracotta", "Brick red", "Warm brown"],
        "eyes": ["Bronze", "Olive", "Copper"],
    },
    "Invierno": {
        "name": "Winter",
        "undertone": "cool",
        "depth": "deep",
        "description": (
            "Cool and deep. Strong, high-contrast colors make your features stand out: royal blue, fuchsia, "
            "pure white and black."
        ),
        "signature": "Royal blue",
        "palette": [
            {"name": "Pure white", "hex": "#F8F8F8"},
            {"name": "Black", "hex": "#2D2A2D"},
            {"name": "Royal blue", "hex": "#4047A0"},
            {"name": "Fuchsia", "hex": "#E4278C"},
            {"name": "Cherry red", "hex": "#D91F46"},
            {"name": "Emerald", "hex": "#2D9E69"},
            {"name": "Purple", "hex": "#7E4A9A"},
            {"name": "Lemon yellow", "hex": "#F4EE55"},
            {"name": "Cobalt blue", "hex": "#2E83C5"},
            {"name": "Icy mint", "hex": "#C9E0C9"},
        ],
        "avoid": [
            {"name": "Rust", "hex": "#A65838"},
            {"name": "Mustard", "hex": "#B79443"},
            {"name": "Warm beige", "hex": "#C4AA8D"},
            {"name": "Olive", "hex": "#77794D"},
            {"name": "Orange", "hex": "#D46B3A"},
            {"name": "Peach", "hex": "#F2B48A"},
            {"name": "Camel", "hex": "#B58A5D"},
            {"name": "Golden yellow", "hex": "#D1A329"},
            {"name": "Terracotta", "hex": "#BD7347"},
            {"name": "Cream", "hex": "#EEE2B2"},
        ],
        "lips": ["Cherry red", "Fuchsia", "Plum"],
        "eyes": ["Charcoal", "Navy", "Silver"],
    },
}

# Subtono neutro (añadido: el video lo nombra pero no lo desarrolla). Colores equilibrados, ni muy amarillos ni muy azulados.
NEUTRAL = {
    "name": "Neutral",
    "signature": "Soft teal",
    "palette": [
        {"name": "Taupe", "hex": "#A89A8E"},
        {"name": "Dusty rose", "hex": "#D4A5A5"},
        {"name": "Sage", "hex": "#9CAF9A"},
        {"name": "Soft teal", "hex": "#5F9EA0"},
        {"name": "Denim blue", "hex": "#5B7FA6"},
        {"name": "Plum", "hex": "#7D5A6B"},
        {"name": "Blush beige", "hex": "#E1CDBD"},
        {"name": "Cocoa", "hex": "#8B6B5A"},
        {"name": "Greige", "hex": "#B7AFA3"},
        {"name": "Dusty mauve", "hex": "#A98B9B"},
    ],
    # Neutro (añadido): lo que desentona es lo muy extremo, de cualquier lado: neones y tonos saturadísimos.
    "avoid": [
        {"name": "Neon yellow", "hex": "#E6F04A"},
        {"name": "Hot orange", "hex": "#F0641E"},
        {"name": "Electric blue", "hex": "#2347E8"},
        {"name": "Hot magenta", "hex": "#E0168C"},
        {"name": "Neon green", "hex": "#4DE04A"},
        {"name": "Electric purple", "hex": "#7A1FE0"},
    ],
    "lips": ["Dusty rose", "Soft berry", "Mauve brown"],
    "eyes": ["Taupe", "Soft plum", "Rose bronze"],
}

# Guía de base de maquillaje. Del video: subtono cálido -> base con pigmentos más amarillos; frío -> base más azulada/violeta.
MAKEUP_FOUNDATION = {
    "warm": {
        "undertone": "Warm (golden)",
        "foundation": "A foundation with more yellow pigments, golden or peachy.",
    },
    "cool": {
        "undertone": "Cool (rosy)",
        "foundation": "A foundation with a bluish tone, rosy or leaning slightly violet.",
    },
    "neutral_warm": {
        "undertone": "Neutral-warm",
        "foundation": "A balanced foundation with a slight golden lean, neither strongly yellow nor strongly pink.",
    },
    "neutral_cool": {
        "undertone": "Neutral-cool",
        "foundation": "A balanced foundation with a slight rosy lean, neither strongly pink nor strongly yellow.",
    },
    "neutral": {
        "undertone": "Neutral (balanced)",
        "foundation": "A balanced foundation, neither strongly yellow nor strongly pink. Try both sides next to your jaw.",
    },
}

NEUTRAL_DESCRIPTION = (
    "Neutral undertone. Your skin doesn't clearly lean warm or cool, so you can borrow from both sides. Soft, balanced "
    "colors flatter you most. Your closest season is {season}."
)


# Lo que la persona confirma cuando la foto no alcanza a leerlo (color representativo para mostrarlo en el resultado).
EYE_HEX = {
    "black": "#1d1a1a", "brown": "#5a3825", "hazel": "#8a6a3a",
    "green": "#5e7f4f", "blue": "#4f7fb3", "gray": "#8a96a0",
}
HAIR_HEX = {
    "black": "#1d1a1a", "dark_brown": "#3d2a20", "light_brown": "#7b5a3e",
    "blonde": "#d6b878", "red": "#a4502d", "gray_white": "#c9c9c9",
}

# Neutro que se inclina hacia un lado (neutral-cálido / neutral-frío): la estación del lado hacia el que se inclina, con la
# del otro lado como alternativa (añadido: el video no desarrolla el subtono neutro).
LEANING_DESCRIPTION = (
    "Neutral-{lean} undertone: your skin sits between warm and cool and leans {lean}. {season_text}"
)
