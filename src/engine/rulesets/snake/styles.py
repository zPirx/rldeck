# src/engine/rulesets/snake/styles.py

from typing import Dict, Any, Optional

# --- Style Definitions ---
# Each style is a dictionary containing color palettes and optional font info.
# font_path should be a path relative to the project root, e.g., 'assets/fonts/my_font.ttf'
# If font_path is None, a default system font will be used.

STYLES: Dict[str, Dict[str, Any]] = {
    "classic": {
        "name": "Classic",
        "font_path": None,
        "colors": {
            "background": (32, 32, 32),
            "food_outer": (200, 0, 0),
            "food_inner": (220, 120, 0),
            "text_p1": (0, 100, 255),
            "text_p2": (0, 255, 0),
            "text_info": (255, 255, 255),
            "text_shadow": (0, 0, 0),
            "p1_head_c1": (0, 50, 200),
            "p1_head_c2": (50, 150, 255),
            "p1_body_c1": (0, 0, 255),
            "p1_body_c2": (0, 100, 255),
            "p2_head_c1": (0, 100, 0),
            "p2_head_c2": (50, 200, 50),
            "p2_body_c1": (0, 150, 0),
            "p2_body_c2": (0, 255, 0),
        }
    },
    "jungle": {
        "name": "Jungle",
        "font_path": None,
        "colors": {
            "background": (20, 20, 20),
            "food_outer": (0, 200, 200),
            "food_inner": (0, 255, 255),
            "text_p1": (255, 165, 0),
            "text_p2": (255, 255, 255),
            "text_info": (255, 255, 255),
            "text_shadow": (0, 0, 0),
            "p1_head_c1": (139, 69, 19),
            "p1_head_c2": (255, 165, 0),
            "p1_body_c1": (0, 100, 0),
            "p1_body_c2": (34, 139, 34),
            "p2_head_c1": (139, 69, 19),
            "p2_head_c2": (255, 165, 0),
            "p2_body_c1": (0, 100, 0),
            "p2_body_c2": (34, 139, 34),
        }
    },
    "cyberpunk": {
        "name": "Cyberpunk",
        "font_path": None,
        "colors": {
            "background": (0, 0, 0),
            "food_outer": (255, 20, 147),
            "food_inner": (255, 105, 180),
            "text_p1": (0, 255, 255),
            "text_p2": (255, 0, 255),
            "text_info": (220, 220, 220),
            "text_shadow": (20, 20, 20),
            "p1_head_c1": (255, 255, 255),
            "p1_head_c2": (0, 255, 255),
            "p1_body_c1": (0, 191, 255),
            "p1_body_c2": (30, 144, 255),
            "p2_head_c1": (255, 255, 255),
            "p2_head_c2": (255, 0, 255),
            "p2_body_c1": (218, 112, 214),
            "p2_body_c2": (199, 21, 133),
        }
    },
    "fire_ice": {
        "name": "Fire & Ice",
        "font_path": None,
        "colors": {
            "background": (10, 20, 40),
            "food_outer": (0, 191, 255),
            "food_inner": (173, 216, 230),
            "text_p1": (255, 165, 0),
            "text_p2": (0, 255, 255),
            "text_info": (255, 255, 255),
            "text_shadow": (0, 0, 0),
            "p1_head_c1": (255, 255, 0),
            "p1_head_c2": (255, 69, 0),
            "p1_body_c1": (255, 0, 0),
            "p1_body_c2": (255, 140, 0),
            "p2_head_c1": (255, 255, 255),
            "p2_head_c2": (0, 255, 255),
            "p2_body_c1": (0, 0, 205),
            "p2_body_c2": (65, 105, 225),
        }
    },
    "retro": {
        "name": "Retro",
        "font_path": None,
        "colors": {
            "background": (142, 151, 119),
            "food_outer": (85, 86, 85),
            "food_inner": (55, 56, 55),
            "text_p1": (15, 56, 15),
            "text_p2": (15, 56, 15),
            "text_info": (15, 56, 15),
            "text_shadow": (142, 151, 119),
            "p1_head_c1": (15, 56, 15),
            "p1_head_c2": (15, 56, 15),
            "p1_body_c1": (15, 56, 15),
            "p1_body_c2": (15, 56, 15),
            "p2_head_c1": (15, 56, 15),
            "p2_head_c2": (15, 56, 15),
            "p2_body_c1": (15, 56, 15),
            "p2_body_c2": (15, 56, 15),
        }
    },
    "ocean": {
        "name": "Ocean",
        "font_path": None,
        "colors": {
            "background": (10, 25, 50),
            "food_outer": (255, 127, 80),  # Coral
            "food_inner": (255, 99, 71),   # Tomato
            "text_p1": (135, 206, 250), # LightSkyBlue
            "text_p2": (32, 178, 170),   # LightSeaGreen
            "text_info": (240, 255, 255), # Azure
            "text_shadow": (0, 0, 0),
            "p1_head_c1": (240, 255, 255), # Azure
            "p1_head_c2": (175, 238, 238), # PaleTurquoise
            "p1_body_c1": (0, 191, 255),   # DeepSkyBlue
            "p1_body_c2": (70, 130, 180),  # SteelBlue
            "p2_head_c1": (240, 255, 255),
            "p2_head_c2": (175, 238, 238),
            "p2_body_c1": (32, 178, 170),
            "p2_body_c2": (47, 79, 79),    # DarkSlateGray
        }
    },
    "8_bit": {
        "name": "8-Bit",
        "font_path": None, # Future: 'assets/fonts/PressStart2P.ttf'
        "colors": {
            "background": (0, 0, 0),
            "food_outer": (252, 188, 68),  # NES Yellow
            "food_inner": (252, 188, 68),
            "text_p1": (252, 252, 252),
            "text_p2": (252, 252, 252),
            "text_info": (252, 252, 252),  # NES White
            "text_shadow": (0, 0, 0),
            "p1_head_c1": (252, 120, 88),  # NES Light Red
            "p1_head_c2": (252, 120, 88),
            "p1_body_c1": (188, 20, 0),    # NES Dark Red
            "p1_body_c2": (188, 20, 0),
            "p2_head_c1": (124, 204, 0),   # NES Light Green
            "p2_head_c2": (124, 204, 0),
            "p2_body_c1": (0, 136, 0),     # NES Dark Green
            "p2_body_c2": (0, 136, 0),
        }
    },
    "grayscale": {
        "name": "Grayscale",
        "font_path": None,
        "colors": {
            "background": (10, 10, 10),
            "food_outer": (255, 0, 0),     # Keep food red for visibility
            "food_inner": (200, 0, 0),
            "text_p1": (240, 240, 240),
            "text_p2": (240, 240, 240),
            "text_info": (240, 240, 240),
            "text_shadow": (0, 0, 0),
            "p1_head_c1": (255, 255, 255), # White
            "p1_head_c2": (200, 200, 200), # Light Grey
            "p1_body_c1": (120, 120, 120), # Grey
            "p1_body_c2": (160, 160, 160), # Medium Grey
            "p2_head_c1": (255, 255, 255),
            "p2_head_c2": (200, 200, 200),
            "p2_body_c1": (120, 120, 120),
            "p2_body_c2": (160, 160, 160),
        }
    }
}
