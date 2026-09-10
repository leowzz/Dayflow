"""Validate version metadata and create a local release commit plus annotated tag."""
import argparse
from pathlib import Path
import plistlib
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PROJECT = Path('Dayflow/Dayflow.xcodeproj/project.pbxproj')
PLIST = Path('Dayflow/Dayflow/Info.plist')
FILES = [Path('.env'), Path('.env.example'), PROJECT, PLIST]
VERSION = re.compile(r'v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def validate(value):
    if not VERSION.fullmatch(value):
        raise ValueError('Expected version vMAJOR.MINOR.PATCH')
    return value


def read_env(path):
    values = [line for line in path.read_text().splitlines() if re.match(r'\s*version\s*=', line)]
    if len(values) != 1 or not values[0].startswith('version='):
        raise ValueError(f'{path}: expected exactly one version=vMAJOR.MINOR.PATCH')
    return validate(values[0][8:])


def check(expected=None):
    version = read_env(ROOT / '.env')
    if read_env(ROOT / '.env.example') != version:
        raise ValueError('.env.example version mismatch')
    project = (ROOT / PROJECT).read_text()
    versions = re.findall(r'MARKETING_VERSION = ([^;]+);', project)
    builds = re.findall(r'CURRENT_PROJECT_VERSION = ([^;]+);', project)
    plist = plistlib.loads((ROOT / PLIST).read_bytes())
    if not versions or set(versions) != {version[1:]}:
        raise ValueError('Xcode marketing version mismatch')
    if not builds or len(set(builds)) != 1 or not builds[0].isdigit():
        raise ValueError('Xcode build numbers must agree')
    if plist['CFBundleShortVersionString'] != version[1:] or plist['CFBundleVersion'] != builds[0]:
        raise ValueError('Info.plist version mismatch')
    if expected is not None and validate(expected) != version:
        raise ValueError('Tag does not match committed version')
    return version, int(builds[0])


def release(requested=None):
    if git('status', '--porcelain', '--untracked-files=all'):
        raise ValueError('Release requires a clean worktree')
    current, build = check()
    parts = [int(x) for x in current[1:].split('.')]
    version = validate(requested) if requested else f'v{parts[0]}.{parts[1]}.{parts[2] + 1}'
    if tuple(map(int, version[1:].split('.'))) <= tuple(parts):
        raise ValueError('Release version must increase')
    if git('tag', '--list', version):
        raise ValueError(f'Tag already exists: {version}')
    git('symbolic-ref', '--quiet', '--short', 'HEAD')
    originals = {p: (ROOT / p).read_bytes() for p in FILES}
    committed = False
    try:
        for name in ['.env', '.env.example']:
            p = ROOT / name
            p.write_text(re.sub(r'^version=.*$', 'version=' + version, p.read_text(), flags=re.M))
        p = ROOT / PROJECT
        text = re.sub(r'MARKETING_VERSION = [^;]+;', f'MARKETING_VERSION = {version[1:]};', p.read_text())
        text = re.sub(r'CURRENT_PROJECT_VERSION = [^;]+;', f'CURRENT_PROJECT_VERSION = {build + 1};', text)
        p.write_text(text)
        p = ROOT / PLIST
        data = plistlib.loads(p.read_bytes())
        data.update(CFBundleShortVersionString=version[1:], CFBundleVersion=str(build + 1))
        p.write_bytes(plistlib.dumps(data, sort_keys=False))
        check(version)
        git('add', '--', *map(str, FILES))
        git('commit', '-m', f'release: {version} ({build + 1})')
        committed = True
        git('tag', '-a', version, '-m', f'Dayflow {version}')
    except Exception:
        if not committed:
            for path, content in originals.items():
                (ROOT / path).write_bytes(content)
            git('reset', '--quiet', 'HEAD', '--', *map(str, FILES))
        raise
    print(f'Created {version}. Nothing pushed. Publish with: git push origin HEAD && git push origin {version}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['check', 'release'])
    parser.add_argument('--version')
    args = parser.parse_args()
    try:
        if args.command == 'check':
            print(check(args.version)[0])
        else:
            release(args.version)
    except (ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'{error}\n')
