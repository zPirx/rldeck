"""10x10 snake with relative actions: 0 = turn left, 1 = straight, 2 = turn right.

Rules: start length 3 at the middle-left heading east; eating grows by 1; hitting a wall or
the body ends the game (moving into the current tail cell is allowed unless eating, because
the tail moves away); more than 200 steps without food ends the game; filling the board wins.

obs() returns the 38-feature vector the written network reads:
  0-2   danger next cell (left, straight, right)        3-5   danger two cells away
  6-9   heading one-hot (N, E, S, W)                    10-13 food ahead / behind / left / right
  14-15 food offset forward / right (normalised)        16-18 free run length to obstacle (l, s, r)
  19-21 reachable free area after each move (flood fill, fraction of free cells)
  22-24 own tail still reachable after each move        25    snake length / 100
  26-33 body visible on 8 relative rays                 34-37 distance to wall N, E, S, W
"""
import numpy as np
from collections import deque

DIRS = [(-1, 0), (0, 1), (1, 0), (0, -1)]  # N E S W as (row, col)
N = 10

FEAT = dict(danger_l=0, danger_s=1, danger_r=2, danger2_l=3, danger2_s=4, danger2_r=5,
            food_ahead=10, food_behind=11, food_left=12, food_right=13,
            ray_l=16, ray_s=17, ray_r=18, area_l=19, area_s=20, area_r=21,
            tail_l=22, tail_s=23, tail_r=24, length=25)


class Snake:
    def __init__(s, seed):
        s.rng = np.random.default_rng(seed)
        s.body = deque([(5, 4), (5, 3), (5, 2)])
        s.h = 1
        s.place_food()
        s.apples = 0
        s.since = 0
        s.steps = 0
        s.done = False
        s.end_reason = None

    def place_food(s):
        occ = set(s.body)
        free = [(r, c) for r in range(N) for c in range(N) if (r, c) not in occ]
        s.food = free[s.rng.integers(len(free))] if free else None

    def blocked(s, p, ignore_tail=True):
        r, c = p
        if not (0 <= r < N and 0 <= c < N):
            return True
        body = list(s.body)[:-1] if ignore_tail else list(s.body)
        return p in body

    def step(s, a):
        s.h = (s.h + (a - 1)) % 4
        hr, hc = s.body[0]
        dr, dc = DIRS[s.h]
        nh = (hr + dr, hc + dc)
        eat = nh == s.food
        s.steps += 1
        if s.blocked(nh, ignore_tail=not eat):
            s.done, s.end_reason = True, "collision"
            return
        s.body.appendleft(nh)
        if eat:
            s.apples += 1
            s.since = 0
            s.place_food()
            if s.food is None:
                s.done, s.end_reason = True, "board filled"
        else:
            s.body.pop()
            s.since += 1
        if s.since > 200:
            s.done, s.end_reason = True, "starved/looping"

    # ---------------- observation ----------------
    def _sim(s, a):
        h = (s.h + (a - 1)) % 4
        hr, hc = s.body[0]
        dr, dc = DIRS[h]
        nh = (hr + dr, hc + dc)
        eat = nh == s.food
        if s.blocked(nh, ignore_tail=not eat):
            return None
        return [nh] + list(s.body)[:(len(s.body) if eat else -1)]

    @staticmethod
    def _flood(body):
        occ = set(body[1:])
        start, tail = body[0], body[-1]
        seen, q, tail_ok = {start}, deque([start]), False
        while q:
            r, c = q.popleft()
            for dr, dc in DIRS:
                p = (r + dr, c + dc)
                if p == tail and p != start:
                    tail_ok = True
                if 0 <= p[0] < N and 0 <= p[1] < N and p not in occ and p not in seen:
                    seen.add(p)
                    q.append(p)
        return len(seen) - 1, tail_ok

    def obs(s):
        x = np.zeros(38)
        hr, hc = s.body[0]
        rel = [(s.h - 1) % 4, s.h, (s.h + 1) % 4]
        for i, d in enumerate(rel):
            dr, dc = DIRS[d]
            x[i] = s.blocked((hr + dr, hc + dc))
            x[3 + i] = s.blocked((hr + 2 * dr, hc + 2 * dc))
            k = 1
            while not s.blocked((hr + k * dr, hc + k * dc)):
                k += 1
            x[16 + i] = (k - 1) / (N - 1)
            b = s._sim(i)
            if b is not None:
                area, tail_ok = s._flood(b)
                free = N * N - len(b)
                x[19 + i] = area / max(free, 1)
                x[22 + i] = float(tail_ok or len(b) <= 3)
        x[6 + s.h] = 1
        fr, fc = s.food
        v = (fr - hr, fc - hc)
        fwd = v[0] * DIRS[s.h][0] + v[1] * DIRS[s.h][1]
        rt = v[0] * DIRS[(s.h + 1) % 4][0] + v[1] * DIRS[(s.h + 1) % 4][1]
        x[10], x[11], x[12], x[13] = fwd > 0, fwd < 0, rt < 0, rt > 0
        x[14], x[15] = fwd / (N - 1), rt / (N - 1)
        x[25] = len(s.body) / (N * N)
        for j in range(8):
            d = DIRS[(s.h + j // 2) % 4]
            e = DIRS[(s.h + j // 2 + 1) % 4] if j % 2 else (0, 0)
            dr, dc = d[0] + e[0], d[1] + e[1]
            k = 1
            while 0 <= hr + k * dr < N and 0 <= hc + k * dc < N:
                if (hr + k * dr, hc + k * dc) in s.body:
                    x[26 + j] = 1
                    break
                k += 1
        x[34:38] = [hr / (N - 1), (N - 1 - hc) / (N - 1), (N - 1 - hr) / (N - 1), hc / (N - 1)]
        return x

    def render(s):
        g = [["."] * N for _ in range(N)]
        for r, c in s.body:
            g[r][c] = "o"
        g[s.body[0][0]][s.body[0][1]] = "H"
        g[s.body[-1][0]][s.body[-1][1]] = "T"
        if s.food:
            g[s.food[0]][s.food[1]] = "*"
        return "\n".join(" ".join(row) for row in g)
