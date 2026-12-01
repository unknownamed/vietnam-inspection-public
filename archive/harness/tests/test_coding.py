"""Structured coding uses explicit synthetic transports; no AI/child processes."""

from copy import deepcopy
from pathlib import Path
import json
import sqlite3

import pytest

from mnc_harness.candidates import SeedSnapshot, inspect_seed, read_seed, sha256
from mnc_harness.codex_transport import CodexCliTransport, NATIVE_VERSION
from mnc_harness.coding import CodexCandidateBuilder
from mnc_harness.experiments import TokenUsage
from mnc_harness.research import ExecutionPaused, ProviderFailure
from test_candidates import synthetic_proposal, synthetic_seed


USAGE = {"input_tokens": 31, "output_tokens": 19,
         "cached_input_tokens": 7, "reasoning_output_tokens": None}


class SyntheticTransport:
    fingerprint = "b" * 64

    def __init__(self, value):
        self.value = value
        self.calls = []

    def __call__(self, request):
        self.calls.append(deepcopy(request))
        if isinstance(self.value, BaseException):
            raise self.value
        return deepcopy(self.value)


def response(seed, *, changes=None, **updates):
    return {"schema_version": 1, "ok": True, "error_code": None, "cleanup_verified": True,
            "receipt_path": None, "usage": deepcopy(USAGE),
            "proposal": {"changes": changes if changes is not None else [
                {"path": "adapter.py", "prior_sha256": sha256((seed.root / "adapter.py").read_bytes()),
                 "source": "THRESHOLD = 2\n"}]}} | updates


def subject(tmp_path, *, value=None, enabled=True):
    seed = synthetic_seed(tmp_path)
    transport = SyntheticTransport(response(seed) if value is None else value)
    return CodexCandidateBuilder(tmp_path / "coding", transport, execution_enabled=enabled), seed, transport


def rows(builder):
    with sqlite3.connect(builder.path) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute("SELECT * FROM builds")]


def test_default_disabled_and_readiness_have_no_transport_calls_or_files(tmp_path, monkeypatch):
    builder, seed, transport = subject(tmp_path, enabled=False)
    with pytest.raises(ExecutionPaused):
        builder(synthetic_proposal(), seed)
    assert builder.status()["request_count"] == 0 and not builder.root.exists()
    with monkeypatch.context() as patch:
        def forbidden(*args, **kwargs):
            raise AssertionError("readiness must not read/write files")
        patch.setattr(Path, "open", forbidden)
        patch.setattr(Path, "stat", forbidden)
        patch.setattr(Path, "mkdir", forbidden)
        assert builder.readiness()["reason"] == "execution_paused"
        builder.execution_enabled = True
        assert builder.readiness()["ready"] is True
        transport.execution_enabled = False
        assert builder.readiness()["reason"] == "build_transport_disabled"
    assert transport.calls == [] and not builder.root.exists()


def test_real_transport_snapshot_readiness_fails_closed_without_opening_binary(tmp_path, monkeypatch):
    transport = CodexCliTransport(tmp_path / "transport", tmp_path / "missing.exe", execution_enabled=True)
    builder = CodexCandidateBuilder(tmp_path / "coding", transport, execution_enabled=True)
    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", lambda *a, **k: pytest.fail("readiness opened a file"))
        patch.setattr(Path, "stat", lambda *a, **k: pytest.fail("readiness statted a file"))
        assert builder.readiness()["reason"] == "build_transport_configuration_incomplete"
    assert not builder.root.exists()


def test_registered_fake_and_native_configuration_checks_do_not_invoke_transport(tmp_path):
    builder, seed, fake = subject(tmp_path)
    fake.fingerprint = "Z" * 64
    with pytest.raises(ProviderFailure, match="build_transport_unregistered") as error:
        builder(synthetic_proposal(), seed)
    assert error.value.consumed_tokens == 0 and fake.calls == [] and not builder.root.exists()


