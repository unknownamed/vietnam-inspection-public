"""New Win5-only JSON publication boundary; no model/runtime test."""
import ast
import hashlib
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
import uuid

SOURCE = Path(__file__).resolve().parents[1]/'tools/rtdetr-r18-focus-phase4-worker-v2.py'
TREE = ast.parse(SOURCE.read_text('utf-8'))
FUNCTION = next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == 'atomic_json')


class AtomicWin5Boundary(unittest.TestCase):
    def test_same_bytes_transient_only_bounded_and_preserve_before_failsave(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'progress.json'
            for mode in ('transient5', 'other32', 'exhaust5'):
                with self.subTest(mode=mode):
                    path.write_text('old', encoding='utf-8')
                    calls, sleeps = [], []
                    def replace(source, target):
                        calls.append((source, hashlib.sha256(Path(source).read_bytes()).hexdigest()))
                        if mode == 'transient5' and len(calls) > 3:
                            return os.replace(source, target)
                        error = PermissionError('synthetic sharing conflict')
                        error.winerror = 32 if mode == 'other32' else 5
                        raise error
                    ns = {'Path': Path, 'json': json, 'uuid': uuid,
                          'os': SimpleNamespace(replace=replace, fsync=os.fsync),
                          'time': SimpleNamespace(sleep=sleeps.append)}
                    exec(compile(ast.Module(body=[FUNCTION], type_ignores=[]), str(SOURCE), 'exec'), ns)
                    if mode == 'transient5':
                        ns['atomic_json'](path, {'finite': 1, 'unicode': '검사'})
                        self.assertEqual(json.loads(path.read_text('utf-8')), {'finite': 1, 'unicode': '검사'})
                        self.assertEqual((len(calls), sleeps), (4, [.02]*3))
                    else:
                        with self.assertRaises(PermissionError):
                            ns['atomic_json'](path, {'finite': 1})
                        self.assertEqual(path.read_text('utf-8'), 'old')
                        self.assertEqual((len(calls), len(sleeps)), (1, 0) if mode == 'other32' else (8, 7))
                    self.assertEqual(len(set(calls)), 1)
                    self.assertEqual(list(Path(directory).glob('*.tmp')), [])
        run = next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == 'run')
        handler = next(n for n in ast.walk(run) if isinstance(n, ast.ExceptHandler)
                       and any(isinstance(x, ast.Constant) and x.value == 'mining-partial.json' for x in ast.walk(n)))
        calls = [n for n in ast.walk(handler) if isinstance(n, ast.Call)]
        partial = min(n.lineno for n in calls if ast.unparse(n.func) == 'atomic_json')
        save = min(n.lineno for n in calls if ast.unparse(n.func) == 'save')
        self.assertLess(partial, save)


if __name__ == '__main__':
    unittest.main()
