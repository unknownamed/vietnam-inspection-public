"""Fixed native SoliDAIR geometry and prediction-only component extraction.

No images, GT, ML libraries, threshold fitting or region truncation enter this
module. Positive patch rectangles are the exact strict-threshold union of
pixelwise-MAX stitched tile maps. Half-open integer rectangles touching at an
edge or corner are8-connected on the native pixel grid.
"""
from __future__ import annotations

import heapq
import math

WIDTH, HEIGHT, TILE, STRIDE = 2448, 2048, 1024, 820
PATCH, GRID, REFERENCE_TOKENS = 16, 64, 4096


def tile_grid():
    """Nine complete native tiles, row-major, with fixed edge anchors."""
    return tuple((x, y, x+TILE, y+TILE)
                 for y in (0, 820, 1024) for x in (0, 820, 1424))


def reference_token_indices():
    """4096 unique fixed positions in row-major9*64*64 reference tokens.

    Selection depends only on declared geometry, never feature values or labels.
    The first tile contributes456 positions and each remaining tile455.
    """
    last = len(tile_grid())*GRID*GRID-1
    return tuple(index*last//(REFERENCE_TOKENS-1) for index in range(REFERENCE_TOKENS))


def _distance(value):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 2:
        raise ValueError('finite_cosine_distance_0_to_2_required')
    return float(value)


def union_components(rectangles):
    """Exact8-connected union of half-open integer pixel rectangles.

    Input rows are(x0,y0,x1,y1,score), including every positive source patch.
    A source patch contributes once even when overlapping another source patch.
    The x sweep retains rectangles whose exclusive end can be adjacent to the
    next start; touching y intervals similarly include native diagonal contact.
    """
    rows = []
    for rectangle in rectangles:
        if len(rectangle) != 5:
            raise ValueError('five_field_patch_rectangle_required')
        x0, y0, x1, y1, score = rectangle
        if any(type(value) is not int for value in (x0, y0, x1, y1)) or x1 <= x0 or y1 <= y0:
            raise ValueError('nonempty_integer_half_open_rectangle_required')
        rows.append((x0, y0, x1, y1, _distance(score)))
    rows.sort()
    parent = list(range(len(rows)))
    size = [1]*len(rows)

    def find(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def join(first, second):
        first, second = find(first), find(second)
        if first != second:
            if size[first] < size[second]:
                first, second = second, first
            parent[second] = first
            size[first] += size[second]

    active, expiry = {}, []
    for index, (x0, y0, x1, y1, _) in enumerate(rows):
        while expiry and expiry[0][0] < x0:
            _, expired = heapq.heappop(expiry)
            del active[expired]
        for previous in active:
            old = rows[previous]
            if old[1] <= y1 and old[3] >= y0:
                join(index, previous)
        active[index] = None
        heapq.heappush(expiry, (x1, index))

    components = {}
    for index, (x0, y0, x1, y1, score) in enumerate(rows):
        root = find(index)
        if root not in components:
            components[root] = {'bbox': [x0, y0, x1, y1], 'score': score, 'source_patch_count': 1}
        else:
            component = components[root]
            box = component['bbox']
            box[:] = [min(box[0], x0), min(box[1], y0), max(box[2], x1), max(box[3], y1)]
            component['score'] = max(component['score'], score)
            component['source_patch_count'] += 1
    return sorted(components.values(), key=lambda row: (-row['score'], *row['bbox']))


def components_from_maps(tile_maps, cutoff):
    """Strict-threshold nine raw64x64 maps, then union predicted rectangles.

    All components are retained. There is no morphology, minimum area, NMS,
    native/common region cap or use of ground-truth boxes.
    """
    cutoff = _distance(cutoff)
    if len(tile_maps) != len(tile_grid()):
        raise ValueError('nine_row_major_native_tile_maps_required')
    rectangles = []
    for tile, grid in zip(tile_grid(), tile_maps):
        if len(grid) != GRID or any(len(row) != GRID for row in grid):
            raise ValueError('raw64x64_distance_map_required')
        for row_index, row in enumerate(grid):
            for column, value in enumerate(row):
                value = _distance(value)
                if value > cutoff:
                    x0, y0 = tile[0]+PATCH*column, tile[1]+PATCH*row_index
                    rectangles.append((x0, y0, x0+PATCH, y0+PATCH, value))
    return union_components(rectangles)
