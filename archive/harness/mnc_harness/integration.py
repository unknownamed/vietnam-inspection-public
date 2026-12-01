"""Explicit candidate wiring. Importing this module starts no jobs or services."""

import json
from pathlib import Path

from .api import create_app
from .adapters.rtdetr import RtdetrAdapter, validate_manifest
from .model_port import ExecutionPolicy, ModelRegistration
from .research import ResearchController


DEFAULT_MODEL_MANIFEST = Path(__file__).resolve().parent.parent / "configs" / "models" / "rtdetr_r18_baseline.json"
DEFAULT_MODEL_PYTHON = Path(__file__).resolve().parent.parent / "runtime" / "environments" / "rtdetr-cpu" / "Scripts" / "python.exe"


def create_baseline_app(
    data_dir: Path | None = None,
    *,
    model_manifest: Path = DEFAULT_MODEL_MANIFEST,
    model_python: Path = DEFAULT_MODEL_PYTHON,
    execution_policy: ExecutionPolicy | None = None,
    research_controller: ResearchController | None = None,
):
    """Wire the frozen CPU candidate, paused by default and never production-selected.

    Execution must be enabled by trusted application code. Web input and model
    manifests cannot enable it. This does not start the FastAPI server.
    """
    from .process_runner import CpuWorkerExecutor

    policy = execution_policy or ExecutionPolicy()
    manifest = validate_manifest(json.loads(Path(model_manifest).read_text(encoding="utf-8")))
    location = Path(data_dir) if data_dir is not None else Path.cwd() / "runtime" / "product"
    executor = CpuWorkerExecutor(location / "model-jobs", python_executable=model_python,
                                 execution_enabled=policy.inference_enabled)
    adapter = RtdetrAdapter(manifest, executor=executor)
    registration = ModelRegistration(adapter.model_id, adapter.model_version, adapter.display_name)
    return create_app(location, execution_policy=policy, adapter=adapter, model_registration=registration,
                       research_controller=research_controller)
