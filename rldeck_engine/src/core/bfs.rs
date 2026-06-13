// rldeck_engine/src/core/bfs.rs
//
// Game-agnostic BFS utilities.
// All functions operate on Point + HashSet so they work for any game.

use std::collections::{HashSet, VecDeque};
use crate::core::grid::{Point, DIRS_4, DIRS_8};

/// Returns **true** when a walkable path exists from `start` to `target`
/// on a grid of size `(w, h)`, avoiding all cells in `occupied`.
pub fn bfs_path_exists(
    start: Point,
    target: Point,
    occupied: &HashSet<Point>,
    w: i32,
    h: i32,
) -> bool {
    if occupied.contains(&start) {
        return false;
    }
    if start == target {
        return true;
    }

    let mut queue: VecDeque<Point> = VecDeque::with_capacity(64);
    let mut visited: HashSet<Point> = HashSet::with_capacity(64);
    queue.push_back(start);
    visited.insert(start);

    while let Some(curr) = queue.pop_front() {
        for &d in &DIRS_4 {
            let next = curr + d;
            if next == target {
                return true;
            }
            if next.in_bounds(w, h) && !occupied.contains(&next) && !visited.contains(&next) {
                visited.insert(next);
                queue.push_back(next);
            }
        }
    }
    false
}

/// Returns the number of cells reachable from `start` (flood-fill count),
/// excluding cells in `occupied` and cells outside the grid.
pub fn bfs_available_space(
    start: Point,
    occupied: &HashSet<Point>,
    w: i32,
    h: i32,
) -> i32 {
    if !start.in_bounds(w, h) || occupied.contains(&start) {
        return 0;
    }

    let mut queue: VecDeque<Point> = VecDeque::with_capacity(128);
    let mut visited: HashSet<Point> = HashSet::with_capacity(128);
    queue.push_back(start);
    visited.insert(start);
    let mut count = 0i32;

    while let Some(curr) = queue.pop_front() {
        count += 1;
        for &d in &DIRS_4 {
            let next = curr + d;
            if next.in_bounds(w, h) && !occupied.contains(&next) && !visited.contains(&next) {
                visited.insert(next);
                queue.push_back(next);
            }
        }
    }
    count
}

/// 8-way wall-distance raycasting from `head`.
/// Returns normalised reciprocal distances (1/dist) so closer walls give
/// larger values, matching the original Python extractor.
pub fn wall_raycast_8(head: Point, w: i32, h: i32) -> [f32; 8] {
    let mut out = [0.0f32; 8];
    for (i, &d) in DIRS_8.iter().enumerate() {
        let mut dist = 1i32;
        let mut cur = head + d;
        while cur.in_bounds(w, h) {
            dist += 1;
            cur = cur + d;
        }
        out[i] = 1.0 / dist as f32;
    }
    out
}

/// 8-way body-segment raycasting from `head`.
/// Stops when a cell in `body_set` is hit *or* the grid edge is reached.
pub fn body_raycast_8(
    head: Point,
    body_set: &HashSet<Point>,
    w: i32,
    h: i32,
) -> [f32; 8] {
    let mut out = [0.0f32; 8];
    for (i, &d) in DIRS_8.iter().enumerate() {
        let mut dist = 1i32;
        let mut cur = head + d;
        while cur.in_bounds(w, h) {
            if body_set.contains(&cur) {
                break;
            }
            dist += 1;
            cur = cur + d;
        }
        out[i] = 1.0 / dist as f32;
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn path_exists_open_grid() {
        let occupied = HashSet::new();
        assert!(bfs_path_exists(
            Point::new(0, 0),
            Point::new(4, 4),
            &occupied,
            10, 10
        ));
    }

    #[test]
    fn path_blocked_by_wall() {
        // Build a vertical wall at x=2 blocking the path
        let mut occupied = HashSet::new();
        for y in 0..10 {
            occupied.insert(Point::new(2, y));
        }
        assert!(!bfs_path_exists(
            Point::new(0, 5),
            Point::new(5, 5),
            &occupied,
            10, 10
        ));
    }

    #[test]
    fn available_space_empty_grid() {
        let occupied = HashSet::new();
        assert_eq!(bfs_available_space(Point::new(5, 5), &occupied, 10, 10), 100);
    }

    #[test]
    fn wall_raycast_corner() {
        // From corner (0,0) North and West should be distance 1
        let rays = wall_raycast_8(Point::new(0, 0), 10, 10);
        // North (index 0): head.y=0, stepping (0,-1) immediately out of bounds -> dist=1
        assert_eq!(rays[0], 1.0);
        // West (index 6): head.x=0, stepping (-1,0) immediately out of bounds -> dist=1
        assert_eq!(rays[6], 1.0);
    }
}
