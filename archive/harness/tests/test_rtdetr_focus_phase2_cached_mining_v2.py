"""Exact cached-grid/control regression only; no Torch or photo access."""
import ast
import copy
import math
from pathlib import Path
import tempfile
import time
import unittest

SOURCE = Path(__file__).resolve().parents[1] / 'tools/rtdetr-r18-focus-phase2-worker-v2.py'
TREE = ast.parse(SOURCE.read_text('utf-8'))
RUN = next(node for node in TREE.body if isinstance(node, ast.FunctionDef) and node.name == 'run')


class CachedMiningContract(unittest.TestCase):
    def test_exact_grid_peaks_then_control_remains_callable(self):
        functions = [node for node in TREE.body if isinstance(node, ast.FunctionDef)
                     and node.name in {'require', 'opaque', 'validated_mining_cache'}]
        controls = [node for node in RUN.body if isinstance(node, ast.FunctionDef)
                    and node.name in {'identity', 'control'}]
        values = {'math': math, 'Path': Path, 'time': time, 'WALL_SECONDS': 1155}
        exec(compile(ast.Module(body=functions + controls, type_ignores=[]), str(SOURCE), 'exec'), values)
        normal = [{'sample_id': f'{index:064x}'} for index in range(499)]
        grid = [(x, y, x + 512, y + 512) for y in (0, 410, 820, 1230, 1536)
                for x in (0, 410, 820, 1230, 1640, 1936)]
        rows = [{'sample_id': item['sample_id'], 'crop': list(crop),
                 'score': .8 if crop[0] == 410 else .1}
                for item in normal for crop in grid]
        peaks = [next(item for item in rows if item['sample_id'] == row['sample_id']
                      and item['crop'] == [410, 0, 922, 512]) for row in normal]
        top = sorted(peaks, key=lambda item: (-item['score'], item['sample_id'], item['crop']))[:250]
        cache = {'rows': rows, 'highest_per_photo': peaks, 'top250': top}
        validated = values['validated_mining_cache'](cache, normal, grid)
        self.assertEqual((len(validated[0]), len(validated[1]), len(validated[2])), (14970, 250, 499))
        self.assertTrue(callable(values['identity']))
        self.assertFalse(any(isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
                             and node.id == 'identity' for node in ast.walk(RUN)))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'pin.txt'
            path.write_text('unchanged', encoding='utf-8')
            values.update(out=Path(directory), began=time.monotonic(),
                          input_identities={path: values['identity'](path)})
            self.assertFalse(values['control']())
        for fault in ('duplicate', 'nonfinite', 'wrong_peak'):
            with self.subTest(fault=fault):
                changed = copy.deepcopy(cache)
                if fault == 'duplicate': changed['rows'][-1] = copy.deepcopy(changed['rows'][0])
                elif fault == 'nonfinite': changed['rows'][0]['score'] = float('nan')
                else: changed['top250'][0] = copy.deepcopy(changed['rows'][0])
                with self.assertRaises(ValueError):
                    values['validated_mining_cache'](changed, normal, grid)


if __name__ == '__main__':
    unittest.main()
