"""Bounded display advice for caller-validated, registered PNG decoded RGB.

No decoder, model, file/network access, ROI, image mutation or quality verdict.
The caller remains responsible for PNG registration and decoded RGB provenance.
Uncalibrated sparse heuristics only ask an operator to check visible detail.
"""

SCHEMA = "product_capture_advisory_v1"
MAX_SIDE = 16384
MAX_PIXELS = 40_000_000
GRID_SIDE = 32


def analyze_registered_png_rgb(
    rgb: bytes, *, width: int, height: int, registered_png: bool
) -> dict:
    """Inspect immutable packed RGB8; reject unsupported input without a verdict.

    Caller must use the existing validated PNG decoder, with its existing decode
    resource safeguards. This helper does not establish PNG validity itself.
    It reads <=3072 pixels regardless of supported image dimensions. Values and
    thresholds are internal diagnostics, never defect scores or probabilities.
    """
    if registered_png is not True:
        raise ValueError("registered_png_required")
    if type(width) is not int or type(height) is not int:
        raise ValueError("integer_dimensions_required")
    if not (2 <= width <= MAX_SIDE and 2 <= height <= MAX_SIDE):
        raise ValueError("unsupported_dimensions")
    if width * height > MAX_PIXELS:
        raise ValueError("decoded_pixel_limit")
    if type(rgb) is not bytes or len(rgb) != width * height * 3:
        raise ValueError("immutable_packed_rgb8_required")

    nx, ny = min(GRID_SIDE, width - 1), min(GRID_SIDE, height - 1)
    samples = white = difference_sum = 0
    low, high = 255.0, 0.0
    max_difference = 0.0

    def luma(offset: int) -> float:
        return (299 * rgb[offset] + 587 * rgb[offset + 1]
                + 114 * rgb[offset + 2]) / 1000

    for row in range(ny):
        y = row * (height - 2) // max(1, ny - 1)
        for col in range(nx):
            x = col * (width - 2) // max(1, nx - 1)
            offset = (y * width + x) * 3
            value = luma(offset)
            low, high = min(low, value), max(high, value)
            white += int(min(rgb[offset:offset + 3]) >= 250)
            right_difference = abs(value - luma(offset + 3))
            below_difference = abs(value - luma(offset + width * 3))
            difference_sum += right_difference
            difference_sum += below_difference
            max_difference = max(max_difference, right_difference, below_difference)
            samples += 1

    mean_difference = difference_sum / (2 * samples)
    weak_contours = mean_difference <= 1 and max_difference <= 12
    bright_uniform = (white / samples >= 0.95 and high - low <= 12
                      and mean_difference <= 1)
    codes = (["check_bright_detail"] if bright_uniform else
             ["check_contours"] if weak_contours else [])
    return {
        "schema": SCHEMA,
        "advisory_codes": codes,
        "internal_diagnostics": {
            "anchor_count": samples,
            "white_fraction": white / samples,
            "luminance_range": high - low,
            "mean_adjacent_difference": mean_difference,
            "max_adjacent_difference": max_difference,
        },
    }
