# src/engine/rulesets/snake/constants.py

from enum import Enum
from collections import namedtuple

class Direction(Enum):
    RIGHT = 1
    LEFT = 2
    UP = 3
    DOWN = 4

Point = namedtuple('Point', 'x, y')

# --- Color Constants for Rendering ---
WHITE = (255, 255, 255)
RED = (200, 0, 0)
BLUE1 = (0, 0, 255)
BLUE2 = (0, 100, 255)
GREEN1 = (0, 150, 0)
GREEN2 = (0, 255, 0)
BLACK = (0, 0, 0)
DARK_GREY = (32, 32, 32)

BLOCK_SIZE = 16