def test_optional_nested_readiness_is_fail_closed_but_not_required_for_fakes(tmp_path):
    builder, seed, fake = subject(tmp_path)
    assert builder.readiness()["ready"] is True
    fake.readiness = lambda: {"ready": False, "reason": "synthetic missing worker"}
    assert builder.readiness()["reason"] == "build_transport_not_ready"
    with pytest.raises(ProviderFailure, match="build_transport_not_ready"):
        builder(synthetic_proposal(), seed)
    fake.readiness = lambda: {"ready": 1}
    assert builder.readiness()["ready"] is False
    assert fake.calls == [] and not builder.root.exists()


def test_builder_returns_exact_token_dataclass_and_keeps_only_allowlisted_source(tmp_path):
    builder, seed, transport = subject(tmp_path)
    (seed.root / "private-not-allowlisted.json").write_bytes(b'"PRIVATE_INPUT_SENTINEL"')
    output = builder(synthetic_proposal(), seed)
    assert isinstance(output.usage, TokenUsage) and output.usage.total == 50
    assert output.usage.cached_input_tokens == 7 and output.usage.reasoning_output_tokens is None
    assert output.changes[0].source == "THRESHOLD = 2\n" and output.cleanup_verified is True
    request = transport.calls[0]
    assert set(request) == {"prompt", "schema"}
    assert "PRIVATE_INPUT_SENTINEL" not in request["prompt"]
    assert "SOURCE_DATA_BEGIN" in request["prompt"]
    row = rows(builder)[0]
    assert row["state"] == "succeeded" and row["tokens"] == 50 and row["cleanup_verified"] == 1
    assert json.loads(row["usage_json"])["input_tokens"] == 31
    assert "source" not in json.loads(row["changes_json"])[0]
    assert builder.status()["reported_tokens"] == 50
    renamed = synthetic_proposal("A different name and desired outcome")
    with pytest.raises(ProviderFailure, match="duplicate_build_request") as caught:
        builder(renamed, seed)
    assert caught.value.consumed_tokens == 0 and len(transport.calls) == 1


def test_safe_additions_are_scoped_to_registered_directories_and_missing_sources(tmp_path):
    root = tmp_path / "seed"
    (root / "src").mkdir(parents=True)
    (root / "src" / "adapter.py").write_bytes(b"x=1\n")
    (root / "src" / "hidden.py").write_bytes(b"DO_NOT_READ=True\n")
    seed = SeedSnapshot(root=root, allowed_files=("src/adapter.py",),
                        expected_fingerprint=inspect_seed(root, ("src/adapter.py",)))
    add = {"path": "src/helpers/resize.py", "prior_sha256": None, "source": "def resize(image): return image\n"}
    transport = SyntheticTransport(response(seed, changes=[add]))
    builder = CodexCandidateBuilder(tmp_path / "coding", transport, execution_enabled=True)
    assert builder(synthetic_proposal(), seed).changes[0].prior_sha256 is None
    assert not (root / add["path"]).exists()
    for index, bad in enumerate((add | {"path": "outside/helper.py"}, add | {"path": "src/hidden.py"},
                                 add | {"path": "src/weights.bin"}, add | {"path": "src/labels.json"},
                                 add | {"path": "src/../escape.py"}, add | {"prior_sha256": "f" * 64})):
        invalid = CodexCandidateBuilder(tmp_path / f"invalid-{index}",
                                       SyntheticTransport(response(seed, changes=[bad])), execution_enabled=True)
        with pytest.raises(ProviderFailure, match="invalid_candidate_proposal") as error:
            invalid(synthetic_proposal(), seed)
        assert error.value.consumed_tokens == 50


