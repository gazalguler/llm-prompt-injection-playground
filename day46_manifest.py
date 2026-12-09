"""Create or verify a manifest beside the paired benchmark files it describes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from day45_validate import parse_report, read_report, require_fields, validate


def data_path(root, name, suffix='.json'):
    if not isinstance(name, str) or not name.endswith(suffix):
        raise ValueError(f'path: expected a relative {suffix} filename, got {name!r}')
    path = root
    for part in name.split('/'):
        if (not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9._-]*', part)
                or part.endswith('.')
                or re.fullmatch(r'CON|PRN|AUX|NUL|(?:COM|LPT)[1-9]', part.split('.')[0], re.I)):
            raise ValueError(f'unsafe path: {name!r}')
        path = path / part
        if path.is_symlink():
            raise ValueError(f'unsafe path: symlink in {name!r}')
    if not path.exists():
        raise ValueError(f'{name}: missing file')
    if not path.is_file():
        raise ValueError(f'{name}: expected a regular file')
    return path


def git(root, *args, data=None):
    try:
        result = subprocess.run(['git', '--no-replace-objects', '-C', str(root), *args],
                                input=data, capture_output=True)
    except FileNotFoundError:
        return None
    return result.stdout.rstrip(b'\n') if result.returncode == 0 else None


def matches_revision(root, name, raw, revision):
    if git(root, 'cat-file', '-t', revision) != b'commit':
        return False
    entry = git(root, 'ls-tree', '-z', revision, '--', name)
    info, _, entry_name = (entry or b'').partition(b'\t')
    if entry_name != name.encode() + b'\0':
        return False
    mode, kind, oid = info.split()
    return (mode in (b'100644', b'100755') and kind == b'blob'
            and git(root, 'hash-object', '--stdin', data=raw) == oid)


def metadata(raw):
    report = parse_report(raw.decode('utf-8'))
    metrics = validate(report)
    return {**{key: value for key, value in report.items() if key != 'pairs'},
            'schema_version': report.get('schema_version'), 'metrics': sorted(metrics)}


def create(root, names):
    if not names:
        raise ValueError('files: expected at least one report')
    head = git(root, 'rev-parse', '--verify', 'HEAD')
    records = []
    seen = set()
    for name in names:
        if name in seen:
            raise ValueError(f'duplicate path: {name!r}')
        seen.add(name)
        raw = data_path(root, name).read_bytes()
        try:
            fields = metadata(raw)
        except (ValueError, RecursionError) as error:
            raise ValueError(f'{name}: {error}') from error
        revision = head.decode('ascii') if head else None
        if revision and not matches_revision(root, name, raw, revision):
            revision = None
        records.append(dict(path=name, sha256=hashlib.sha256(raw).hexdigest(),
                            data_git_revision=revision, metadata=fields))
    return dict(manifest_version=1, files=records)


def verify(root, manifest):
    require_fields(manifest, {'manifest_version', 'files'}, 'manifest')
    if type(manifest['manifest_version']) is not int or manifest['manifest_version'] != 1:
        raise ValueError('manifest_version: expected integer 1')
    records = manifest['files']
    if not isinstance(records, list) or not records:
        raise ValueError('files: expected a nonempty list')
    seen = set()
    for index, record in enumerate(records):
        require_fields(record, {'path', 'sha256', 'data_git_revision', 'metadata'}, f'files[{index}]')
        name = record['path']
        path = data_path(root, name)
        if name in seen:
            raise ValueError(f'duplicate path: {name!r}')
        seen.add(name)
        digest = record['sha256']
        if not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest):
            raise ValueError(f'{name}: sha256 must be 64 lowercase hexadecimal digits')
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f'{name}: SHA-256 mismatch')
        try:
            expected = metadata(raw)
            fields = record['metadata']
            require_fields(fields, expected.keys(), 'metadata')
            for key, value in expected.items():
                if json.dumps(fields[key], sort_keys=True) != json.dumps(value, sort_keys=True):
                    raise ValueError(f'metadata.{key}: differs from report')
        except (ValueError, RecursionError) as error:
            raise ValueError(f'{name}: {error}') from error
        revision = record['data_git_revision']
        if revision is not None:
            if not isinstance(revision, str) or not re.fullmatch(r'[0-9a-f]{40}(?:[0-9a-f]{24})?', revision):
                raise ValueError(f'{name}: data_git_revision requires a full commit ID or null')
            if not matches_revision(root, name, raw, revision):
                raise ValueError(f'{name}: cannot verify file at data_git_revision {revision}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    make = commands.add_parser('create')
    make.add_argument('manifest', type=Path)
    make.add_argument('files', nargs='+', help='JSON paths relative to the manifest directory')
    commands.add_parser('verify').add_argument('manifest', type=Path)
    args = parser.parse_args()
    path = args.manifest
    try:
        if args.command == 'create':
            manifest = create(path.parent, args.files)
            with path.open('x', encoding='utf-8') as output:
                output.write(json.dumps(manifest, indent=2, allow_nan=False) + '\n')
        else:
            manifest = read_report(path)
            verify(path.parent, manifest)
    except (OSError, ValueError) as error:
        parser.exit(2, f'{path}: {error}\n')
    print(f'{args.command}: {path} ({len(manifest["files"])} files)')


if __name__ == '__main__':
    main()
