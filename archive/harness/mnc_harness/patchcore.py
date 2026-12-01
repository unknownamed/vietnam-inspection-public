"""PatchCore source preparation and raw-score mathematics; no ML imports.

Single WR50-2, official fcaa92 detection mathematics, whole-photo320 input.
No existing bank, TEST record, eval-set score normalization or probability API.
Runtime/guardian registration is intentionally a separate closed boundary.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path
import struct
import re

from .dfine_training import canonical, digest, file_hash, plain


UPSTREAM_COMMIT = "fcaa92f124fb1ad74a7acf56726decd4b27cbcad"
WEIGHT_SHA256 = "9ba9bcbebc349d733a72eb7608143fd754e4689ac8d8ce2916ca0bdff6443950"
WEIGHT_BYTES = 275905729
DATASET_SHA256 = "79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6"
RECORDS_SHA256 = "00492fb2bb9308dc045f54cbae68e93cc5478e939104b1f381421d15c9b2dc95"
CLEAN_SHA256 = "401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29"
SCORE_KIND = "raw_mean_squared_l2_nearest_neighbor_distance"
_SHA = re.compile(r"[0-9a-f]{64}\Z")


def number(value, *, nonnegative=False):
    if type(value) not in (int, float) or not math.isfinite(value) or nonnegative and value < 0:
        raise ValueError("patchcore_finite_raw_number_required")
    return value


def read_pin(pin, *, limit=16 * 1024**2):
    from .evaluation import FilePin
    pin = FilePin.model_validate(pin); path = plain(pin.path)
    if not pin.path.is_absolute() or not path.is_file() or path.stat().st_nlink != 1 or path.stat().st_size > limit:
        raise ValueError("patchcore_private_pinned_metadata_required")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin.sha256:
        raise ValueError("patchcore_pinned_bytes_changed")
    def pairs(values):
        result = {}
        for key, value in values:
            if key in result: raise ValueError("patchcore_duplicate_json_key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("patchcore_nonfinite_json")))


@dataclass(frozen=True)
class PatchcoreRecipe:
    """IM320 single-model detection math; whole-photo resize replaces crop.

    Seed22/1%/1024 follows the pinned WR50 example. All original pixels enter a
    bilinear square320 resize; no center crop or defect-dependent tile choice.
    This adaptation and the existing V2 backbone prevent a paper-reproduction
    claim. There is no reservoir, fixed bank-cap, feature drop or ensemble.
    """
    version: str = "patchcore_wr50_fcaa92_whole320_fullpool_v1"
    seed: int = 22
    image_size: int = 320
    preprocessing: str = "PIL_RGB_bilinear_square320_no_crop_ImageNet_mean_std"
    layers: tuple[str, ...] = ("layer2", "layer3")
    patch_size: int = 3
    pretrain_dimension: int = 1024
    target_dimension: int = 1024
    projection_dimension: int = 128
    starting_points: int = 10
    coreset_numerator: int = 1
    coreset_denominator: int = 100
    nearest_neighbors: int = 1
    gaussian_sigma: float = 4.0
    pixel_cell: int = 8
    dtype: str = "float32"
    score_normalization: str = "none"
    image_score: str = "maximum_unsmoothed_40x40_patch_score"
    image_reweighting: str = "none_in_pinned_fcaa92_predict_path"
    runtime_precision: str = "FP32_no_autocast_no_TF32"
    pretrained_variant: str = "TorchVision_IMAGENET1K_V2_not_historical_pretrained_True"
    map_stitch: str = "official_bilinear320_sigma4_then_bilinear_original_then_cell8_mean"

    def __post_init__(self):
        if any(type(getattr(self, name)) is not type(field.default) or getattr(self, name) != field.default
               for name, field in self.__dataclass_fields__.items()):
            raise ValueError("patchcore_recipe_requires_new_reviewed_version")

    @property
    def fingerprint(self): return digest(asdict(self))


def tiles(width, height, recipe=PatchcoreRecipe()):
    if (any(type(v) is not int or not 1 <= v <= 8192 for v in (width, height)) or width * height > 20_000_000):
        raise ValueError("patchcore_original_dimensions_invalid")
    # A geometry descriptor only. The single complete photo is resized320.
    return ((0, 0, width, height),)


def load_cohort(manifest_pin: FilePin):
    """Pinned717 metadata only. Does not open any image or original TEST file."""
    from .development_data import DevelopmentManifest, DevelopmentRecord
    from .evaluation import FilePin
    if manifest_pin.sha256 != DATASET_SHA256:
        raise ValueError("patchcore_fixed_solidair_registry_required")
    manifest = DevelopmentManifest.model_validate(read_pin(manifest_pin))
    records_pin = FilePin(path=manifest_pin.path.parent / manifest.records.path, sha256=manifest.records.sha256)
    if records_pin.sha256 != RECORDS_SHA256 or manifest.product_family != "public_aluminum_hpdc_surface_proxy":
        raise ValueError("patchcore_original_records_or_scope_changed")
    records = tuple(DevelopmentRecord.model_validate(row) for row in read_pin(records_pin))
    if len(records) != 717 or len({row.sample_id for row in records}) != 717:
        raise ValueError("patchcore_exact_train542_dev175_required")
    for role, counts in (("TRAIN", (542, 43, 499, 56)), ("DEV", (175, 53, 122, 93))):
        rows = [row for row in records if row.effective_role == role]
        if (len(rows), sum(row.is_defect for row in rows), sum(not row.is_defect for row in rows), sum(len(row.boxes) for row in rows)) != counts:
            raise ValueError("patchcore_original_role_counts_changed")
    train, dev = [tuple(row for row in records if row.effective_role == role) for role in ("TRAIN", "DEV")]
    if any({getattr(row, key) for row in train} & {getattr(row, key) for row in dev}
           for key in ("image_sha256", "decoded_pixel_sha256")):
        raise ValueError("patchcore_train_dev_exact_overlap")
    return manifest, records


def opaque(manifest, row): return hashlib.sha256((manifest.dataset_id + "\0" + row.sample_id).encode()).hexdigest()


class PinnedDevLabels:
    """Parent-only immutable metadata labels; does not claim photos were read."""
    def __init__(self, manifest_pin):
        from .development_data import TrustedDevelopmentLabel
        self.manifest, records = load_cohort(manifest_pin)
        self.manifest_sha256 = manifest_pin.sha256
        self._labels = tuple(TrustedDevelopmentLabel(sample_id=opaque(self.manifest, row),
            **{key: getattr(row, key) for key in ("is_defect", "boxes", "source_sample_id", "original_split", "effective_role",
                                                "exposure", "group_id", "physical_part_id")}, source_annotation=row.annotation)
            for row in records if row.effective_role == "DEV")

    def trusted_labels(self, role):
        if role != "DEV": raise ValueError("patchcore_only_fixed_dev_labels_allowed")
        return self._labels


def membership(manifest, records):
    selected = [row for row in records if row.effective_role == "TRAIN" and not row.is_defect]
    if (len(selected) != 499 or any(row.original_split != "train" or row.boxes or row.annotation is not None for row in selected)
            or len({row.image_sha256 for row in selected}) != 499):
        raise ValueError("patchcore_only_exact_train499_normals_may_fit")
    fields = lambda row: {"sample_id": opaque(manifest, row), "image_sha256": row.image_sha256,
        "decoded_pixel_sha256": row.decoded_pixel_sha256, "width": row.width, "height": row.height}
    fit = sorted((fields(row) for row in selected), key=lambda row: row["sample_id"])
    dev = sorted((fields(row) for row in records if row.effective_role == "DEV"), key=lambda row: row["sample_id"])
    if len(dev) != 175 or {row["sample_id"] for row in fit} & {row["sample_id"] for row in dev}:
        raise ValueError("patchcore_dev_may_not_enter_bank")
    return {"fit": fit, "dev": dev, "normal_membership_sha256": digest(fit), "dev_membership_sha256": digest(dev)}


def storage_plan(members, recipe=PatchcoreRecipe()):
    feature_rows = len(members["fit"]) * (recipe.image_size // 8)**2
    kept = feature_rows * recipe.coreset_numerator // recipe.coreset_denominator
    pool = feature_rows * recipe.target_dimension * 4
    projection = feature_rows * recipe.projection_dimension * 4
    bank = kept * recipe.target_dimension * 4
    return {"feature_rows": feature_rows, "selected_rows": kept, "full_feature_bytes": pool,
        "projection_bytes": projection, "bank_bytes": bank, "minimum_disk_free_bytes": pool + projection + bank + 16 * 1024**3,
        "pair_updates": feature_rows * kept, "sampler": "full_pool_approximate_greedy_no_reservoir",
        "projected_scan_bytes_lower_bound": projection * kept,
        "gpu_or_runtime_feasibility_verified": False}


def validate_request(request):
    if (type(request) is not dict or set(request) != {"schema_version", "role", "samples"}
            or type(request["schema_version"]) is not int or request["schema_version"] != 1
            or request["role"] != "OPAQUE_IMAGES_ONLY" or type(request["samples"]) is not list
            or not 1 <= len(request["samples"]) <= 7):
        raise ValueError("patchcore_label_free_request_required")
    seen = set()
    for row in request["samples"]:
        if (type(row) is not dict or set(row) != {"sample_id", "image_path", "image_sha256", "decoded_pixel_sha256", "width", "height"}
                or any(type(row[k]) is not str or not _SHA.fullmatch(row[k]) for k in ("sample_id", "image_sha256", "decoded_pixel_sha256"))
                or type(row["image_path"]) is not str or not Path(row["image_path"]).is_absolute()
                or Path(row["image_path"]).stem != row["sample_id"] or row["sample_id"] in seen):
            raise ValueError("patchcore_opaque_unique_input_required")
        tiles(row["width"], row["height"]); seen.add(row["sample_id"])
    return request


def adaptive_mean(values, output):
    """PyTorch adaptive_avg_pool1d bin boundaries, scalar reference."""
    if not values or type(output) is not int or output <= 0: raise ValueError("patchcore_pool_shape_invalid")
    return [math.fsum(number(v) for v in values[(i * len(values)) // output:math.ceil((i + 1) * len(values) / output)]) /
        (math.ceil((i + 1) * len(values) / output) - (i * len(values)) // output) for i in range(output)]


def aggregate_patches(layer_patches, pretrain_dimension=1024, target_dimension=1024):
    """Official per-layer MeanMapper followed by flattened-layer Aggregator.

    layer_patches contains already aligned [C,3,3] patches in channel/row/column
    order. Averaging each C-map before alignment is NOT equivalent and is barred.
    """
    if len(layer_patches) != 2: raise ValueError("patchcore_layer2_layer3_required")
    mapped = [adaptive_mean(patch, pretrain_dimension) for patch in layer_patches]
    return adaptive_mean([value for layer in mapped for value in layer], target_dimension)


def patchify_reference(channels):
    """Small scalar C,H,W -> H,W,C*3*3 zero-padded patch reference."""
    h, w = len(channels[0]), len(channels[0][0])
    if not channels or any(len(c) != h or any(len(row) != w for row in c) for c in channels):
        raise ValueError("patchcore_reference_map_shape_invalid")
    return [[[number(channel[y+dy][x+dx]) if 0 <= y+dy < h and 0 <= x+dx < w else 0.
              for channel in channels for dy in (-1,0,1) for dx in (-1,0,1)] for x in range(w)] for y in range(h)]


def align_patch_reference(patches, height, width):
    """Half-pixel, edge-clamped bilinear alignment of patch-position axes.

    Each C*3*3 element is interpolated independently. This is the ordering in
    official _embed, unlike interpolating a spatially averaged feature map.
    """
    source_h, source_w = len(patches), len(patches[0]); dimension = len(patches[0][0])
    def at(y, x, k): return patches[min(source_h-1,max(0,y))][min(source_w-1,max(0,x))][k]
    result=[]
    for y in range(height):
        fy=(y+.5)*source_h/height-.5; iy=math.floor(fy); wy=fy-iy; row=[]
        for x in range(width):
            fx=(x+.5)*source_w/width-.5; ix=math.floor(fx); wx=fx-ix
            row.append([(1-wy)*((1-wx)*at(iy,ix,k)+wx*at(iy,ix+1,k))+
                        wy*((1-wx)*at(iy+1,ix,k)+wx*at(iy+1,ix+1,k)) for k in range(dimension)])
        result.append(row)
    return result


def original_box_from_model_xyxy(box, width, height, *, model_size=320):
    """Algebraic inverse of the declared square resize, with no lost margins."""
    from .evaluation import NormalizedBox
    tiles(width, height)
    if type(model_size) is not int or model_size != 320 or len(box) != 4:
        raise ValueError("patchcore_declared_inverse_geometry_required")
    x1, y1, x2, y2 = [number(v, nonnegative=True) for v in box]
    if not (x1 < x2 <= model_size and y1 < y2 <= model_size): raise ValueError("patchcore_model_box_invalid")
    return NormalizedBox(x=x1 / model_size, y=y1 / model_size,
                         width=(x2-x1) / model_size, height=(y2-y1) / model_size)


def make_requests(members, owned_images, *, batch_size=7):
    """Build opaque DEV-only inputs after the parent stages pinned bytes.

    This function does not copy/read photos and never serializes ground truth.
    Each batch is fixed and bounded; trusted parent labels remain separate.
    """
    if type(batch_size) is not int or not 1 <= batch_size <= 7: raise ValueError("patchcore_small_batch_required")
    rows = [{**row, "image_path": str(Path(owned_images) / (row["sample_id"] + ".image"))} for row in members["dev"]]
    if len(rows) != 175: raise ValueError("patchcore_full_dev_membership_required")
    requests = [{"schema_version": 1, "role": "OPAQUE_IMAGES_ONLY", "samples": rows[i:i+batch_size]}
                for i in range(0, 175, batch_size)]
    for request in requests: validate_request(request)
    return requests


def squared_l2(left, right):
    if not left or len(left) != len(right): raise ValueError("patchcore_feature_dimension_changed")
    value = math.fsum((number(a) - number(b))**2 for a, b in zip(left, right))
    return number(value, nonnegative=True)


def nearest_squared(queries, bank_blocks, neighbors=1):
    """Exact top-k squared-L2 reference; no NxN matrix or square root score.

    bank_blocks is a re-iterable callable over bounded disk blocks. The numeric
    model score matches the official flat-L2 mean; stable index breaks ties.
    """
    if type(neighbors) is not int or not 1 <= neighbors <= 5: raise ValueError("patchcore_nn_count_invalid")
    selected = [[] for _ in queries]; offset = 0
    for block in bank_blocks():
        for local, feature in enumerate(block):
            for i, query in enumerate(queries):
                selected[i] = sorted([*selected[i], (squared_l2(query, feature), offset + local)])[:neighbors]
        offset += len(block)
    if not queries or any(len(row) != neighbors for row in selected): raise ValueError("patchcore_complete_bank_required")
    return [(math.fsum(distance for distance, _ in row) / neighbors, tuple(index for _, index in row)) for row in selected]


def approximate_greedy_indices(projected_rows, *, starts, count):
    """Official approximate-greedy reference with explicit projected start IDs.

    Euclidean distances (sqrt here, unlike inference score) initialize the mean
    distance to the ten starting points, then update by min(distance,new anchor).
    No sample cap, reservoir or hierarchical merge changes the candidate pool.
    """
    rows = list(projected_rows)
    if (not rows or type(count) is not int or not 1 <= count <= len(rows) or not starts
            or len(set(starts)) != len(starts) or any(type(i) is not int or not 0 <= i < len(rows) for i in starts)):
        raise ValueError("patchcore_coreset_input_invalid")
    distances = [math.fsum(math.sqrt(squared_l2(row, rows[i])) for i in starts) / len(starts) for row in rows]
    result = []
    for _ in range(count):
        index = max(range(len(rows)), key=lambda i: (distances[i], -i))
        result.append(index)
        distances = [min(distance, math.sqrt(squared_l2(row, rows[index]))) for distance, row in zip(distances, rows)]
    return result


class FloatFeatureFile:
    """Plain little-endian float32 rows; never pickle or an existing bank."""
    def __init__(self, path, dimension, *, expected_sha256=None):
        self.path = plain(path); self.dimension = dimension
        if type(dimension) is not int or dimension <= 0 or not self.path.is_file() or self.path.stat().st_nlink != 1:
            raise ValueError("patchcore_feature_file_invalid")
        if self.path.stat().st_size % (4 * dimension): raise ValueError("patchcore_partial_feature_row")
        self.rows = self.path.stat().st_size // (4 * dimension)
        if expected_sha256 is not None and file_hash(self.path) != expected_sha256: raise ValueError("patchcore_bank_changed")
    def blocks(self, rows=128):
        if type(rows) is not int or not 1 <= rows <= 8192: raise ValueError("patchcore_bounded_feature_block_required")
        with self.path.open("rb") as stream:
            while raw := stream.read(rows * self.dimension * 4):
                if len(raw) % (self.dimension * 4): raise ValueError("patchcore_partial_feature_row")
                values = struct.unpack("<%df" % (len(raw) // 4), raw)
                for value in values: number(value)
                yield [values[i:i+self.dimension] for i in range(0, len(values), self.dimension)]


def connected_regions(grid, width, height, threshold, *, cell=8, cap=100):
    """4-connected superlevel regions on a declared original-image pixel grid."""
    from .evaluation import NormalizedBox
    number(threshold, nonnegative=True); tiles(width, height)
    if type(cell) is not int or cell != 8 or type(cap) is not int or not 1 <= cap <= 100:
        raise ValueError("patchcore_fixed_grid_or_region_cap_required")
    rows, columns = math.ceil(height / cell), math.ceil(width / cell)
    if len(grid) != rows or any(len(row) != columns for row in grid): raise ValueError("patchcore_original_grid_shape_changed")
    for row in grid:
        for value in row: number(value, nonnegative=True)
    seen = set(); regions = []
    for y in range(rows):
        for x in range(columns):
            if (y, x) in seen or grid[y][x] < threshold: continue
            queue = [(y, x)]; seen.add((y, x)); cells = []
            while queue:
                py, px = queue.pop(); cells.append((py, px))
                for ny, nx in ((py-1, px), (py+1, px), (py, px-1), (py, px+1)):
                    if 0 <= ny < rows and 0 <= nx < columns and (ny, nx) not in seen and grid[ny][nx] >= threshold:
                        seen.add((ny, nx)); queue.append((ny, nx))
            x1=min(px for _,px in cells)*cell; y1=min(py for py,_ in cells)*cell
            x2=min(width,(max(px for _,px in cells)+1)*cell); y2=min(height,(max(py for py,_ in cells)+1)*cell)
            regions.append({"score":max(grid[py][px] for py,px in cells),"area_cells":len(cells),
                "box":NormalizedBox(x=x1/width,y=y1/height,width=(x2-x1)/width,height=(y2-y1)/height)})
    return sorted(regions,key=lambda row:(-row["score"],-row["area_cells"],row["box"].y,row["box"].x))[:cap]


@dataclass(frozen=True)
class RawThresholdPolicy:
    image_threshold: float
    region_threshold: float
    source: str
    selection_evidence: FilePin
    score_kind: str = SCORE_KIND
    normalization: str = "none"
    calibrated_probability: bool = False

    def verify(self):
        number(self.image_threshold, nonnegative=True); number(self.region_threshold, nonnegative=True)
        if self.source not in ("TRAIN499_leave_one_image_out", "exposed_DEV175_development_selection") or self.score_kind != SCORE_KIND or self.normalization != "none" or self.calibrated_probability is not False:
            raise ValueError("patchcore_explicit_uncalibrated_threshold_origin_required")
        evidence = read_pin(self.selection_evidence)
        if (evidence.get("source") != self.source or evidence.get("score_kind") != SCORE_KIND
                or evidence.get("image_threshold") != self.image_threshold or evidence.get("region_threshold") != self.region_threshold
                or evidence.get("dataset_manifest_sha256") != DATASET_SHA256 or evidence.get("calibration_qualified") is not False
                or evidence.get("final_qualified") is not False or evidence.get("test_used") is not False
                or type(evidence.get("bank_sha256")) is not str or not _SHA.fullmatch(evidence["bank_sha256"])
                or evidence.get("separate_calibration_used") is not False
                or (self.source == "TRAIN499_leave_one_image_out" and
                    (evidence.get("same_image_support_excluded") is not True or evidence.get("dev_labels_used") is not False))
                or (self.source == "exposed_DEV175_development_selection" and evidence.get("dev_labels_used") is not True)):
            raise ValueError("patchcore_threshold_evidence_changed")
        return evidence


def predictions_from_result(result, request, policy: RawThresholdPolicy, *, bank_sha256, recipe=PatchcoreRecipe(), common_top5=False):
    from .evaluation import EvaluationPrediction
    threshold_evidence = policy.verify()
    validate_request(request)
    if type(bank_sha256) is not str or not _SHA.fullmatch(bank_sha256): raise ValueError("patchcore_bank_pin_required")
    if threshold_evidence["bank_sha256"] != bank_sha256: raise ValueError("patchcore_threshold_belongs_to_different_bank")
    if type(common_top5) is not bool: raise ValueError("patchcore_explicit_view_required")
    fields = {"schema_version", "recipe_sha256", "bank_sha256", "source_labels_supplied_to_model", "score_kind", "normalization", "samples"}
    if (type(result) is not dict or set(result) != fields or type(result["schema_version"]) is not int or result["schema_version"] != 1
            or result["recipe_sha256"] != recipe.fingerprint or result["bank_sha256"] != bank_sha256
            or result["source_labels_supplied_to_model"] is not False or result["score_kind"] != SCORE_KIND or result["normalization"] != "none"):
        raise ValueError("patchcore_raw_distance_result_required")
    expected = {row["sample_id"]:row for row in request["samples"]}
    if type(result["samples"]) is not dict or set(result["samples"]) != set(expected): raise ValueError("patchcore_incomplete_batch")
    predictions = {}
    for identity, row in result["samples"].items():
        source = expected[identity]
        if (type(row) is not dict or set(row) != {"image_sha256", "image_score", "tile_scores", "score_grid"} or row["image_sha256"] != source["image_sha256"]
                or type(row["tile_scores"]) is not list or len(row["tile_scores"]) != len(tiles(source["width"],source["height"],recipe))):
            raise ValueError("patchcore_complete_native_tile_scores_required")
        for score in row["tile_scores"]: number(score,nonnegative=True)
        if number(row["image_score"],nonnegative=True) != max(row["tile_scores"]): raise ValueError("patchcore_official_max_patch_score_changed")
        regions=connected_regions(row["score_grid"],source["width"],source["height"],policy.region_threshold,cell=recipe.pixel_cell)
        positive=row["image_score"]>=policy.image_threshold
        boxes=tuple(r["box"] for r in (regions[:5] if common_top5 else regions)) if positive else ()
        predictions[identity]=EvaluationPrediction(image_defective=positive,boxes=boxes)
    return predictions


def score_complete_dev(dataset, predictions, clean_pin: FilePin):
    """Arithmetic only, NOT execution evidence or release qualification.

    A trusted parent must independently authenticate every raw batch and its
    executor cleanup before calling this; the source profile defaults closed.
    Incomplete full cohort blocks the clean view as well.
    """
    from .comparison import evaluate_common_clean_subset, evaluate_development_predictions
    if dataset.manifest_sha256 != DATASET_SHA256 or clean_pin.sha256 != CLEAN_SHA256:
        raise ValueError("patchcore_original_exposed_dev_contract_required")
    full=evaluate_development_predictions(dataset,predictions)
    clean=None
    if full["complete"]:
        clean=evaluate_common_clean_subset(dataset,predictions,{"path":str(clean_pin.path),"sha256":clean_pin.sha256,"bytes":clean_pin.path.stat().st_size})
    return {"full175":full,"clean157":clean,"confidence":None,"calibration_qualified":False,"factory_qualified":False,
        "execution_verified_by_this_function":False,
        "physical_independence_verified":False,"dataset_role":"exposed_development","model_mixing":False}
