"""Closed source-only Team14 metadata guard fixtures; Root owns future execution.

Only checked AST class definitions are compiled. No app/API/engine import,
database, original history, native process observation, HTTP, model or launch.
Synthetic pins/ready data below stay in memory and confer no real authority.
"""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from types import ModuleType
import unittest
from uuid import UUID


ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "mnc_harness/Team_multi_roi_submission_v8.py"
DELEGATE = ROOT / "mnc_harness/Team_named_ROI_local_delegate_v8.py"
LOCAL = ROOT / "mnc_harness/Team_named_ROI_local_factory_v18.py"
FACTORY = ROOT / "mnc_harness/Team_named_ROI_operator_factory_v28.py"
CLI = ROOT / "tools/run-Team-named-ROI-operator-v28.py"
OWNER = ROOT / "profiles/reviewed-Team-named-ROI-local-session-v28/run-owned-Team-named-ROI-local-session-v28.py"
HELPER = ROOT / "profiles/reviewed-product-session-v7/ownership_v1.py"
PINS = {
    CACHE: "2604900e432e2fe0fcbe8f84a0af3ab5cf2ce2ff0dd0cf462f494ab42311ae48",
    DELEGATE: "b1349b9ee93b21889e993e3cc5509099ea9e4cb52c26ac6881750993d61775e3",
    LOCAL: "74a94e42199dd1c4002403cbca43ef11e3b7cf68e9b7ad0fcfa2758193e68c48",
    FACTORY: "2de77dc51e77b7237c49cdbfb10a543a03eafb3000db5aaa64f5dd56eacedeb0",
    CLI: "e199c32da19b792399318dbb5cddb5a2d3565b355cd9f13963afebd634115281",
    OWNER: "b1587cd5d8d54888947cfdb9e909d51bcf3cbd655202805dabbde9921d7232d0",
    HELPER: "e2acbd825d7b3db60903f8d8c71b9272755365bda07f74b3a8a01ddf9d0ae8e7",
}
WARM_OWNER = "00000000-0000-4000-8000-bd7662a5eeb4"
STORE_ID = "00000000-0000-4000-8000-b454f82c5857"


def checked(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[path]:
        raise AssertionError("typed28_fixture_source_changed")
    return raw


def require(value, code):
    if value is not True:
        raise ValueError(code)


def plain(value):
    value = Path(value)
    value = value if value.is_absolute() else ROOT / value
    value = value.absolute()
    require(".." not in value.parts and value.is_relative_to(ROOT), "fixture_project_path")
    return value


def definitions(filename, names, globals_):
    """Select actual literal constants/classes, skipping every source import."""
    tree = ast.parse(checked(filename), filename=str(filename))
    selected = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and all(isinstance(target, ast.Name) for target in node.targets):
            if any(target.id in names for target in node.targets):
                selected.append(node)
        elif isinstance(node, ast.ClassDef) and node.name in names:
            selected.append(node)
    module = ModuleType("_closed_" + filename.stem)
    module.__dict__.update(globals_)
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(filename), "exec"), module.__dict__)
    return module


