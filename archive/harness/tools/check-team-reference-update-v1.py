"""Check the one team repository; unchanged heads cause no materialization.

Default is inert. --check uses authenticated gh GET only. New commits are
stored under runtime/team-reference-versions/<SHA>, never over existing assets.
Source files are extracted as data, without imports, notebook execution, weight
loading, dependency installation, automatic acceptance or product replacement.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import threading
from urllib.parse import quote
from uuid import uuid4
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'configs/sharing/team-reference-upstream-v1.json'
REPOSITORY = 'jaylee1017/mnc-defect-agent'
SHA = re.compile('[0-9a-f]{40}\\Z')
SOURCE_SUFFIXES = {'.py', '.md', '.txt', '.json', '.ipynb', '.yaml', '.yml', '.toml', '.ini', '.cfg',
                   '.rst', '.sh', '.bat', '.ps1', '.html', '.css', '.js', '.ts', '.tsx', '.jsx', '.mjs', '.cjs', '.lock'}
SOURCE_NAMES = {'LICENSE', 'LICENCE', 'NOTICE', 'Dockerfile', 'Makefile', '.gitignore', '.gitattributes',
                '.dockerignore', '.python-version'}


def require(ok, code):
    if not ok:
        raise ValueError('team_upstream_' + code)


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def owned_path(relative):
    relative = PurePosixPath(relative)
    require(not relative.is_absolute() and '..' not in relative.parts and '\\' not in str(relative), 'relative_owned_path')
    path = ROOT.joinpath(*relative.parts).resolve()
    require(path.is_relative_to(ROOT.resolve()), 'owned_path_escape')
    return path


def read_json(path, maximum=1024 * 1024):
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= maximum, 'bounded_JSON')
    return json.loads(path.read_bytes(), parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite_JSON')))


def write_new(path, value):
    with path.open('xb') as handle:
        handle.write(encoded(value))


def save_state(path, value):
    temporary = path.with_name('state-' + str(uuid4()) + '.tmp')
    write_new(temporary, value)
    os.replace(temporary, path)


def gh_json(endpoint, expression, timeout):
    result = subprocess.run(['gh', 'api', '--hostname', 'github.com', '--method', 'GET', endpoint,
                             '--jq', expression], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            timeout=timeout, check=False)
    require(result.returncode == 0 and 0 < len(result.stdout) <= 1024 * 1024, 'GET_metadata_failed_or_unbounded')
    return json.loads(result.stdout, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite_JSON')))


def download_archive(endpoint, destination, limits):
    # The timeout and size stop only the exact gh child launched here.
    with destination.open('xb') as output:
        with subprocess.Popen(['gh', 'api', '--hostname', 'github.com', '--method', 'GET', endpoint],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
            timed_out = threading.Event()
            def stop_own_child():
                timed_out.set()
                if child.poll() is None:
                    child.kill()
            timer = threading.Timer(limits['archive_timeout_seconds'], stop_own_child)
            timer.daemon = True; timer.start()
            try:
                total = 0; digest = hashlib.sha256()
                while True:
                    block = child.stdout.read(1024 * 1024)
                    if not block:
                        break
                    total += len(block)
                    if total > limits['archive_bytes']:
                        child.kill()
                        raise ValueError('team_upstream_archive_size_limit')
                    output.write(block); digest.update(block)
                require(not timed_out.is_set() and child.wait(timeout=5) == 0 and total > 0,
                        'GET_archive_failed_or_timeout')
                return {'path': str(destination), 'bytes': total, 'sha256': digest.hexdigest()}
            finally:
                timer.cancel()
                timer.join(timeout=1)
                if child.poll() is None:
                    child.kill()
                child.wait(timeout=5)


def safe_extract(archive, destination, limits):
    """Validate all ZIP names/types before writing the selected source data."""
    require(not destination.exists(), 'never_overwrite_materialized_source')
    with zipfile.ZipFile(archive) as bundle:
        members = bundle.infolist()
        require(0 < len(members) <= limits['members'], 'archive_member_count')
        selected = []; names = set(); roots = set(); total = 0; skipped = 0
        for item in members:
            name = item.filename
            require(name and '\\' not in name and not name.startswith('/')
                    and all(ord(c) >= 32 for c in name), 'unsafe_archive_path')
            path = PurePosixPath(name)
            require(path.as_posix().rstrip('/') == name.rstrip('/')
                    and not any(part in ('', '.', '..', '.git') for part in path.parts), 'unsafe_archive_components')
            for part in path.parts:
                require(not any(c in part for c in '<>:"|?*') and not part.endswith((' ', '.'))
                        and part.split('.')[0].upper() not in {'CON', 'PRN', 'AUX', 'NUL', *('COM' + str(i) for i in range(1, 10)),
                                                             *('LPT' + str(i) for i in range(1, 10))}, 'unsafe_Windows_name')
            folded = name.rstrip('/').casefold()
            require(folded not in names, 'case_alias_or_duplicate_archive_name'); names.add(folded)
            roots.add(path.parts[0])
            mode = item.external_attr >> 16
            require(stat.S_IFMT(mode) in (0, stat.S_IFDIR, stat.S_IFREG)
                    and not item.flag_bits & 1, 'archive_link_device_or_encryption_forbidden')
            require(0 <= item.file_size <= limits['member_bytes'], 'archive_member_size')
            total += item.file_size
            require(total <= limits['unpacked_bytes'], 'archive_unpacked_size')
            if item.is_dir():
                continue
            require(len(path.parts) >= 2, 'GitHub_archive_root_required')
            relative = PurePosixPath(*path.parts[1:])
            if relative.suffix.lower() in SOURCE_SUFFIXES or relative.name in SOURCE_NAMES:
                selected.append((item, relative))
            else:
                skipped += 1
        require(len(roots) == 1 and selected, 'one_GitHub_root_and_source_required')
        destination.mkdir()
        files = []
        for item, relative in selected:
            target = destination.joinpath(*relative.parts)
            require(target.resolve().is_relative_to(destination.resolve()), 'extraction_escape')
            target.parent.mkdir(parents=True, exist_ok=True)
            digest = hashlib.sha256(); written = 0
            with bundle.open(item) as source, target.open('xb') as output:
                for block in iter(lambda: source.read(1024 * 1024), b''):
                    written += len(block); require(written <= item.file_size, 'member_size_changed')
                    output.write(block); digest.update(block)
            require(written == item.file_size, 'member_incomplete')
            files.append({'repo_path': relative.as_posix(), 'bytes': written, 'sha256': digest.hexdigest()})
    return {'files': files, 'archive_members': len(members), 'unpacked_declared_bytes': total,
            'non_source_files_not_extracted': skipped, 'code_imported_or_executed': False,
            'weights_or_pickle_deserialized': False}


def run_check(config_path=CONFIG, *, getter=gh_json, downloader=download_archive):
    config = read_json(Path(config_path))
    require(config['schema_version'] == 1 and config['repository'] == REPOSITORY
            and config['github_hostname'] == 'github.com' and config['require_private_repository'] is True
            and SHA.fullmatch(config['last_accepted_commit']), 'fixed_repository_config')
    state_path = owned_path(config['state_path']); version_root = owned_path(config['version_root'])
    require(state_path == ROOT / 'runtime/team-reference-upstream-v1/state.json'
            and version_root == ROOT / 'runtime/team-reference-versions', 'fixed_write_destinations')
    state_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = state_path.parent / 'check.lock'
    lock = encoded({'pid': os.getpid(), 'attempt': str(uuid4())})
    with lock_path.open('xb') as handle:
        handle.write(lock)
    current = None; directory = None; state = None
    try:
        if state_path.exists():
            state = read_json(state_path)
            require(state['repository'] == REPOSITORY
                    and state['last_accepted_commit'] == config['last_accepted_commit'], 'existing_state_requires_review')
        else:
            pin = config['accepted_commit_receipt']; receipt_path = owned_path(pin['path'])
            require(hashlib.sha256(receipt_path.read_bytes()).hexdigest() == pin['sha256'], 'accepted_receipt_pin')
            receipt = read_json(receipt_path)
            require(receipt['repo'] == REPOSITORY and receipt['current_main']['sha'] == config['last_accepted_commit']
                    and receipt['read_only_remote'] is True and receipt['no_model_or_notebook_execution'] is True,
                    'proven_accepted_materialized_seed')
            state = {'schema_version': 1, 'repository': REPOSITORY,
                     'last_accepted_commit': config['last_accepted_commit'],
                     'last_seen_commit': config['last_accepted_commit'],
                     'last_materialized_commit': config['last_accepted_commit'], 'comparison_pending': False}
        timeout = config['limits']['metadata_timeout_seconds']
        metadata = getter('repos/' + REPOSITORY, '{private:.private,default_branch:.default_branch}', timeout)
        require(metadata['private'] is True and type(metadata['default_branch']) is str
                and 0 < len(metadata['default_branch']) <= 255, 'private_default_branch_required')
        branch = metadata['default_branch']
        commit = getter('repos/' + REPOSITORY + '/commits/' + quote(branch, safe=''),
                        '{sha:.sha,tree:.commit.tree.sha}', timeout)
        current = commit['sha']; require(type(current) is str and SHA.fullmatch(current)
                and SHA.fullmatch(commit['tree']), 'exact_remote_commit_and_tree')
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        if current == state['last_seen_commit']:
            state.update(last_checked_UTC=now, default_branch=branch, last_check_state='unchanged')
            save_state(state_path, state)
            return {'state': 'unchanged', 'commit': current, 'downloaded': False,
                    'reverified_existing_assets': False, 'comparison_pending': state['comparison_pending'],
                    'materialization_state': state.get('materialization_state', 'accepted_seed'), 'notify': False}
        version_root.mkdir(parents=True, exist_ok=True)
        directory = version_root / current
        require(not directory.exists(), 'existing_commit_version_requires_review_no_overwrite')
        directory.mkdir()
        diff = getter('repos/' + REPOSITORY + '/compare/' + state['last_accepted_commit'] + '...' + current,
            '{status:.status,ahead_by:.ahead_by,behind_by:.behind_by,total_commits:.total_commits,'
            'files:[.files[]|{filename:.filename,status:.status,sha:.sha,previous_filename:.previous_filename,'
            'additions:.additions,deletions:.deletions,changes:.changes}]}', timeout)
        require(type(diff) is dict and type(diff['files']) is list and len(diff['files']) <= 300, 'bounded_compare_metadata')
        diff['file_list_may_be_truncated_by_GitHub'] = len(diff['files']) == 300
        write_new(directory / 'diff-metadata.json', diff)
        archive = downloader('repos/' + REPOSITORY + '/zipball/' + current, directory / 'source.zip', config['limits'])
        extracted = safe_extract(directory / 'source.zip', directory / 'source', config['limits'])
        materialization = {'schema_version': 1, 'repository': REPOSITORY, 'default_branch': branch,
            'commit': current, 'tree': commit['tree'], 'accepted_baseline': state['last_accepted_commit'],
            'archive': archive, **extracted, 'comparison_pending': True, 'automatic_acceptance': False,
            'existing_assets_or_frozen_runs_modified': False, 'upstream_writes': False, 'created_UTC': now}
        write_new(directory / 'materialization.json', materialization)
        state.update(last_seen_commit=current, last_materialized_commit=current, last_checked_UTC=now,
            default_branch=branch, comparison_pending=True, last_check_state='changed_materialized_comparison_pending',
            materialization_state='complete_data_only', version_path=str(directory))
        save_state(state_path, state)
        return {'state': state['last_check_state'], 'commit': current, 'version_path': str(directory),
                'downloaded': True, 'comparison_pending': True, 'notify': True}
    except Exception as error:
        # No raw gh stderr, source content, authentication value or token is persisted.
        failure = {'schema_version': 1, 'repository': REPOSITORY, 'state': 'check_failed_requires_review',
                   'error_type': type(error).__name__, 'remote_commit': current, 'notify': True,
                   'existing_assets_or_frozen_runs_modified': False}
        if isinstance(error, ValueError) and re.fullmatch('team_upstream_[A-Za-z0-9_]{1,100}', str(error)):
            failure['error_code'] = str(error)
        if directory is not None and directory.exists():
            failed_path = directory / 'failure.json'
            if not failed_path.exists():
                write_new(failed_path, failure)
        if state is not None and current is not None:
            state.update(last_seen_commit=current, comparison_pending=True,
                         materialization_state='failed_requires_review',
                         last_check_state='check_failed_requires_review')
            save_state(state_path, state)
        return failure
    finally:
        if lock_path.exists() and lock_path.read_bytes() == lock:
            lock_path.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    result = run_check() if args.check else {'state': 'source_only_no_network_or_materialization', 'notify': False}
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 1 if result['state'] == 'check_failed_requires_review' else 0


if __name__ == '__main__':
    raise SystemExit(main())
