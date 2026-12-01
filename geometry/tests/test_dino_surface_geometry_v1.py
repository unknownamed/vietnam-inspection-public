"""Independent pixel8-BFS oracle for the fixed native prediction geometry."""
from __future__ import annotations

from collections import Counter, deque
import random
import unittest

from mnc_harness.dino_surface_geometry_v1 import (
    components_from_maps, reference_token_indices, tile_grid, union_components,
)


def pixel_oracle(rectangles):
    """Raster MAX first, then eight-neighbor BFS; no sweep or union-find."""
    pixels = {}
    for x0, y0, x1, y1, score in rectangles:
        for y in range(y0, y1):
            for x in range(x0, x1):
                pixels[x, y] = max(pixels.get((x, y), -1), score)
    unseen, result = set(pixels), []
    while unseen:
        start = min(unseen)
        unseen.remove(start)
        queue, points = deque([start]), {start}
        while queue:
            x, y = queue.popleft()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    neighbor = x+dx, y+dy
                    if neighbor in unseen:
                        unseen.remove(neighbor)
                        points.add(neighbor)
                        queue.append(neighbor)
        result.append({'bbox': [min(x for x, _ in points), min(y for _, y in points),
                                max(x for x, _ in points)+1, max(y for _, y in points)+1],
                       'score': float(max(pixels[point] for point in points)),
                       'source_patch_count': sum((x0, y0) in points for x0, y0, _, _, _ in rectangles)})
    return sorted(result, key=lambda row: (-row['score'], *row['bbox']))


class SurfaceGeometryTest(unittest.TestCase):
    def test_fixed_tiles_and_exact_reference_coverage(self):
        self.assertEqual(tile_grid(), (
            (0, 0, 1024, 1024), (820, 0, 1844, 1024), (1424, 0, 2448, 1024),
            (0, 820, 1024, 1844), (820, 820, 1844, 1844), (1424, 820, 2448, 1844),
            (0, 1024, 1024, 2048), (820, 1024, 1844, 2048), (1424, 1024, 2448, 2048),
        ))
        indices = reference_token_indices()
        self.assertEqual((len(indices), len(set(indices)), indices[0], indices[-1]), (4096, 4096, 0, 36863))
        self.assertEqual([Counter(index//4096 for index in indices)[tile] for tile in range(9)], [456]+[455]*8)

    def test_sweep_matches_independent_pixel8_bfs(self):
        cases = [[], [(0, 0, 1, 1, .2)],
            [(0, 0, 1, 1, .2), (2, 2, 3, 3, .9)],
            [(0, 0, 1, 1, .2), (2, 2, 3, 3, .9), (1, 1, 2, 2, .4)],
            [(0, 0, 2, 2, .6), (2, 2, 4, 4, .9), (5, 0, 7, 2, .7),
             (4, 1, 5, 2, 1.2), (9, 9, 11, 11, .1), (0, 0, 2, 2, 1.5)],
        ]
        rng = random.Random(624841)
        for _ in range(40):
            rectangles = []
            for _ in range(20):
                x, y = rng.randrange(24), rng.randrange(24)
                rectangles.append((x, y, x+rng.randrange(1, 7), y+rng.randrange(1, 7), rng.randrange(1, 20)/10))
            cases.append(rectangles)
        for rectangles in cases:
            with self.subTest(rectangles=rectangles):
                self.assertEqual(union_components(rectangles), pixel_oracle(rectangles))
                self.assertEqual(union_components(list(reversed(rectangles))), pixel_oracle(rectangles))

    def test_offset_tile_maps_match_native_pixel_union_and_strict_cut(self):
        maps = [[[0.0]*64 for _ in range(64)] for _ in range(9)]
        maps[0][51][51], maps[1][51][0], maps[3][0][51], maps[4][0][0] = .8, 1.1, .7, .9
        maps[8][63][63] = 1.6
        maps[0][1][1] = .5  # A tie at the cutoff contributes no rectangle.
        expected = pixel_oracle([
            (816, 816, 832, 832, .8), (820, 816, 836, 832, 1.1),
            (816, 820, 832, 836, .7), (820, 820, 836, 836, .9),
            (2432, 2032, 2448, 2048, 1.6),
        ])
        self.assertEqual(components_from_maps(maps, .5), expected)


if __name__ == '__main__':
    unittest.main()