class Fixture:
    def __init__(self, *, api="mnc_harness/team_amf_anmf_api_v14.py",
                 engine="mnc_harness/team_amf_anmf_engine_v14.py", original_v=14,
                 marker_private=False, marker_other_registration=False, restoration_v=14,
                 restore_owner=WARM_OWNER, worker_owner=WARM_OWNER, worker_other_registration=False,
                 state="actual_new_guard14_resident_ready_single_preload_no_query",
                 load_count=1, queries=0, listener_job=True, model_ready=True,
                 store_id=STORE_ID, api_ready_elsewhere=False, engine_pin_drift=False):
        self.blobs = {}

        def add(path, value):
            raw = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True).encode("utf-8")
            row = {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
            self.blobs[str(plain(path))] = raw
            return row

        self.add = add
        self.api = add(api, b"# inert API source; never imported\n")
        self.engine = add(engine, b"# inert engine source; never imported\n")
        self.original = add(f"qa-output/team-AMF-ANMF-held-source-v{original_v}/Root-reviewed-original-Team{original_v}-registration-v1.json",
                            {"source_pins": [self.api, self.engine]})
        self.other_original = add("qa-output/fixture-only-old-source.json", {"archival_only": True})
        self.store = ROOT / "runtime/team-AMF-ANMF-public-demo-v3" / store_id
        self.marker = add(self.store / "team-warm-service-identity-v3.json", {
            "schema": "team_warm_service_store_v3", "source_registration": self.other_original if marker_other_registration else self.original,
            "private_history_imported": marker_private})
        loaded = {key: load_count for key in ("model_bundle_load_count", "backbone_load_count", "head_load_count")}
        self.worker = add(ROOT / "runtime/team-AMF-ANMF-warm-workers-v3" / WARM_OWNER / "ready.json", {
            "registration": self.other_original if worker_other_registration else self.original,
            "owner_session_id": worker_owner, "state": "warm_model_and_head_loaded_quiescent",
            "model_loaded": True, "source_post_verified": True, **loaded,
            "forward_attempts": queries, "forward_completed": queries})
        ready_root = "qa-output/fixture-wrong-ready" if api_ready_elsewhere else "qa-output/team-AMF-ANMF-owned-session-v3"
        self.ready = add(ROOT / ready_root / WARM_OWNER / "ready.json", {
            "session_id": WARM_OWNER, "store": str(self.store), "listener": {"is_in_our_private_Job": listener_job},
            "model_ready": {"ready": dict(self.worker, path=str(plain(self.worker["path"]))),
                            "model_ready": model_ready, "loaded": loaded}, "model_forwards_by_parent": queries})
        self.restore = add(ROOT / f"qa-output/team-AMF-ANMF-held-source-v{restoration_v}/fixture-actual-Team14-ready.json", {
            "state": state, "owner_session_id": restore_owner, "store_id": store_id,
            "original_API_ready": self.ready, "worker_ready": self.worker,
            "status": {"loaded": {"model_bundle_load_count": load_count}},
            "new_model_queries": queries, "new_training_CAL_GT_quantization": 0})

        fixture = self

        class OriginalRegistration:
            def __init__(self, ref):
                self.ref = ref; self.raw = fixture.read(ref); self.data = json.loads(self.raw)
                self.verify()

            def verify(self):
                require(fixture.read(self.ref) == self.raw, "fixture_original_changed")
                for row in self.data["source_pins"]:
                    fixture.read(row)

        self.cache_module = definitions(CACHE, {
            "SELF", "LAUNCHER", "PROFILE", "OWNER", "ORIGINAL", "API", "ENGINE",
            "RESTORATION_NAMESPACE", "BUNDLE", "CachedAuthority"},
            {"ROOT": ROOT, "json": json, "UUID": UUID, "read": self.read,
             "path": plain, "Registration": OriginalRegistration, "require": require})
        c = self.cache_module
        approved_engine = deepcopy(self.engine)
        if engine_pin_drift:
            approved_engine["sha256"] = "0" * 64
        self.cache_data = {"review_state": "Root_reviewed_Team_warm_multi_ROI_cached_v8",
            "scope": "team-amf-anmf", "port": 8905, "new_model_calls_allowed": 0,
            "automatic_query": False, "independent_region_inference": False, "resident_service_signals_allowed": False,
            "coverage": "whole_image_analysis_mapped", "source_registration": self.original,
            "original_api_source": self.api, "original_engine_source": approved_engine,
            "data_dir": str(self.store), "store_marker": self.marker,
            "original_restoration_qualification": self.restore, "existing_warm_owner_session_id": WARM_OWNER,
            "source_pins": [add(name, b"# inert bundle source\n") for name in c.BUNDLE],
            "bridge_source_pins": [add(name, b"# inert bridge source\n") for name in (c.SELF, c.LAUNCHER, c.PROFILE, c.OWNER)]}
        self.cache_ref = add("qa-output/fixture-only-cached-registration.json", self.cache_data)

    def read(self, row):
        require(type(row) is dict and set(row) == {"path", "sha256", "bytes"}, "fixture_exact_three_pin")
        require(str(plain(row["path"])) in self.blobs, "fixture_pin_outside_closed_map")
        raw = self.blobs[str(plain(row["path"]))]
        require(type(row["bytes"]) is int and row["bytes"] == len(raw) and row["sha256"] == hashlib.sha256(raw).hexdigest(), "fixture_pin_changed")
        return raw

    def cache(self):
        return self.cache_module.CachedAuthority(self.cache_ref)

    def typed(self, mutate=lambda data: None):
        d = definitions(DELEGATE, {"SELF", "FACTORY", "JS", "CLI", "NAMES", "TEAM", "PORT", "OWNER_HELPER", "OWNER_SHA", "Authority"},
            {"ROOT": ROOT, "json": json, "UUID": UUID, "deepcopy": deepcopy,
             "read": self.read, "path": plain, "require": require, "CachedAuthority": self.cache_module.CachedAuthority})
        helper = self.add(d.OWNER_HELPER, checked(HELPER))
        def source_entry(name):
            # Shared CLI bytes must stay identical across the cached and typed
            # source graphs, just as in the real closed source union.
            raw = self.blobs.get(str(plain(name)), b"# inert typed entry source\n")
            return self.add(name, raw)
        data = {"review_state": "Root_reviewed_Team_named_ROI_local_typed_delegate_v8",
            "scope": "team-amf-anmf", "host": "127.0.0.1", "port": 8905,
            "maximum_model_queries_per_confirmed_request": 1, "maximum_backbone_forwards_per_request": 1,
            "new_optimizer_REF_CAL_GT": 0, "active_cancel_retires_original_warm_worker": True,
            **{key: False for key in ("automatic_query", "automatic_retry", "automatic_preload", "automatic_restart", "Cloud_or_public_execution", "arbitrary_upstream_or_command_allowed")},
            "cached_registration": self.cache_ref, "Team_registration": self.original,
            "original_api_source": self.api, "original_engine_source": self.engine,
            "warm_owner_session_id": WARM_OWNER, "Team_ready": self.ready,
            "source_pins": [source_entry(name) for name in d.NAMES] + [helper]}
        mutate(data)
        ref = self.add("qa-output/fixture-only-typed-registration.json", data)
        return d.Authority(ref)


class Team14Typed28BindingFixtures(unittest.TestCase):
    def setUp(self):
        self.originals = {path: checked(path) for path in PINS}
        self.addCleanup(self.post_sources)

    def post_sources(self):
        for path, raw in self.originals.items():
            self.assertEqual(path.read_bytes(), raw)

    def test_exact_metadata_bound_cache_and_typed_authority_accept_closed_fixture(self):
        f = Fixture(); cache = f.cache(); typed = f.typed()
        self.assertEqual(cache.original_ref, f.original)
        self.assertEqual(cache.store, f.store)
        self.assertEqual(typed.cached.ready_ref, f.ready)
        self.assertEqual(typed.data["original_api_source"], f.api)
        self.assertEqual(typed.data["original_engine_source"], f.engine)
        cache.verify(); typed.verify()

    def test_old_registration_history_wrong_sources_and_restoration_are_rejected(self):
        cases = [
            {"original_v": 12}, {"api": "mnc_harness/team_amf_anmf_api_v12.py"},
            {"engine": "mnc_harness/team_amf_anmf_engine_v12.py"}, {"marker_private": True},
            {"marker_other_registration": True}, {"restoration_v": 12},
            {"restore_owner": "00000000-0000-4000-8000-f6222a1106ee"},
            {"worker_owner": "00000000-0000-4000-8000-f6222a1106ee"},
            {"worker_other_registration": True}, {"state": "actual_new_guard12_resident_ready_single_preload_no_query"},
            {"load_count": 2}, {"queries": 1}, {"listener_job": False}, {"model_ready": False},
            {"api_ready_elsewhere": True}, {"engine_pin_drift": True}]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                Fixture(**case).cache()

    def test_typed_authority_rejects_upstream_policy_and_pin_divergence(self):
        changes = [lambda d: d.update(host="example.invalid"), lambda d: d.update(port=8904),
            lambda d: d.update(automatic_query=True), lambda d: d.update(arbitrary_upstream_or_command_allowed=True),
            lambda d: d.update(Team_registration={"path": "qa-output/other.json", "sha256": "0" * 64, "bytes": 1}),
            lambda d: d.update(original_engine_source={"path": "mnc_harness/other.py", "sha256": "0" * 64, "bytes": 1}),
            lambda d: d.update(warm_owner_session_id="00000000-0000-4000-8000-f6222a1106ee"),
            lambda d: d.update(Team_ready={"path": "qa-output/other-ready.json", "sha256": "0" * 64, "bytes": 1})]
        for change in changes:
            with self.subTest(change=changes.index(change)), self.assertRaises(ValueError):
                Fixture().typed(change)

    def test_existing_delegate_drain_logic_and_reused_presentation_graph_are_preserved(self):
        def class_node(path, name):
            raw = checked(path) if path in PINS else path.read_bytes()
            return next(node for node in ast.parse(raw).body if isinstance(node, ast.ClassDef) and node.name == name)

        self.assertEqual(ast.dump(class_node(DELEGATE, "Delegate"), include_attributes=False),
                         ast.dump(class_node(ROOT / "mnc_harness/Team_named_ROI_local_delegate_v7.py", "Delegate"), include_attributes=False))
        self.assertEqual(ast.dump(class_node(LOCAL, "LocalNamedROI"), include_attributes=False),
                         ast.dump(class_node(ROOT / "mnc_harness/Team_named_ROI_local_factory_v17.py", "LocalNamedROI"), include_attributes=False))
        owner = ast.parse(checked(OWNER))
        owner_cli_sha = next(ast.literal_eval(node.value) for node in owner.body if isinstance(node, ast.Assign)
                             and any(isinstance(target, ast.Name) and target.id == "CLI_SHA" for target in node.targets))
        self.assertEqual(owner_cli_sha, hashlib.sha256(checked(CLI)).hexdigest())
        factory = checked(FACTORY).decode("utf-8")
        self.assertIn("NAV_SCRIPT='/Team-product-navigation-v1.js'", factory)
        self.assertIn("@inner.get(NAV_SCRIPT)", factory)
        self.assertIn("navigation_not_already_mounted", factory)
        self.assertIn("len(rows)==16", factory)
        self.assertIn("Team_photo_registration_api_v3", factory)
        self.assertIn("Team-named-ROI-operator-v8.js", factory)
        self.assertNotIn("68ee573e739f7aa1", checked(CLI).decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
