"""Indoor test world: walls and furniture as line segments [m]."""
import numpy as np


def box(x0, y0, x1, y1):
    return [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]


# 12 x 8 m floor: two rooms at the top, corridor, one large room at the bottom.
WALLS = np.array(
    box(0, 0, 12, 8)
    + [(0, 4.6, 2.0, 4.6), (3.0, 4.6, 8.0, 4.6), (9.0, 4.6, 12, 4.6),     # corridor top, 2 doors
       (0, 3.0, 4.5, 3.0), (5.6, 3.0, 12, 3.0),                           # corridor bottom, 1 door
       (6.0, 4.6, 6.0, 8.0)]                                              # wall between rooms
    + box(0.6, 6.6, 1.8, 7.4) + box(4.4, 5.6, 5.0, 6.6)                   # room A furniture
    + box(10.0, 6.4, 11.2, 7.2) + box(7.0, 7.4, 8.6, 8.0)                 # room B furniture
    + box(2.6, 0.9, 3.6, 1.5) + box(7.4, 1.2, 8.8, 1.8) + box(11.0, 0.0, 12.0, 0.8),
    dtype=float)

START = (1.2, 1.8, 0.0)          # becomes the map origin
SURVEY = [(5.0, 2.2), (5.0, 3.8), (2.5, 3.8), (2.5, 5.6), (3.2, 7.0), (2.5, 5.6), (2.5, 3.8),
          (8.5, 3.8), (8.5, 5.6), (9.2, 6.6), (8.5, 5.6), (8.5, 3.8), (11.0, 3.8), (5.0, 3.8),
          (5.0, 2.0), (6.5, 2.4), (10.0, 2.4), (10.0, 0.8), (6.0, 0.7), (4.4, 0.6), (1.4, 0.6),
          (1.2, 1.8)]
GOALS = [(1.2, 0.8), (5.0, 1.0), (10.0, 0.8), (10.4, 2.3), (6.4, 2.3), (1.0, 3.8), (11.0, 3.8),
         (2.6, 5.6), (3.4, 7.2), (7.0, 5.6), (9.0, 6.4), (11.2, 5.4)]


def disc(x, y, r, n=10):
    a = np.linspace(0, 2 * np.pi, n + 1)
    px, py = x + r * np.cos(a), y + r * np.sin(a)
    return np.stack([px[:-1], py[:-1], px[1:], py[1:]], 1)


def raycast(ox, oy, ang, segs):
    """Distance along each ray (arrays ox, oy, ang) to the nearest segment."""
    dx, dy = np.cos(ang), np.sin(ang)
    best = np.full(ang.shape, np.inf)
    for x0, y0, x1, y1 in segs:
        ex, ey = x1 - x0, y1 - y0
        den = dx * ey - dy * ex
        with np.errstate(divide='ignore', invalid='ignore'):
            t = ((x0 - ox) * ey - (y0 - oy) * ex) / den
            u = ((x0 - ox) * dy - (y0 - oy) * dx) / den
        hit = (t > 0) & (u >= 0) & (u <= 1) & (t < best)
        best[hit] = t[hit]
    return best


def distance_to_segments(px, py, segs):
    px, py = np.asarray(px, float)[:, None], np.asarray(py, float)[:, None]
    x0, y0, x1, y1 = segs.T
    ex, ey = x1 - x0, y1 - y0
    t = np.clip(((px - x0) * ex + (py - y0) * ey) / np.maximum(ex**2 + ey**2, 1e-12), 0, 1)
    return np.hypot(px - x0 - t * ex, py - y0 - t * ey).min(1)
