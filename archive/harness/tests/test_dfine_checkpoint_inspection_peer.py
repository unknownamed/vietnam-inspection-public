"""Independent content-contract fixtures; fake tensors only, no ML or SSH."""
import importlib.util
import math
import os
from pathlib import Path
import random
from types import SimpleNamespace

import pytest

from mnc_harness import dfine_checkpoint_inspection as contract


@pytest.fixture
def helper():
    path = Path(__file__).resolve().parents[1] / "tools/inspect-dfine-training-checkpoint.py"
    spec = importlib.util.spec_from_file_location("_inspection_peer_helper", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module._CONTRACT = contract
    return module


class FixtureTensor:
    """Explicit tiny tensor stand-in; arithmetic never uses a model library."""

    def __init__(self, values, shape=None, *, dtype="float32", device="cpu"):
        self.values = list(values)
        self.shape = tuple(shape) if shape is not None else (len(self.values),)
        assert math.prod(self.shape) == len(self.values)
        self.dtype = dtype
        self.device = SimpleNamespace(type=device)
        self.layout = "strided"
        self.requires_grad = False
        self.is_quantized = False

    @property
    def ndim(self):
        return len(self.shape)

    def numel(self):
        return len(self.values)

    def reshape(self, *shape):
        assert shape == (-1,)
        return FixtureTensor(self.values, dtype=self.dtype, device=self.device.type)

    def __getitem__(self, index):
        return FixtureTensor(self.values[index], dtype=self.dtype, device=self.device.type)

    def __ge__(self, scalar):
        return FixtureTensor([value >= scalar for value in self.values], dtype="bool")

    def __invert__(self):
        return FixtureTensor([not value for value in self.values], self.shape, dtype="bool")

    def all(self):
        return all(self.values)

    def sum(self):
        return sum(self.values)

    def item(self):
        if self.numel() != 1:
            raise ValueError("explicit fixture scalar required")
        return self.values[0]

    def is_complex(self):
        return self.dtype.startswith("complex")

    def is_floating_point(self):
        return self.dtype in {"float32", "float64"}


FAKE_TORCH = SimpleNamespace(
    Tensor=FixtureTensor,
    strided="strided",
    float32="float32",
    uint8="uint8",
    bool="bool",
    isfinite=lambda tensor: FixtureTensor([math.isfinite(value) for value in tensor.values], dtype="bool"),
    equal=lambda left, right: (left.dtype, left.shape, left.values) == (right.dtype, right.shape, right.values),
)


def optimizer(updates=63):
    group = {
        "lr": .000125 * updates / 200,
        "betas": (.9, .999),
        "eps": 1e-8,
        "weight_decay": .000125,
        "amsgrad": False,
        "maximize": False,
        "foreach": None,
        "capturable": False,
        "differentiable": False,
        "fused": None,
        "decoupled_weight_decay": True,
        "dfine_base_lr": .000125,
        "params": [0, 1],
    }
    # State can legitimately omit a parameter which has never had a gradient.
    return {"state": {0: {"step": FixtureTensor([float(updates)], ()),
                          "exp_avg": FixtureTensor([.1, -.2]),
                          "exp_avg_sq": FixtureTensor([.01, .04])}},
            "param_groups": [group]}


def progress(updates=63, exposures=998, epoch=1, index=0):
    return {"schema_version": 1, "purpose": "training", "gradients_pending": False,
            "updates": updates, "committed_exposures": exposures,
            "cursor": {"epoch": epoch, "index": index}}


@pytest.mark.parametrize("value", [progress(), progress(50, 800, 0, 800)])
def test_actual_writer_saved_boundaries_are_allowed(value):
    assert contract.validate_progress(value)["updates"] == value["updates"]


@pytest.mark.parametrize("field,value", [
    ("updates", True), ("updates", 63.0), ("committed_exposures", True),
    ("committed_exposures", 999), ("schema_version", True),
    ("purpose", "fit_probe_discarded"), ("gradients_pending", True),
])
def test_saved_progress_rejects_wrong_roles_types_and_counts(field, value):
    state = progress()
    state[field] = value
    with pytest.raises(ValueError):
        contract.validate_progress(state)


@pytest.mark.parametrize("value", [
    progress(0, 0, 0, 0), progress(62, 992, 0, 992), progress(51, 816, 0, 816),
    progress(63, 998, 0, 998), progress(64, 1014, 1, 16),
    progress(50, 800, 0, 801), progress(50, 800, False, 800),
])
def test_unsaved_uncommitted_or_journal_ahead_progress_is_rejected(value):
    with pytest.raises(ValueError):
        contract.validate_progress(value)


def test_rng_accepts_saved_python_state_without_restoring_it(helper):
    state = random.Random(42).getstate()
    before = random.getstate()
    assert helper.inspect_python_rng(state) is True
    assert helper.inspect_python_rng((state[0], state[1], .25)) is True
    assert random.getstate() == before


@pytest.mark.parametrize("mutate", [
    lambda value: [*value],
    lambda value: (2, value[1], value[2]),
    lambda value: (value[0], list(value[1]), value[2]),
    lambda value: (value[0], value[1][:-1], value[2]),
    lambda value: (value[0], (True,) + value[1][1:], value[2]),
    lambda value: (value[0], (-1,) + value[1][1:], value[2]),
    lambda value: (value[0], (2**32,) + value[1][1:], value[2]),
    lambda value: (value[0], value[1][:-1] + (625,), value[2]),
    lambda value: (value[0], value[1], float("nan")),
    lambda value: (value[0], value[1], True),
])
def test_rng_rejects_malformed_or_nonfinite_metadata(helper, mutate):
    with pytest.raises(ValueError):
        helper.inspect_python_rng(mutate(random.Random(42).getstate()))


def test_lazy_adamw_state_is_valid_and_does_not_require_every_group_id(helper):
    summary = helper.inspect_optimizer(optimizer(), 63, FAKE_TORCH)
    assert summary == {"groups": 1, "group_parameters": 2, "populated_states": 1, "max_step": 63}


@pytest.mark.parametrize("mutate", [
    lambda value: value["param_groups"][0].update(params=[0, 0]),
    lambda value: value["param_groups"][0].update(params=[0, 2]),
    lambda value: value["param_groups"][0].update(params=[False, 1]),
    lambda value: value["param_groups"][0].update(lr=float("nan")),
    lambda value: value["param_groups"][0].update(lr=.000125),
    lambda value: value["param_groups"][0].update(amsgrad=True),
    lambda value: value["param_groups"][0].update(capturable=True),
    lambda value: value["state"].update({2: value["state"][0]}),
    lambda value: value["state"][0].update(step=FixtureTensor([64.], ())),
    lambda value: value["state"][0].update(step=FixtureTensor([62.], ())),
    lambda value: value["state"][0].update(step=FixtureTensor([63.5], ())),
    lambda value: value["state"][0].update(exp_avg=FixtureTensor([float("nan"), .1])),
    lambda value: value["state"][0].update(exp_avg_sq=FixtureTensor([float("inf"), .1])),
    lambda value: value["state"][0].update(exp_avg_sq=FixtureTensor([-.01, .04])),
    lambda value: value["state"][0].update(exp_avg_sq=FixtureTensor([.01], (1,))),
    lambda value: value["state"][0].update(exp_avg=FixtureTensor([.1, .2], dtype="float64")),
    lambda value: value["state"][0].update(exp_avg=FixtureTensor([.1, .2], device="cuda")),
    lambda value: value["state"][0].update(max_exp_avg_sq=FixtureTensor([.1, .2])),
])
def test_adamw_rejects_corrupt_identity_hyperparameters_and_moments(helper, mutate):
    value = optimizer()
    mutate(value)
    with pytest.raises(ValueError):
        helper.inspect_optimizer(value, 63, FAKE_TORCH)


@pytest.mark.parametrize("field,value", [("weight_decay", False), ("betas", [.9, .999])])
def test_adamw_requires_exact_saved_scalar_and_tuple_types(helper, field, value):
    saved = optimizer()
    saved["param_groups"][0][field] = value
    with pytest.raises(ValueError):
        helper.inspect_optimizer(saved, 63, FAKE_TORCH)


def test_model_weight_cannot_be_relabelled_as_integer_to_bypass_finite_scan(helper, monkeypatch):
    anchor = FixtureTensor([0.] * (21504 * 4), (1, 21504, 4))
    mask = FixtureTensor([True] * 20744 + [False] * 760, (1, 21504, 1), dtype="bool")
    monkeypatch.setattr(helper, "expected_anchors", lambda _: (anchor, mask))
    settings = {"explicit_fixture": True}
    binding = {"settings_sha256": contract.fingerprint(settings)}
    reference = {"decoder.anchors": anchor, "decoder.valid_mask": mask,
                 "explicit_fixture.weight": FixtureTensor([.1])}
    state = {**progress(), **contract.PRECISION, "binding": binding, "settings": settings,
             "model": {**reference, "explicit_fixture.weight": FixtureTensor([1], dtype="int64")},
             "optimizer": optimizer(), "scaler": {}, "python_rng": random.Random(42).getstate(),
             "torch_rng": FixtureTensor([1], dtype="uint8"),
             "cuda_rng": [FixtureTensor([1], dtype="uint8")]}
    with pytest.raises(ValueError):
        helper.inspect_state(state, reference, FAKE_TORCH, {"binding": binding})


def prepared_torch(site, *, cuda_initialized=False):
    # Exact pinned Torch imports register two nested-tensor user safe globals.
    # These are inert objects in this fixture, never imported Torch classes.
    added = [object(), object()]
    events = []
    serialization = SimpleNamespace(
        get_safe_globals=lambda: list(added),
        clear_safe_globals=lambda: (events.append("clear"), added.clear()),
    )
    value = SimpleNamespace(__file__=str(site / "torch/__init__.py"), __version__="2.9.1+cu128",
                            version=SimpleNamespace(cuda="12.8"), serialization=serialization,
                            cuda=SimpleNamespace(is_initialized=lambda: cuda_initialized))
    return value, added, events


def test_pinned_import_defaults_are_cleared_before_actual_bounded_load(helper, tmp_path, monkeypatch):
    site = tmp_path / "site"
    (site / "torch").mkdir(parents=True)
    (site / "torch/__init__.py").write_bytes(b"explicit fixture origin")
    torch, added, events = prepared_torch(site)
    assert len(added) == 2
    assert helper.prepare_weights_only_cpu_torch(torch, site) is True
    assert added == [] and events == ["clear"]
    payload = tmp_path / "fixture-payload"
    payload.write_bytes(b"four")
    # Windows lazily updates timestamp metadata; normalize only this fixture's
    # identity key while production retains all Linux FD/path fields.
    monkeypatch.setattr(helper, "key", lambda value: (value.st_dev, value.st_ino, value.st_size))
    monkeypatch.setattr(os, "O_NOFOLLOW", getattr(os, "O_NOFOLLOW", 0), raising=False)
    monkeypatch.setattr(os, "O_NONBLOCK", getattr(os, "O_NONBLOCK", 0), raising=False)

    def load(reader, **kwargs):
        assert added == []
        assert kwargs == {"map_location": "cpu", "weights_only": True, "mmap": False}
        assert reader.read(4) == b"four"
        events.append("weights_only_load")
        return {"explicit_fixture": True}

    torch.load = load
    result = helper.bounded_load(payload, payload.lstat(), SimpleNamespace(checked=lambda path: path.lstat()),
                                 torch, SimpleNamespace(sample=lambda: None))
    assert result == {"explicit_fixture": True}
    assert events == ["clear", "weights_only_load"]


def test_reintroduced_safe_global_rejects_before_deserialization(helper, tmp_path):
    torch, added, _ = prepared_torch(tmp_path)
    helper.prepare_weights_only_cpu_torch(torch, tmp_path)
    added.append(object())
    torch.load = lambda *_args, **_kwargs: pytest.fail("an added allowlist must reject before load")
    with pytest.raises(ValueError, match="empty_safe_globals_required"):
        helper.bounded_load(tmp_path / "never-opened", None, None, torch, None)


def test_cpu_preparation_rejects_already_initialized_cuda(helper, tmp_path):
    torch, added, events = prepared_torch(tmp_path, cuda_initialized=True)
    with pytest.raises(ValueError, match="pinned_cpu_torch_required"):
        helper.prepare_weights_only_cpu_torch(torch, tmp_path)
    assert len(added) == 2 and events == []
