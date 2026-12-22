"""Build a reviewed snapshot and optionally attach it to an existing release."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

REPO = 'SMYKUHI/MY-copilot'
FILES = Path(__file__).with_name('release-files.txt')
RISK = re.compile(
    r'@|-----BEGIN .*PRIVATE KEY|github_pat_|gh[pousr]_|AKIA[A-Z0-9]{16}|sk-[A-Za-z0-9_-]{15,}'
    r'|(?:api[_-]?key|password|secret|token)["\x27]?\s*[:=]\s*\S+|Bearer\s+\S+'
    r'|/home/|[\\/]Users[\\/]|\.sharepoint\.com|github\.com/|〒\d'
    r'|(?<![\w-])0\d{1,4}[- ]?\d{1,4}[- ]?\d{4}(?!\d)|\x00', re.I)


def snapshot(source):
    def git(*args):
        return subprocess.check_output(['git', '-C', source, *args])

    rev = git('rev-parse', '--verify', 'HEAD^{commit}').strip().decode()
    entries = git('ls-tree', '-r', '-z', rev).split(b'\0')[:-1]
    blobs = {}
    for entry in entries:
        meta, path = entry.split(b'\t', 1)
        mode, kind, oid = meta.split()
        if mode in (b'100644', b'100755') and kind == b'blob':
            blobs[path.decode()] = oid.decode()
    names = FILES.read_text(encoding='utf8').splitlines()
    if not names or len(set(names)) != len(names):
        raise SystemExit('Invalid release list')
    files = {}
    for name in names:
        if not re.fullmatch(r'(?:[\w-]+/)*[\w-][\w.-]*\.(md|zip|xlsx)', name):
            raise SystemExit(f'Unsafe path: {name}')
        if name not in blobs:
            raise SystemExit(f'Missing or non-regular file: {name}')
        files[name] = git('cat-file', 'blob', blobs[name])
    return files


def scan(name, data):
    for n, line in enumerate(data.decode('utf8').splitlines(), 1):
        if name.endswith('/scripts/feedback_memory.py'):
            line = line.replace("startswith(('=','+','-','@'))", "startswith(...)")
        if RISK.search(line):
            raise SystemExit(f'Review required: {name} line {n}')


def check_packages(files):
    # Initial workbooks must be byte-identical to the reviewed blank templates.
    approved = {}
    for line in FILES.with_name('initial.sha256').read_text(encoding='utf8').splitlines():
        digest, name = line.split('  ', 1)
        approved[name] = digest
    actual = {p: hashlib.sha256(data).hexdigest() for p, data in files.items()
              if p.endswith('.xlsx')}
    if not actual or actual != approved:
        raise SystemExit('Review initial workbooks before updating initial.sha256')

    shared = {}
    for name, data in files.items():
        if name in approved:
            continue
        if name.endswith('.md'):
            scan(name, data)
            continue
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            if (z.comment or 'SKILL.md' not in names or len(names) != len(set(names))
                    or sum(i.file_size for i in z.infolist()) > 25 * 1024 * 1024):
                raise SystemExit(f'Unexpected archive: {name}')
            for info in z.infolist():
                path = info.filename
                if (info.comment or info.extra or info.external_attr >> 16 != 0o100644
                        or not re.fullmatch(r'SKILL\.md|scripts/\w+\.py|resources/\w[\w.-]*\.(csv|json)', path)):
                    raise SystemExit(f'Unexpected member in {name}')
                raw = z.read(info)
                scan(f'{name}/{path}', raw)
                if path != 'SKILL.md' and shared.setdefault(path, raw) != raw:
                    raise SystemExit(f'Conflicting resource: {path}')
                if path.endswith(('_rule_master.csv', '/project_master.csv')) and len(raw.splitlines()) != 1:
                    raise SystemExit(f'Non-empty register: {path}')
                if path.endswith('.json'):
                    obj = json.loads(raw)
                    if path.endswith('/project.initial.json') and any(obj['t'].values()):
                        raise SystemExit('Non-empty project')
                if path.endswith('.py'):
                    compile(raw, path, 'exec')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('tag')
    parser.add_argument('--publish', metavar='REVIEWED_SHA256')
    args = parser.parse_args()
    if not re.fullmatch(r'v[0-9][\w.-]*', args.tag):
        parser.error('Expected a version tag such as v1.0')
    files = snapshot(args.source)
    check_packages(files)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for path, data in sorted(files.items()):
            z.writestr(zipfile.ZipInfo('MY-copilot/' + path), data, zipfile.ZIP_DEFLATED)
    payload = buf.getvalue()
    digest = hashlib.sha256(payload).hexdigest()
    name = f'MY-copilot-{args.tag}.zip'
    print(name, len(files), 'files, SHA256', digest, flush=True)
    if args.publish is None:
        with open(name, 'xb') as out:
            out.write(payload)
        return
    if args.publish != digest:
        raise SystemExit('Reviewed digest differs. Build and review again.')
    with tempfile.TemporaryDirectory() as tmp:
        asset = Path(tmp) / name
        asset.write_bytes(payload)
        subprocess.run(['gh', 'release', 'upload', args.tag, str(asset), '--repo', REPO],
                       check=True)


if __name__ == '__main__':
    main()
