"""Critical per-invocation source freshness tests; no model, server or network."""
import ast
from collections import Counter
import hashlib
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'mnc_harness/Team_named_ROI_local_delegate_v13.py'


class GuardError(ValueError):
    pass


def require(value, code):
    if value is not True:
        raise GuardError(code)


class SamePhaseAuthorityTests(unittest.TestCase):
    def setUp(self):
        private = Path(os.environ['MNC_TEST_PRIVATE_TEMP']).resolve()
        require(private.is_relative_to((ROOT / 'qa-output').resolve())
                and private.is_dir(), 'private_test_directory')
        self.tmp = tempfile.TemporaryDirectory(prefix='same-phase-', dir=private)
        self.folder = Path(self.tmp.name).resolve()
        require(self.folder.is_relative_to(private), 'private_test_target')
        self.addCleanup(self.cleanup_private)
        self.calls = Counter()
        self.cached_calls = 0
        self.cached_failure = False
        self.after_cached = None

        def make(name, data):
            p = self.folder / name
            p.write_bytes(data)
            return dict(path=str(p), sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))

        self.meta = make('authority', b'authority')
        self.ready = make('ready', b'ready')
        self.worker = make('worker', b'worker')
        self.a = make('original-A', b'A')
        self.b = make('original-B', b'BB')
        self.c = make('bridge-C', b'CCC')
        self.d = make('extra-D', b'DDDD')
        relative_b = dict(self.b, path=str(Path(self.b['path']).relative_to(ROOT)))

        def checked(row):
            p = Path(row['path'])
            p = p if p.is_absolute() else ROOT / p
            require(p.resolve().is_relative_to(self.folder), 'test_read_target')
            self.calls[p.name] += 1
            raw = p.read_bytes()
            require(len(raw) == row['bytes']
                    and hashlib.sha256(raw).hexdigest() == row['sha256'], 'source_changed')
            return raw

        self.checked = checked
        original = SimpleNamespace(data={'source_pins': [self.a, self.b]})
        cached = SimpleNamespace(original=original, rows=[relative_b, self.c])

        def cached_verify():
            self.cached_calls += 1
            if self.cached_failure:
                raise GuardError('cached_source_failure')
            # This is the precondition supplied by the unchanged cached verifier:
            # its original and bridge pins are freshly read on every invocation.
            for row in (*cached.original.data['source_pins'], *cached.rows):
                checked(row)
            if self.after_cached:
                self.after_cached(cached)

        cached.verify = cached_verify
        self.subject = SimpleNamespace(
            ref=self.meta, raw=b'authority', data={'Team_ready': self.ready},
            ready_raw=b'ready', worker_ready_ref=self.worker, worker_ready_raw=b'worker',
            cached=cached, rows=[self.a, self.b, self.c, self.d],
        )
        tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
        helper = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                      and n.name == '_same_phase_pin')
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Authority')
        method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'verify')
        ns = {'Path': Path, 'ROOT': ROOT, 'read': checked, 'require': require}
        exec(compile(ast.Module(body=[helper, method], type_ignores=[]), str(SOURCE), 'exec'), ns)
        self.verify = lambda: ns['verify'](self.subject)

    def cleanup_private(self):
        require(self.folder.resolve().is_relative_to(
            Path(os.environ['MNC_TEST_PRIVATE_TEMP']).resolve()), 'cleanup_exact_test_target')
        self.tmp.cleanup()

    def test_fresh_proof_reads_known_pins_once_and_remaining_source(self):
        self.verify()
        self.assertEqual(self.cached_calls, 1)
        self.assertEqual(self.calls['original-A'], 1)
        self.assertEqual(self.calls['original-B'], 2)  # Existing cached overlap stays unchanged.
        self.assertEqual(self.calls['bridge-C'], 1)
        self.assertEqual(self.calls['extra-D'], 1)
        self.assertEqual(sum(self.calls.values()), 8)  # Prior duplicate loop would read11.

    def test_original_change_after_prior_success_is_detected_next_call(self):
        self.verify()
        Path(self.a['path']).write_bytes(b'Z')
        with self.assertRaisesRegex(GuardError, 'source_changed'):
            self.verify()
        self.assertEqual(self.cached_calls, 2)
        self.assertEqual(self.calls['extra-D'], 1)

    def test_extra_source_change_is_not_skipped(self):
        Path(self.d['path']).write_bytes(b'XXXX')
        with self.assertRaisesRegex(GuardError, 'source_changed'):
            self.verify()
        self.assertEqual(self.cached_calls, 1)

    def test_cached_verifier_failure_cannot_authorize_any_skip(self):
        self.cached_failure = True
        with self.assertRaisesRegex(GuardError, 'cached_source_failure'):
            self.verify()
        self.assertEqual(self.calls['extra-D'], 0)

    def test_conflicting_live_pin_is_rejected(self):
        self.subject.rows[1] = dict(self.b, sha256='0' * 64)
        with self.assertRaisesRegex(GuardError, 'same_phase_cached_sources_in_live_union'):
            self.verify()
        self.assertEqual(self.calls['extra-D'], 0)

    def test_inconsistent_cached_duplicate_cannot_replace_prior_pin(self):
        self.after_cached = lambda cached: setattr(
            cached, 'rows', [dict(self.b, sha256='0' * 64), self.c])
        with self.assertRaisesRegex(GuardError, 'same_phase_cached_pin_conflict'):
            self.verify()
        self.assertEqual(self.calls['extra-D'], 0)

    def test_missing_live_member_and_duplicate_live_paths_are_rejected(self):
        self.subject.rows = [self.a, self.b, self.d]
        with self.assertRaisesRegex(GuardError, 'same_phase_cached_sources_in_live_union'):
            self.verify()
        self.subject.rows = [self.a, self.b, self.c, self.d,
                             dict(self.a, path=str(Path(self.a['path']).relative_to(ROOT)))]
        with self.assertRaisesRegex(GuardError, 'same_phase_unique_live_sources'):
            self.verify()

    def test_immutable_ready_and_boolean_pin_size_are_rejected(self):
        Path(self.ready['path']).write_bytes(b'XXXXX')
        with self.assertRaisesRegex(GuardError, 'source_changed'):
            self.verify()
        self.assertEqual(self.cached_calls, 0)
        Path(self.ready['path']).write_bytes(b'ready')
        self.subject.rows[0] = dict(self.a, bytes=True)
        with self.assertRaisesRegex(GuardError, 'same_phase_closed_source_pin'):
            self.verify()


if __name__ == '__main__':
    unittest.main()
