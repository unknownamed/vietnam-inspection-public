"""Build content-addressed candidates without importing or executing their code.

Only a server-selected source snapshot is read. Candidate text has no authority
to select an original project, a shell command, data, labels or an evaluator.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import sqlite3
import stat
from types import MappingProxyType
from typing import Mapping, Sequence
import unicodedata

from .planning import PlanProposal


def canonical(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _digest(value: str) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


_PROTECTED = frozenset({
    "data", "dataset", "datasets", "label", "labels", "groundtruth", "ground_truth",
    "evaluation", "evaluator", "evaluators", "policy", "policies", "ledger", "ledgers",
    "credential", "credentials", "secret", "secrets", "token", "tokens", "password",
    "model", "models", "weights", "reference", "references", "refs", "test", "tests",
})
_RESERVED = frozenset({"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
                       *(f"lpt{i}" for i in range(1, 10))})


def _relative(value: str) -> str:
    if (not isinstance(value, str) or not value or "\\" in value or ":" in value
            or "\x00" in value or unicodedata.normalize("NFC", value) != value):
        raise ValueError("candidate_path_invalid")
    path = PurePosixPath(value)
    if (path.is_absolute() or PureWindowsPath(value).drive or str(path) != value
            or any(part in ("", ".", "..") for part in value.split("/"))):
        raise ValueError("candidate_path_invalid")
    for part in path.parts:
        if (part.endswith((" ", ".")) or part.startswith(".")
                or any(character in part for character in '<>"|?*')
                or any(ord(character) < 32 for character in part)
                or part.split(".")[0].casefold() in _RESERVED):
            raise ValueError("candidate_path_invalid")
        words = set(re.split(r"[^a-z0-9]+", PurePosixPath(part).stem.casefold()))
        if words & _PROTECTED or PurePosixPath(part).stem.casefold() in _PROTECTED:
            raise ValueError("candidate_path_protected")
    if path.suffix not in (".py", ".json"):
        raise ValueError("candidate_source_type_invalid")
    return value


def _plain(path: Path):
    """Reject links and Windows reparse points in every existing ancestor."""
    for current in (path, *path.parents):
        if current.is_symlink():
            raise ValueError("candidate_link_forbidden")
        if current.exists():
            info = current.lstat()
            if getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
                raise ValueError("candidate_link_forbidden")


def _paths(values: Sequence[str]) -> tuple[str, ...]:
    result = tuple(_relative(value) for value in values)
    if not result or len(result) > 512 or len({value.casefold() for value in result}) != len(result):
        raise ValueError("candidate_source_set_invalid")
    # A file cannot also be the parent of another file.
    folded = {value.casefold() for value in result}
    if any(str(parent).casefold() in folded for value in result
           for parent in PurePosixPath(value).parents if str(parent) != "."):
        raise ValueError("candidate_source_set_invalid")
    return result


@dataclass(frozen=True, kw_only=True)
class SourceChange:
    path: str
    prior_sha256: str | None  # None means add; an edit must pin its exact old bytes.
    source: str

    def __post_init__(self):
        _relative(self.path)
        if self.prior_sha256 is not None and not _digest(self.prior_sha256):
            raise ValueError("candidate_prior_hash_invalid")
        if not isinstance(self.source, str):
            raise ValueError("candidate_source_invalid")


@dataclass(frozen=True, kw_only=True)
class SeedSnapshot:
    root: Path
    allowed_files: tuple[str, ...]
    expected_fingerprint: str

    def __post_init__(self):
        object.__setattr__(self, "root", Path(self.root).absolute())
        object.__setattr__(self, "allowed_files", _paths(self.allowed_files))
        if not _digest(self.expected_fingerprint):
            raise ValueError("candidate_seed_hash_invalid")


def inspect_seed(root: Path, allowed_files: Sequence[str]) -> str:
    """Explicit registration helper; reads only the allowlisted source files."""
    return _source_fingerprint(_read_seed(Path(root).absolute(), _paths(allowed_files)))


def read_seed(seed: SeedSnapshot) -> Mapping[str, str]:
    """Read the registered UTF-8 source set, refusing a changed baseline."""
    files = _read_seed(seed.root, seed.allowed_files)
    if _source_fingerprint(files) != seed.expected_fingerprint:
        raise ValueError("candidate_seed_changed")
    try:
        return MappingProxyType({path: raw.decode("utf-8") for path, raw in files.items()})
    except UnicodeError:
        raise ValueError("candidate_source_encoding_invalid") from None


def validate_addition(seed: SeedSnapshot, relative: str):
    """New source may extend registered source directories, never hidden originals."""
    _relative(relative)
    parent = PurePosixPath(relative).parent
    directories = {PurePosixPath(name).parent for name in seed.allowed_files}
    if not any(parent == directory or directory in parent.parents for directory in directories):
        raise ValueError("candidate_addition_unregistered")
    destination = seed.root / relative
    _plain(destination)
    for ancestor in destination.parents:
        if ancestor == seed.root:
            break
        if ancestor.exists() and not ancestor.is_dir():
            raise ValueError("candidate_path_collision")
    if destination.exists():
        raise ValueError("candidate_addition_existing")


def _read_seed(root: Path, paths: tuple[str, ...]) -> dict[str, bytes]:
    _plain(root)
    if not root.is_dir():
        raise ValueError("candidate_seed_missing")
    result = {}
    for relative in paths:
        path = root / relative
        _plain(path)
        if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("candidate_seed_file_missing")
        if path.stat().st_size > 2_000_000:
            raise ValueError("candidate_source_too_large")
        result[relative] = path.read_bytes()
    if sum(map(len, result.values())) > 16_000_000:
        raise ValueError("candidate_source_too_large")
    return result


def _source_fingerprint(files: Mapping[str, bytes]) -> str:
    return sha256(canonical({path: sha256(raw) for path, raw in files.items()}).encode())


def _content_fingerprint(files: Mapping[str, bytes]) -> str:
    # Relative paths affect entrypoints/imports/config lookup. A root directory
    # alias or proposal name does not; a different executable layout does.
    return sha256(canonical({path: sha256(raw) for path, raw in files.items()}).encode())


@dataclass(frozen=True, kw_only=True)
class CandidateSnapshot:
    fingerprint: str
    workspace: Path
    manifest_path: Path
    baseline_fingerprint: str
    file_hashes: Mapping[str, str]
    manifest_sha256: str = ""

    def __post_init__(self):
        object.__setattr__(self, "file_hashes", MappingProxyType(dict(self.file_hashes)))


class CandidateStore:
    """Exclusive artifact reservations and append-only phase receipts.

    Construction is inert. Materialization uses mkdir(exist_ok=False), preserving
    completed, failed and interrupted reservations across processes/restarts.
    """

    def __init__(self, root: Path):
        self.root = Path(root).absolute()

    def materialize(self, seed: SeedSnapshot, changes: Sequence[SourceChange], *,
                    proposal_ref: str, proposal: PlanProposal) -> CandidateSnapshot:
        if not _digest(proposal_ref) or not isinstance(proposal, PlanProposal):
            raise ValueError("candidate_proposal_invalid")
        if not isinstance(seed, SeedSnapshot):
            raise ValueError("candidate_seed_invalid")
        originals = _read_seed(seed.root, seed.allowed_files)
        if _source_fingerprint(originals) != seed.expected_fingerprint:
            raise ValueError("candidate_seed_changed")
        if not changes or len(changes) > 128 or not all(isinstance(item, SourceChange) for item in changes):
            raise ValueError("candidate_changes_invalid")
        _paths(tuple(change.path for change in changes))
        files = dict(originals)
        spelling = {path.casefold(): path for path in files}
        for change in changes:
            if change.path.casefold() in spelling and spelling[change.path.casefold()] != change.path:
                raise ValueError("candidate_path_collision")
            prior = originals.get(change.path)
            if ((prior is None and change.prior_sha256 is not None)
                    or (prior is not None and sha256(prior) != change.prior_sha256)):
                raise ValueError("candidate_prior_hash_mismatch")
            if prior is None:
                validate_addition(seed, change.path)
            raw = change.source.encode("utf-8")
            if len(raw) > 2_000_000:
                raise ValueError("candidate_source_too_large")
            files[change.path] = raw
        _paths(tuple(files))
        fingerprint = _content_fingerprint(files)
        if fingerprint == _content_fingerprint(originals):
            raise ValueError("candidate_no_effective_change")
        if sum(map(len, files.values())) > 16_000_000:
            raise ValueError("candidate_source_too_large")
        if self.root == seed.root or self.root.is_relative_to(seed.root) or seed.root.is_relative_to(self.root):
            raise ValueError("candidate_seed_store_overlap")
        _plain(self.root)
        self.root.mkdir(parents=True, exist_ok=True)
        directory = self.root / fingerprint
        try:
            directory.mkdir(exist_ok=False)
        except FileExistsError:
            raise ValueError("duplicate_candidate_artifact") from None
        workspace = directory / "workspace"
        hashes = {path: sha256(raw) for path, raw in files.items()}
        manifest = {
            "schema_version": 1, "fingerprint": fingerprint,
            "baseline_fingerprint": seed.expected_fingerprint,
            "proposal_ref": proposal_ref, "proposal": proposal.model_dump(mode="json"),
            "allowed_source_set": sorted(seed.allowed_files), "file_hashes": hashes,
            "original_hashes_before": {path: sha256(raw) for path, raw in originals.items()},
            "static_validation": "syntax_only_no_execution",
        }
        snapshot = CandidateSnapshot(fingerprint=fingerprint, workspace=workspace,
                                     manifest_path=directory / "manifest.json",
                                     baseline_fingerprint=seed.expected_fingerprint, file_hashes=hashes)
        try:
            self.append_receipt(snapshot, "materialization", state="reserved")
            workspace.mkdir(exist_ok=False)
            for relative, raw in files.items():
                destination = workspace / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("xb") as stream:
                    stream.write(raw)
            # No bytecode is written and no candidate imports/top-level code run.
            # Reserve first: the same failed syntax cannot be submitted again
            # under a renamed proposal or method description.
            for path, raw in files.items():
                try:
                    if path.endswith(".py"):
                        compile(raw, path, "exec", dont_inherit=True)
                    else:
                        json.loads(raw, parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
                except (SyntaxError, ValueError, UnicodeError, RecursionError):
                    raise ValueError("candidate_static_validation_failed") from None
            after = _read_seed(seed.root, seed.allowed_files)
            manifest["original_hashes_after"] = {path: sha256(raw) for path, raw in after.items()}
            if _source_fingerprint(after) != seed.expected_fingerprint:
                raise ValueError("candidate_seed_changed")
            with snapshot.manifest_path.open("x", encoding="utf-8") as stream:
                stream.write(canonical(manifest))
            snapshot = replace(snapshot, manifest_sha256=sha256(snapshot.manifest_path.read_bytes()))
            self.verify(snapshot)
            self.append_receipt(snapshot, "materialization", state="ready")
        except BaseException:
            if not snapshot.manifest_path.exists():
                manifest["static_validation"] = "failed_or_incomplete"
                with snapshot.manifest_path.open("x", encoding="utf-8") as stream:
                    stream.write(canonical(manifest))
            self.append_receipt(snapshot, "materialization", state="failed")
            raise
        return snapshot

    def verify(self, snapshot: CandidateSnapshot):
        directory = self.root / snapshot.fingerprint
        if (not _digest(snapshot.fingerprint) or snapshot.workspace != directory / "workspace"
                or snapshot.manifest_path != directory / "manifest.json"):
            raise ValueError("candidate_snapshot_invalid")
        _plain(snapshot.manifest_path)
        _plain(snapshot.workspace)
        manifest_bytes = snapshot.manifest_path.read_bytes()
        if sha256(manifest_bytes) != snapshot.manifest_sha256:
            raise ValueError("candidate_manifest_changed")
        raw = json.loads(manifest_bytes)
        if (raw["fingerprint"] != snapshot.fingerprint
                or raw["baseline_fingerprint"] != snapshot.baseline_fingerprint
                or raw["file_hashes"] != dict(snapshot.file_hashes)):
            raise ValueError("candidate_manifest_changed")
        actual = {}
        for path in snapshot.workspace.rglob("*"):
            _plain(path)
            if path.is_file():
                relative = path.relative_to(snapshot.workspace).as_posix()
                _relative(relative)
                if path.stat().st_size > 2_000_000:
                    raise ValueError("candidate_artifact_changed")
                actual[relative] = path.read_bytes()
        if ({path: sha256(content) for path, content in actual.items()} != dict(snapshot.file_hashes)
                or _content_fingerprint(actual) != snapshot.fingerprint):
            raise ValueError("candidate_artifact_changed")

    def append_receipt(self, snapshot: CandidateSnapshot, phase: str, **details):
        if not re.fullmatch(r"[a-z][a-z_]{0,40}", phase):
            raise ValueError("candidate_receipt_phase_invalid")
        directory = self.root / snapshot.fingerprint
        _plain(directory)
        if not _digest(snapshot.fingerprint) or not directory.is_dir():
            raise ValueError("candidate_snapshot_invalid")
        path = directory / "receipts.sqlite3"
        _plain(path)
        with sqlite3.connect(path, timeout=10) as db:
            db.execute("CREATE TABLE IF NOT EXISTS receipts (id INTEGER PRIMARY KEY, at TEXT NOT NULL, phase TEXT NOT NULL, details TEXT NOT NULL)")
            db.execute("INSERT INTO receipts(at,phase,details) VALUES (?,?,?)",
                       (datetime.now(timezone.utc).isoformat(), phase, canonical(details)))
