"""Offline tests for unchanged-head behavior and source ZIP containment."""
import importlib.util
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('team_upstream_test_subject', ROOT / 'tools/check-team-reference-update-v1.py')
checker = importlib.util.module_from_spec(spec); spec.loader.exec_module(checker)


class TeamReferenceUpdateTests(unittest.TestCase):
    def test_unchanged_head_never_downloads_compares_or_reverifies_seed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = json.loads((ROOT / 'configs/sharing/team-reference-upstream-v1.json').read_text())
            config_path = root / 'config.json'; config_path.write_text(json.dumps(config))
            state_path = root / config['state_path']; state_path.parent.mkdir(parents=True)
            state_path.write_text(json.dumps({'repository': checker.REPOSITORY,
                'last_accepted_commit': config['last_accepted_commit'], 'last_seen_commit': config['last_accepted_commit'],
                'last_materialized_commit': config['last_accepted_commit'], 'comparison_pending': False}))
            calls = []
            def getter(endpoint, expression, timeout):
                calls.append(endpoint)
                return {'private': True, 'default_branch': 'main'} if len(calls) == 1 else {
                    'sha': config['last_accepted_commit'], 'tree': 'a' * 40}
            def no_download(*args):
                self.fail('unchanged head attempted a download')
            with patch.object(checker, 'ROOT', root):
                result = checker.run_check(config_path, getter=getter, downloader=no_download)
            self.assertEqual(len(calls), 2)
            self.assertEqual(result['state'], 'unchanged')
            self.assertFalse(result['notify'])
            self.assertFalse(result['reverified_existing_assets'])
            self.assertFalse((root / config['version_root']).exists())

    def test_archive_rejects_traversal_symlink_and_windows_alias(self):
        limits = {'members': 100, 'member_bytes': 1024, 'unpacked_bytes': 4096}
        for unsafe in ('root/../escape.py', 'root/CON.py', 'root/link.py'):
            with self.subTest(unsafe=unsafe), tempfile.TemporaryDirectory() as folder:
                root = Path(folder); archive = root / 'source.zip'
                with zipfile.ZipFile(archive, 'w') as bundle:
                    info = zipfile.ZipInfo(unsafe)
                    if unsafe.endswith('link.py'):
                        info.external_attr = (stat.S_IFLNK | 0o777) << 16
                    bundle.writestr(info, 'outside')
                with self.assertRaises(ValueError):
                    checker.safe_extract(archive, root / 'source', limits)
                self.assertFalse((root / 'source').exists())
                self.assertFalse((root / 'escape.py').exists())

    def test_changed_commit_is_separate_and_not_automatically_accepted(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = json.loads((ROOT / 'configs/sharing/team-reference-upstream-v1.json').read_text())
            config_path = root / 'config.json'; config_path.write_text(json.dumps(config))
            state_path = root / config['state_path']; state_path.parent.mkdir(parents=True)
            state_path.write_text(json.dumps({'repository': checker.REPOSITORY,
                'last_accepted_commit': config['last_accepted_commit'], 'last_seen_commit': config['last_accepted_commit'],
                'last_materialized_commit': config['last_accepted_commit'], 'comparison_pending': False}))
            current = root / 'runtime/team-reference-s2b-v1/detect.py'
            current.parent.mkdir(parents=True); current.write_bytes(b'preserved executed bytes')
            calls = []; downloaded = []
            def getter(endpoint, expression, timeout):
                calls.append(endpoint)
                if endpoint == 'repos/' + checker.REPOSITORY:
                    return {'private': True, 'default_branch': 'main'}
                if '/commits/' in endpoint:
                    return {'sha': 'b' * 40, 'tree': 'a' * 40}
                return {'status': 'ahead', 'ahead_by': 1, 'behind_by': 0, 'total_commits': 1,
                        'files': [{'filename': 'detect.py', 'status': 'modified'}]}
            def downloader(endpoint, destination, limits):
                downloaded.append(endpoint)
                with zipfile.ZipFile(destination, 'w') as bundle:
                    bundle.writestr('owner-repo-bbbbbbb/detect.py', "raise RuntimeError('never run imported source')")
                return {'path': str(destination), 'bytes': destination.stat().st_size, 'sha256': 'f' * 64}
            with patch.object(checker, 'ROOT', root):
                result = checker.run_check(config_path, getter=getter, downloader=downloader)
                self.assertEqual(result['state'], 'changed_materialized_comparison_pending')
                second = checker.run_check(config_path, getter=getter, downloader=downloader)
            self.assertEqual(len(downloaded), 1)
            self.assertEqual(len(calls), 5)
            self.assertFalse(second['notify'])
            self.assertEqual(current.read_bytes(), b'preserved executed bytes')
            self.assertTrue((root / config['version_root'] / ('b' * 40) / 'source/detect.py').exists())
            state = json.loads(state_path.read_text())
            self.assertEqual(state['last_accepted_commit'], config['last_accepted_commit'])
            self.assertTrue(state['comparison_pending'])

    def test_source_extraction_preserves_data_without_loading_weights(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); archive = root / 'source.zip'
            with zipfile.ZipFile(archive, 'w') as bundle:
                bundle.writestr('owner-repo-abcdefg/engine/detect.py', "raise RuntimeError('must never execute')")
                bundle.writestr('owner-repo-abcdefg/weights.pt', b'not a deserializable model')
            result = checker.safe_extract(archive, root / 'source',
                {'members': 100, 'member_bytes': 1024, 'unpacked_bytes': 4096})
            self.assertEqual([row['repo_path'] for row in result['files']], ['engine/detect.py'])
            self.assertEqual(result['non_source_files_not_extracted'], 1)
            self.assertFalse((root / 'source/weights.pt').exists())
            self.assertFalse(result['code_imported_or_executed'])


if __name__ == '__main__':
    unittest.main()
