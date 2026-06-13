// rldeck_engine/src/core/grid.rs
//
// Generic 2D grid primitives.  All games share these types so that
// core algorithms (BFS, raycasting) never need to import game-specific code.

use std::ops::{Add, Sub};

/// A 2-D integer coordinate on a grid.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Default)]
pub struct Point {
    pub x: i32,
    pub y: i32,
}

impl Point {
    #[inline]
    pub fn new(x: i32, y: i32) -> Self {
        Self { x, y }
    }

    /// Manhattan distance between two points.
    #[inline]
    pub fn manhattan_dist(self, other: Point) -> i32 {
        (self.x - other.x).abs() + (self.y - other.y).abs()
    }

    /// Returns true when the point lies inside [0, w) × [0, h).
    #[inline]
    pub fn in_bounds(self, w: i32, h: i32) -> bool {
        self.x >= 0 && self.x < w && self.y >= 0 && self.y < h
    }
}

impl Add for Point {
    type Output = Point;
    fn add(self, rhs: Point) -> Point {
        Point::new(self.x + rhs.x, self.y + rhs.y)
    }
}

impl Sub for Point {
    type Output = Point;
    fn sub(self, rhs: Point) -> Point {
        Point::new(self.x - rhs.x, self.y - rhs.y)
    }
}

/// The four cardinal directions a game entity can face.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Direction {
    Up,
    Down,
    Left,
    Right,
}

impl Direction {
    /// Unit delta (dx, dy) for this direction.
    /// Y increases **downward** (screen-space convention used by all games).
    #[inline]
    pub fn delta(self) -> Point {
        match self {
            Direction::Up    => Point::new( 0, -1),
            Direction::Down  => Point::new( 0,  1),
            Direction::Left  => Point::new(-1,  0),
            Direction::Right => Point::new( 1,  0),
        }
    }

    /// 90-degree clockwise turn.
    #[inline]
    pub fn turn_right(self) -> Direction {
        match self {
            Direction::Up    => Direction::Right,
            Direction::Right => Direction::Down,
            Direction::Down  => Direction::Left,
            Direction::Left  => Direction::Up,
        }
    }

    /// 90-degree counter-clockwise turn.
    #[inline]
    pub fn turn_left(self) -> Direction {
        match self {
            Direction::Up    => Direction::Left,
            Direction::Left  => Direction::Down,
            Direction::Down  => Direction::Right,
            Direction::Right => Direction::Up,
        }
    }

    /// Apply a 3-action snake-style action: 0 = straight, 1 = right, 2 = left.
    #[inline]
    pub fn apply_action(self, action: i32) -> Direction {
        match action {
            1 => self.turn_right(),
            2 => self.turn_left(),
            _ => self,
        }
    }
}

/// The eight compass directions used for raycasting.
pub const DIRS_8: [Point; 8] = [
    Point { x:  0, y: -1 }, // N
    Point { x:  1, y: -1 }, // NE
    Point { x:  1, y:  0 }, // E
    Point { x:  1, y:  1 }, // SE
    Point { x:  0, y:  1 }, // S
    Point { x: -1, y:  1 }, // SW
    Point { x: -1, y:  0 }, // W
    Point { x: -1, y: -1 }, // NW
];

/// The four cardinal directions as Points (used by BFS neighbours).
pub const DIRS_4: [Point; 4] = [
    Point { x:  0, y:  1 },
    Point { x:  0, y: -1 },
    Point { x:  1, y:  0 },
    Point { x: -1, y:  0 },
];
