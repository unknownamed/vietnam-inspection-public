"""Private Windows Job child for the explicitly enabled native Codex planner.

Only a bounded final JSON proposal and observed usage leave this worker. Raw
events, reasoning, stderr, credentials and the prompt are never logged.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from uuid import uuid4

from .codex_transport import (
    DISABLED_FEATURES, MAX_LINE_BYTES, MAX_STREAM_BYTES, NATIVE_VERSION,
    _digest, _strict_json, valid_usage,
)


def _outcome(error_code=None, *, proposal=None, usage=None):
    return {"schema_version": 1, "ok": error_code is None, "proposal": proposal if error_code is None else None,
            "usage": usage, "error_code": error_code}


def native_command(manifest, schema_path: Path, last_path: Path) -> list[str]:
    command = [manifest["executable"], "exec", "--ignore-user-config"]
    for feature in DISABLED_FEATURES:
        command.extend(("--disable", feature))
    for value in ('approval_policy="never"', 'web_search="disabled"',
                  'model_reasoning_effort=' + json.dumps(manifest["reasoning_effort"])):
        command.extend(("-c", value))
    if manifest["requested_model"] is not None:
        command.extend(("--model", manifest["requested_model"]))
    command.extend(("--json", "--sandbox", "read-only", "--ephemeral", "--skip-git-repo-check",
                    "--output-schema", str(schema_path), "--output-last-message", str(last_path), "-"))
    return command


def _matches(value, schema, root=None, depth=0):
    """Conservative JSON-schema checks for the planner's explicit output shape."""
    if depth > 64 or type(schema) is not dict:
        return False
    root = schema if root is None else root
    if "$ref" in schema:
        ref = schema["$ref"]
        if not isinstance(ref, str) or not ref.startswith("#/$defs/"):
            return False
        target = root.get("$defs", {}).get(ref[len("#/$defs/"):])
        return _matches(value, target, root, depth + 1)
    if "anyOf" in schema and not any(_matches(value, child, root, depth + 1) for child in schema["anyOf"]):
        return False
    if "oneOf" in schema and sum(_matches(value, child, root, depth + 1) for child in schema["oneOf"]) != 1:
        return False
    if "enum" in schema and not any(type(value) is type(item) and value == item for item in schema["enum"]):
        return False
    if "const" in schema and (type(value) is not type(schema["const"]) or value != schema["const"]):
        return False
    types = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool, "null": type(None)}
    expected = schema.get("type")
    if expected is not None:
        alternatives = expected if isinstance(expected, list) else [expected]
        if not any(kind in types and isinstance(value, types[kind]) and not (kind in {"integer", "number"} and isinstance(value, bool)) for kind in alternatives):
            return False
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        if not set(schema.get("required", ())).issubset(value):
            return False
        if schema.get("additionalProperties") is False and set(value) - set(properties):
            return False
        for key, child in value.items():
            child_schema = properties.get(key, schema.get("additionalProperties", {}))
            if type(child_schema) is dict and not _matches(child, child_schema, root, depth + 1):
                return False
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get("maxItems", MAX_STREAM_BYTES):
            return False
        if "items" in schema and not all(_matches(item, schema["items"], root, depth + 1) for item in value):
            return False
    if isinstance(value, str) and (len(value) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", MAX_STREAM_BYTES)):
        return False
    if type(value) in (int, float):
        if ("minimum" in schema and value < schema["minimum"]) or ("maximum" in schema and value > schema["maximum"]):
            return False
    return True


class NativeEvents:
    """Consume and discard JSONL. Never retain event bodies or reasoning text."""

    def __init__(self, checkpoint: Path):
        self.checkpoint = checkpoint
        self.usage = None
        self.final_message = None
        self.failure = None
        self.completed = 0
        self.lock = threading.Lock()

    def fail(self, code):
        self.failure = self.failure or code

    def line(self, raw: bytes):
        try:
            value = _strict_json(raw)
        except (ValueError, UnicodeError, RecursionError):
            self.fail("codex_invalid_event_json")
            return
        if type(value) is not dict:
            self.fail("codex_invalid_event_json")
            return
        kind = value.get("type")
        if kind == "turn.completed":
            self.completed += 1
            observed = value.get("usage")
            if type(observed) is dict:
                observed = {key: observed.get(key) for key in
                            ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens")}
            if not valid_usage(observed):
                self.fail("codex_usage_unknown")
                return
            if self.usage is not None:
                self.fail("codex_multiple_turns")
                observed = {key: (self.usage[key] + observed[key] if self.usage[key] is not None and observed[key] is not None else None)
                            for key in observed}
            self.usage = observed
            temporary = self.checkpoint.with_suffix(".tmp")
            temporary.write_text(json.dumps(observed, allow_nan=False), encoding="utf-8")
            temporary.replace(self.checkpoint)
        elif kind == "turn.failed":
            self.fail("codex_turn_failed")
        elif kind == "item.completed":
            item = value.get("item")
            if type(item) is dict and item.get("type") == "agent_message":
                message = item.get("text")
                if isinstance(message, str):
                    self.final_message = message


def _drain(stream, state: NativeEvents):
    pending, total = bytearray(), 0
    try:
        while True:
            chunk = stream.read(16 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_STREAM_BYTES:
                with state.lock:
                    state.fail("codex_stream_too_large")
                return
            pending.extend(chunk)
            while b"\n" in pending:
                line, _, rest = pending.partition(b"\n")
                pending = bytearray(rest)
                with state.lock:
                    if len(line) > MAX_LINE_BYTES:
                        state.fail("codex_event_line_too_large")
                        return
                    if line.strip():
                        state.line(bytes(line))
            if len(pending) > MAX_LINE_BYTES:
                with state.lock:
                    state.fail("codex_event_line_too_large")
                return
        if pending.strip():
            with state.lock:
                state.line(bytes(pending))
    except Exception:
        with state.lock:
            state.fail("codex_event_read_failed")


def _validate(manifest, runtime):
    executable, auth_home = Path(manifest["executable"]), Path(manifest["auth_home"])
    if (not executable.is_absolute() or executable.suffix.lower() != ".exe" or executable.is_symlink()
            or _digest(executable) != manifest["executable_sha256"]):
        raise ValueError("codex_executable_changed")
    with executable.open("rb") as stream:
        if stream.read(2) != b"MZ":
            raise ValueError("codex_native_executable_required")
    package_path = executable.parents[3] / "package.json"
    if package_path != Path(manifest["package_path"]) or _digest(package_path) != manifest["package_sha256"]:
        raise ValueError("codex_version_mismatch")
    package = _strict_json(package_path.read_bytes())
    if (package.get("name") != "@openai/codex" or package.get("version") != NATIVE_VERSION + "-win32-x64"
            or manifest["expected_native_version"] != NATIVE_VERSION):
        raise ValueError("codex_version_mismatch")
    if auth_home.is_symlink() or not auth_home.is_absolute() or not auth_home.is_dir() or auth_home.resolve().is_relative_to(runtime):
        raise ValueError("codex_auth_home_required")
    if (manifest["disabled_features"] != list(DISABLED_FEATURES) or manifest["sandbox"] != "read-only"
            or manifest["approval_policy"] != "never" or manifest["web_search"] != "disabled"
            or manifest["ephemeral"] is not True or manifest["ignore_user_config"] is not True
            or manifest["max_stream_bytes"] != MAX_STREAM_BYTES or manifest["max_line_bytes"] != MAX_LINE_BYTES):
        raise ValueError("codex_invalid_configuration")


def run(request, manifest, runtime_folder, *, popen=None):
    """``popen`` is a standard-library fake-process injection for unit tests only."""
    state = NativeEvents(Path(runtime_folder) / "usage-checkpoint.json")
    try:
        runtime = Path(runtime_folder).resolve(strict=True)
        _validate(manifest, runtime)
        if type(request) is not dict or set(request) != {"prompt", "schema"} or type(request["schema"]) is not dict or not isinstance(request["prompt"], str):
            return _outcome("codex_invalid_request")
        workspace = runtime / ("agent-" + str(uuid4()))
        workspace.mkdir(exist_ok=False)
        schema_path, last_path, prompt_path = (runtime / name for name in ("output-schema.json", "last-message.json", "prompt.txt"))
        schema_path.write_text(json.dumps(request["schema"], ensure_ascii=False, allow_nan=False), encoding="utf-8")
        prompt_path.write_text(request["prompt"], encoding="utf-8")
        # The enclosing worker already has a credential-free allowlisted environment.
        # Native authentication is read by the CLI itself from this explicit path.
        keep = {"SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "TEMP", "TMP", "CUDA_VISIBLE_DEVICES",
                "HIP_VISIBLE_DEVICES", "ROCR_VISIBLE_DEVICES", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
                "HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE", "HF_HOME", "TORCH_HOME",
                "XDG_CACHE_HOME", "MPLCONFIGDIR"}
        env = {key: value for key, value in os.environ.items() if key.upper() in keep}
        env.update({"CODEX_HOME": manifest["auth_home"], "HOME": str(workspace), "USERPROFILE": str(workspace)})
        with prompt_path.open("rb") as prompt:
            child = (popen or subprocess.Popen)(native_command(manifest, schema_path, last_path), stdin=prompt,
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, cwd=workspace,
                    shell=False, bufsize=0, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), close_fds=True)
        started = time.monotonic()
        reader = threading.Thread(target=_drain, args=(child.stdout, state), daemon=True)
        reader.start()
        timeout = max(0.01, manifest["timeout_seconds"] - min(5, manifest["timeout_seconds"] / 10))
        deadline = started + timeout
        while reader.is_alive():
            if last_path.is_symlink() or (last_path.exists() and last_path.stat().st_size > MAX_STREAM_BYTES):
                with state.lock:
                    return _outcome("codex_final_message_too_large", usage=state.usage)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                with state.lock:
                    return _outcome("codex_timeout", usage=state.usage)
            reader.join(min(0.025, remaining))
        with state.lock:
            usage = state.usage
            if reader.is_alive():
                return _outcome("codex_timeout", usage=usage)
            if state.failure is not None:
                return _outcome(state.failure, usage=usage)
            while True:
                if last_path.is_symlink() or (last_path.exists() and last_path.stat().st_size > MAX_STREAM_BYTES):
                    return _outcome("codex_final_message_too_large", usage=usage)
                exit_code = child.poll()
                if exit_code is not None:
                    break
                if time.monotonic() >= deadline:
                    return _outcome("codex_timeout", usage=usage)
                time.sleep(min(0.025, max(0, deadline - time.monotonic())))
            if exit_code != 0:
                return _outcome("codex_native_failed", usage=usage)
            if state.completed != 1 or usage is None:
                return _outcome("codex_usage_unknown", usage=usage)
            if not last_path.is_file() or last_path.is_symlink():
                return _outcome("codex_final_message_missing", usage=usage)
            with last_path.open("rb") as stream:
                final_bytes = stream.read(MAX_STREAM_BYTES + 1)
            if len(final_bytes) > MAX_STREAM_BYTES:
                return _outcome("codex_final_message_too_large", usage=usage)
            try:
                proposal = _strict_json(final_bytes)
                if state.final_message is not None and _strict_json(state.final_message) != proposal:
                    return _outcome("codex_final_message_mismatch", usage=usage)
                if type(proposal) is not dict or not _matches(proposal, request["schema"]):
                    return _outcome("codex_proposal_schema_mismatch", usage=usage)
            except (ValueError, UnicodeError, TypeError, RecursionError):
                return _outcome("codex_invalid_proposal_json", usage=usage)
            return _outcome(proposal=proposal, usage=usage)
    except Exception as error:
        code = str(error) if type(error) is ValueError and str(error).startswith("codex_") else "codex_worker_io_failed"
        return _outcome(code, usage=state.usage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("request", "manifest", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        if os.name != "nt" or not sys.dont_write_bytecode or os.environ.get("CUDA_VISIBLE_DEVICES") != "-1":
            return 1
        runtime = args.output.parent.resolve(strict=True)
        if args.output.exists() or args.request.parent.resolve() != runtime or args.manifest.parent.resolve() != runtime:
            return 1
        result = run(_strict_json(args.request.read_bytes()), _strict_json(args.manifest.read_bytes()), runtime)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, allow_nan=False)
        return 0
    except Exception:
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
