"""Record the already-installed independent parent's official SSH wheel pins."""
from pathlib import Path
import hashlib
import importlib.metadata as metadata
import json
from urllib.parse import urlsplit

PROJECT = Path(__file__).resolve().parent.parent
EXPECTED = {'paramiko': '4.0.0', 'bcrypt': '5.0.0', 'cffi': '2.1.1',
    'cryptography': '50.0.2', 'invoke': '3.0.3', 'pycparser': '3.11', 'pynacl': '1.6.2'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def publish(path, raw):
    if path.exists():
        if path.read_bytes() != raw:raise ValueError('dfine_parent_existing_dependency_record_preserved')
    else:
        with path.open('xb') as stream:stream.write(raw)


def main():
    report_path = PROJECT / 'qa-output/dfine-parent-ssh-install.json'
    report = json.loads(report_path.read_bytes())
    rows = []
    lines = ['# Official wheel pins for the independent Windows parent environment.']
    for item in report['install']:
        name, version = item['metadata']['name'].lower(), item['metadata']['version']
        download = item['download_info']
        url = urlsplit(download['url'])
        digest = download['archive_info']['hashes']['sha256']
        if (name not in EXPECTED or version != EXPECTED[name] or metadata.version(name) != version
                or url.scheme != 'https' or url.hostname != 'files.pythonhosted.org' or url.query
                or len(digest) != 64 or any(character not in '0123456789abcdef' for character in digest)):
            raise ValueError('dfine_parent_official_wheel_metadata_changed')
        rows.append({'name': name, 'version': version, 'wheel_url': download['url'], 'wheel_sha256': digest})
        lines.append(f'{name}=={version} --hash=sha256:{digest}')
    if len(rows) != 7 or {row['name'] for row in rows} != set(EXPECTED):
        raise ValueError('dfine_parent_exact_ssh_dependencies_required')
    lock = PROJECT / 'requirements/dfine-parent-ssh.lock.txt'
    publish(lock, ('\n'.join(lines) + '\n').encode())
    value = {'schema_version': 1, 'state': 'installed_official_wheels_and_metadata_verified',
        'environment': 'project .venv only; active lab-client unchanged',
        'install_report_path': str(report_path), 'install_report_sha256': sha(report_path),
        'ssh_lock_sha256': sha(lock), 'packages': rows,
        'existing_parent_dependencies': {'pydantic': metadata.version('pydantic'), 'pillow': metadata.version('pillow')},
        'torch_imported': False, 'ml_or_ssh_executed': False}
    receipt = PROJECT / 'qa-output/dfine-parent-dependencies.json'
    publish(receipt, (json.dumps(value, indent=2, ensure_ascii=True) + '\n').encode())
    print(json.dumps({'receipt': str(receipt), 'sha256': sha(receipt),
        'install_report_sha256': sha(report_path), 'packages': len(rows),
        'pydantic': metadata.version('pydantic'), 'pillow': metadata.version('pillow')}))


if __name__ == '__main__':
    main()
