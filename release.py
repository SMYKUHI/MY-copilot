"""Build a reviewed snapshot and optionally attach it to an existing release."""
import argparse
import base64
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
    r'@|-----BEGIN .*PRIVATE KEY|github_pat_|gh[pousr]_|AKIA[A-Z0-9]{16}|sk-[\w-]{15,}'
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
        if not re.fullmatch(r'(?:[\w-]+/)*[\w-][\w.-]*\.(md|csv|json|jsonl|txt|py|zip)', name):
            raise SystemExit(f'Unsafe path: {name}')
        if name not in blobs:
            raise SystemExit(f'Missing or non-regular file: {name}')
        data = git('cat-file', 'blob', blobs[name])
        if not name.endswith('.zip'):
            for n, line in enumerate(data.decode('utf8').splitlines(), 1):
                if name == 'agent/scripts/feedback_memory.py':
                    # Literal formula prefix in the CSV injection check.
                    line = line.replace("startswith(('=','+','-','@'))", "startswith(...)")
                if RISK.search(line.replace('00000000-0000-4000-8000-', 'demo-')):
                    raise SystemExit(f'Review required: {name} line {n}')
        files[name] = data
    for register in ('project', 'writing_rule', 'review_rule', 'behavior_rule'):
        if len(files[f'masters/{register}_master.csv'].splitlines()) != 1:
            raise SystemExit(f'{register} register must be empty')
    for prefix, delta in (('', 'delta.02'), ('feedback.', 'feedback.delta.add')):
        posts = files[f'examples/{prefix}teams.posts.jsonl'].splitlines()
        payload = b''.join(base64.b64decode(json.loads(line)['data'], validate=True)
                           for line in posts)
        if payload != files[f'examples/{delta}.json'].rstrip(b'\n'):
            raise SystemExit(f'Unexpected encoded demo data for {delta}')
    return files


def check_skills(files):
    # Every embedded document must match a scanned, standalone file.
    manifest = json.loads(files['agent/package_manifest.json'])
    pending = {p for p in files if p.endswith('.zip')}
    resources = {'resources/' + Path(p).name: data for p, data in files.items()
                 if p.startswith(('masters/', 'schema/'))}
    resources['scripts/project_memory.py'] = files['agent/scripts/project_memory.py']
    resources['scripts/feedback_memory.py'] = files['agent/scripts/feedback_memory.py']
    for skill in manifest['skills']:
        name = skill['name']
        path = f'agent/dist/{name}.zip'
        pending.remove(path)
        raw = files[path]
        if hashlib.sha256(raw).hexdigest() != skill['sha256']:
            raise SystemExit(f'Hash mismatch: {path}')
        resources['SKILL.md'] = files[f'agent/skills/{name}/SKILL.md']
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if (z.comment or sorted(z.namelist()) != sorted(skill['files'])
                    or len(set(z.namelist())) != len(z.namelist())):
                raise SystemExit(f'Unexpected ZIP contents: {path}')
            for info in z.infolist():
                expected = resources.get(info.filename)
                if (info.comment or info.extra or expected is None
                        or info.file_size != len(expected) or z.read(info) != expected):
                    raise SystemExit(f'Unexpected resource in {path}')
    if pending:
        raise SystemExit('Unlisted archive')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('tag')
    parser.add_argument('--publish', metavar='REVIEWED_SHA256')
    args = parser.parse_args()
    if not re.fullmatch(r'v[0-9][\w.-]*', args.tag):
        parser.error('Expected a version tag such as v1.0')
    files = snapshot(args.source)
    check_skills(files)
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