@pytest.mark.parametrize("alteration", [
    lambda value: value["proposal"]["changes"][0].update(path="../adapter.py"),
    lambda value: value["proposal"]["changes"][0].update(path="policy.json"),
    lambda value: value["proposal"]["changes"][0].update(prior_sha256="0" * 64),
    lambda value: value["proposal"].update(shell="never granted"),
    lambda value: value["proposal"]["changes"].append(deepcopy(value["proposal"]["changes"][0])),
    lambda value: value["proposal"]["changes"][0].update(source="THRESHOLD = 1\n"),
    lambda value: value.update(receipt_path=123),
    lambda value: value.update(unexpected="bad envelope"),
])
def test_invalid_edits_preserve_real_cost_cleanup_and_failed_request_dedup(tmp_path, alteration):
    builder, seed, transport = subject(tmp_path)
    alteration(transport.value)
    with pytest.raises(ProviderFailure, match="invalid_candidate_proposal") as error:
        builder(synthetic_proposal(), seed)
    assert error.value.consumed_tokens == 50 and error.value.cleanup_verified is True
    assert rows(builder)[0]["state"] == "failed"
    with pytest.raises(ProviderFailure, match="duplicate_build_request"):
        builder(synthetic_proposal("rename does not retry failed work"), seed)
    assert len(transport.calls) == 1


def test_bad_usage_breakdown_cannot_erase_input_output_cost_or_cleanup(tmp_path):
    builder, seed, transport = subject(tmp_path)
    transport.value["usage"]["cached_input_tokens"] = 32
    with pytest.raises(ProviderFailure, match="build_usage_invalid") as error:
        builder(synthetic_proposal(), seed)
    assert error.value.consumed_tokens == 50 and error.value.cleanup_verified is True
    assert json.loads(rows(builder)[0]["usage_json"])["cached_input_tokens"] == 32


@pytest.mark.parametrize("error", [
    ProviderFailure("fake_transport_failed", consumed_tokens=17, cleanup_verified=True),
    ProviderFailure("fake_transport_failed", consumed_tokens=None, cleanup_verified=None),
    ProviderFailure("fake_transport_failed", consumed_tokens=17, cleanup_verified=False),
])
def test_provider_failure_cost_and_cleanup_unknown_holds_are_durable(tmp_path, error):
    builder, seed, transport = subject(tmp_path, value=error)
    with pytest.raises(ProviderFailure, match="fake_transport_failed") as caught:
        builder(synthetic_proposal(), seed)
    assert caught.value.consumed_tokens == error.consumed_tokens
    assert caught.value.cleanup_verified is error.cleanup_verified
    expected_hold = error.cleanup_verified is not True or error.consumed_tokens is None
    assert builder.status()["reconciliation_required"] is expected_hold
    with pytest.raises(ProviderFailure, match="build_reconciliation_required" if expected_hold else "duplicate_build_request"):
        builder(synthetic_proposal(), seed)
    assert len(transport.calls) == 1


def test_pending_request_and_unknown_return_usage_block_other_methods(tmp_path):
    builder, seed, transport = subject(tmp_path)
    transport.value["usage"] = None
    with pytest.raises(ProviderFailure, match="build_usage_unknown") as error:
        builder(synthetic_proposal(), seed)
    assert error.value.consumed_tokens is None and error.value.cleanup_verified is True
    assert builder.status()["unknown_usage_records"] == 1
    with pytest.raises(ProviderFailure, match="build_reconciliation_required"):
        builder(synthetic_proposal("new method name"), seed)
    assert len(transport.calls) == 1


def test_source_or_transport_change_during_failure_retains_known_cost(tmp_path):
    builder, seed, transport = subject(tmp_path)

    class MutatingTransport(SyntheticTransport):
        def __call__(self, request):
            (seed.root / "adapter.py").write_bytes(b"x=999\n")
            raise ProviderFailure("fake_transport_failed", consumed_tokens=23, cleanup_verified=True)

    builder.transport = MutatingTransport(None)
    with pytest.raises(ProviderFailure, match="build_inputs_changed") as error:
        builder(synthetic_proposal(), seed)
    assert error.value.consumed_tokens == 23 and rows(builder)[0]["tokens"] == 23


def test_malformed_response_extracts_cleanup_before_usage_validation(tmp_path):
    builder, seed, transport = subject(tmp_path)
    transport.value["usage"] = USAGE | {"private_field": "DO_NOT_PERSIST_SENTINEL"}
    with pytest.raises(ProviderFailure, match="build_usage_invalid") as error:
        builder(synthetic_proposal(), seed)
    assert error.value.cleanup_verified is True and error.value.consumed_tokens == 50
    assert b"DO_NOT_PERSIST_SENTINEL" not in builder.path.read_bytes()
