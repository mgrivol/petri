"""The outline of the dish: the largest circle that the edges of the photograph support.

A dish shows several concentric rings, and colonies grow between them, so the largest
is the one wanted. A holder around the dish is larger still, but mostly out of view.
"""

import cv2
import numpy as np

from petri.domain.geometry import Ellipse

LONG_SIDE = 512
CANNY = (20, 60)
FEWEST_EDGES = 50
# Relative to the short side of the photograph.
SMALLEST, LARGEST = 0.33, 0.58
OFF_CENTER = 0.2
# Three random edge points make a circle. Most are nonsense and dropped at once.
TRIALS = 60_000
CIRCLES = 500
# An edge supports a circle that passes this close, in pixels, and at a right angle.
REACH = 1.5
ALIGNED = 0.9
SECTORS = 72
SMALLEST_VISIBLE = 0.5
# Circles about as well supported as the best one. The largest of them is the dish.
AS_GOOD = 0.9
SUFFICIENT = 0.85


def find_dish(photograph: np.ndarray) -> Ellipse | None:
    """None when no circle is convincing. The outline is inside the photograph."""
    height, width = photograph.shape[:2]
    scale = min(1.0, LONG_SIDE / max(width, height))
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    gray = cv2.cvtColor(photograph, cv2.COLOR_RGB2GRAY)
    small = cv2.resize(gray, size, interpolation=cv2.INTER_AREA)

    edges = _Edges(small)
    if len(edges.points) < FEWEST_EDGES:
        return None
    circles = _circles(edges)
    if not len(circles):
        return None
    support = np.array([edges.support(circle)[0] for circle in circles])
    good = circles[support >= AS_GOOD * support.max()]
    circle = good[good[:, 2].argmax()]
    for _ in range(3):
        _, on_circle = edges.support(circle)
        if len(on_circle) < 10:
            return None
        circle = _fit(edges.points[on_circle])
    if edges.support(circle)[0] < SUFFICIENT:
        return None

    # OpenCV counts from the center of the first pixel, petri from its corner.
    x, y, radius = (float(value) for value in circle)
    x, y, radius = (x + 0.5) / scale, (y + 0.5) / scale, radius / scale
    # Many photographs cut off a little of the dish, but an outline has to be inside
    # (see domain/geometry.py). Moving it there changes the counts very little.
    radius = min(radius, width / 2, height / 2)
    x = min(max(x, radius), width - radius)
    y = min(max(y, radius), height - radius)
    return Ellipse(x, y, radius, radius, 0.0)


class _Edges:
    def __init__(self, gray: np.ndarray) -> None:
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        self.height, self.width = gray.shape
        y, x = np.nonzero(cv2.Canny(gray, *CANNY))
        across = cv2.Sobel(gray, cv2.CV_32F, 1, 0)[y, x]
        down = cv2.Sobel(gray, cv2.CV_32F, 0, 1)[y, x]
        self.points = np.column_stack((x, y)).astype(np.float32)
        self.directions = np.column_stack((across, down))
        self.directions /= np.hypot(across, down)[:, None] + 1e-6

    def support(self, circle: np.ndarray) -> tuple[float, np.ndarray]:
        """The share of the visible circle that lies on edges, and those edges."""
        x, y, radius = circle
        offset = self.points - (x, y)
        distance = np.hypot(offset[:, 0], offset[:, 1])
        near = np.flatnonzero(np.abs(distance - radius) < REACH)
        cosine = (offset[near] * self.directions[near]).sum(1) / (distance[near] + 1e-6)
        near = near[np.abs(cosine) > ALIGNED]

        turns = np.arctan2(offset[near, 1], offset[near, 0]) / (2 * np.pi) + 0.5
        found = len(np.unique((turns * SECTORS).astype(int) % SECTORS))
        angles = np.linspace(0, 2 * np.pi, SECTORS, endpoint=False)
        across, down = x + radius * np.cos(angles), y + radius * np.sin(angles)
        visible = np.count_nonzero(
            (across >= 1)
            & (across < self.width - 1)
            & (down >= 1)
            & (down < self.height - 1)
        )
        if visible < SMALLEST_VISIBLE * SECTORS:
            return 0.0, near
        return found / visible, near


def _circles(edges: _Edges) -> np.ndarray:
    """Circles (x, y, radius) through random edge points that could be a dish."""
    chance = np.random.default_rng(0)  # the same photograph gives the same outline
    picked = chance.integers(0, len(edges.points), (TRIALS, 3))
    a, b, c = (edges.points[picked[:, corner]].astype(float) for corner in range(3))
    ab, ac = b - a, c - a
    twice_area = 2 * (ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0])
    twice_area[np.abs(twice_area) < 1e-3] = np.nan
    ab2, ac2 = (ab**2).sum(1), (ac**2).sum(1)
    dx = (ac[:, 1] * ab2 - ab[:, 1] * ac2) / twice_area
    dy = (ab[:, 0] * ac2 - ac[:, 0] * ab2) / twice_area
    x, y, radius = a[:, 0] + dx, a[:, 1] + dy, np.hypot(dx, dy)

    short = min(edges.width, edges.height)
    possible = (
        (radius > SMALLEST * short)
        & (radius < LARGEST * short)
        & (np.abs(x - edges.width / 2) < OFF_CENTER * edges.width)
        & (np.abs(y - edges.height / 2) < OFF_CENTER * edges.height)
    )
    for corner, point in enumerate((a, b, c)):
        direction = edges.directions[picked[:, corner]]
        to_center = np.column_stack((x, y)) - point
        possible &= np.abs((to_center * direction).sum(1)) > 0.97 * radius
    return np.column_stack((x, y, radius))[possible][:CIRCLES]


def _fit(points: np.ndarray) -> np.ndarray:
    """The circle closest to these points, by least squares."""
    points = points.astype(float)
    terms = np.column_stack((2 * points, np.ones(len(points))))
    x, y, rest = np.linalg.lstsq(terms, (points**2).sum(1))[0]
    return np.array([x, y, np.sqrt(max(rest + x**2 + y**2, 1.0))])
