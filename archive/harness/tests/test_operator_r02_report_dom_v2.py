"""Prepared Node group: execute the exact checked JS and fixture raw via stdin.

Root must use the existing reviewed native CPU Job. No candidate is re-opened
for execution; later source reads are postchecks only. The fixed Node binary is
an existing trusted runtime, not a Python or JavaScript candidate entry path.
"""
from pathlib import Path
import hashlib
import json
import os
import stat
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'mnc_harness/roi_inspection_static/operator-r01-r02-report-v2.js'
SOURCE_SHA = '7833e588211a80d194e259ffe37e821b0afabfe7279dbf0e59d6b734193c4e13'
SOURCE_BYTES = 31957
FIXTURE = ROOT/'tests/operator_r02_report_dom_v2.cjs'
FIXTURE_SHA = '1d089e19a4856bc37b2eb4a2e50915074a0bad4beccc53eeb85fd98b9df89da9'
FIXTURE_BYTES = 13642
NODE = Path('C:/Program Files/nodejs/node.exe')
NODE_SHA = '3602f2bb1a10f2cbab4c36886218a33c1ab3db87290e73b033c46c77147d0237'
NODE_BYTES = 92825416
BOOTSTRAP = r"""'use strict';
const fs = require('node:fs'), vm = require('node:vm');
const raw = fs.readFileSync(0);
if (raw.length > 512 * 1024) throw Error('bounded_stdin');
const input = JSON.parse(raw.toString('utf8'));
if (typeof input.source !== 'string' || typeof input.fixture !== 'string') throw Error('exact_raw_input');
const moduleBox = {exports: {}};
const allowed = new Map([['node:assert/strict', require('node:assert/strict')], ['node:vm', vm]]);
Promise.resolve().then(() => {
vm.runInNewContext(input.fixture, {module: moduleBox, queueMicrotask,
  URLSearchParams: require('node:url').URLSearchParams,
  require(name) {if (!allowed.has(name)) throw Error('fixture_require_denied'); return allowed.get(name);}},
  {filename: 'verified-fixture-raw', timeout: 1000});
if (typeof moduleBox.exports !== 'function') throw Error('fixture_export');
return moduleBox.exports({source: input.source});
}).then(value => {
  const output = JSON.stringify(value); if (output.length > 65536) throw Error('bounded_output');
  process.stdout.write(output);
}).catch(error => {
  const names = new Set(['Error', 'ReferenceError', 'TypeError', 'SyntaxError', 'RangeError', 'AssertionError']);
  const name = names.has(error?.name) ? error.name : 'OtherError';
  const match = String(error?.stack || '').match(/(verified-fixture-raw|operator-r01-r02-report-v2\.js):(\d{1,6}):(\d{1,6})/);
  process.stderr.write(JSON.stringify({code: 'closed_R02_fixture_failed', error_name: name,
    fixture: match ? match[1] : null, line: match ? Number(match[2]) : null,
    column: match ? Number(match[3]) : null}));
  process.exitCode = 1;
});
"""


def checked_raw(file, sha, length):
    def stable(s):
        return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
                s.st_mtime_ns, s.st_ctime_ns, getattr(s, 'st_file_attributes', 0))
    before = file.stat()
    with file.open('rb') as f:
        first = os.fstat(f.fileno()); raw = f.read(length+1); last = os.fstat(f.fileno())
    after = file.stat()
    if (not stat.S_ISREG(before.st_mode) or not stat.S_ISREG(first.st_mode)
            or stable(before) != stable(after) or stable(first) != stable(last)
            or (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
               != (first.st_dev, first.st_ino, first.st_size, first.st_mtime_ns)
            or len(raw) != length or hashlib.sha256(raw).hexdigest() != sha):
        raise ValueError('r01_fixture_checked_raw_changed')
    return raw


class R02DOMBoundary(unittest.TestCase):
    def test_R02_atomic_save_draft_unknown_history_and_no_producer(self):
        source = checked_raw(SOURCE, SOURCE_SHA, SOURCE_BYTES)
        fixture = checked_raw(FIXTURE, FIXTURE_SHA, FIXTURE_BYTES)
        checked_raw(NODE, NODE_SHA, NODE_BYTES)
        env = {'SystemRoot': os.environ.get('SystemRoot', 'C:/Windows'), 'PATH': str(NODE.parent)}
        payload = json.dumps({'source': source.decode('utf-8'), 'fixture': fixture.decode('utf-8')}, ensure_ascii=False)
        self.assertLessEqual(len(payload.encode('utf-8')), 512*1024)
        # Only the constant bootstrap is an argv program. Both candidates are
        # the already-verified raw bytes on stdin, never candidate file paths.
        result = subprocess.run([str(NODE), '-e', BOOTSTRAP], cwd=ROOT, env=env,
            input=payload, capture_output=True, text=True, encoding='utf-8', timeout=15, check=False)
        self.assertLessEqual(len(result.stdout), 65536); self.assertLessEqual(len(result.stderr), 65536)
        self.assertEqual(result.returncode, 0, result.stderr)
        value = json.loads(result.stdout)
        self.assertEqual(value['groups'], 1); self.assertEqual(len(value['cases']), 9)
        self.assertEqual(value['real_network'], 0); self.assertEqual(value['model_calls'], 0)
        self.assertEqual(value['product_server'], 0)
        # These reads qualify unchanged source after execution; they are never
        # used for executing a candidate.
        checked_raw(SOURCE, SOURCE_SHA, SOURCE_BYTES)
        checked_raw(FIXTURE, FIXTURE_SHA, FIXTURE_BYTES)


if __name__ == '__main__':
    unittest.main()
