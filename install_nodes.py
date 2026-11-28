"""Build-only public-node installer. Never install any torch ecosystem package."""
import importlib.metadata as md
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path('/opt/workspace-internal/ComfyUI/custom_nodes')
PACKS = {
    'ComfyUI-VideoHelperSuite': 'Kosinkadink',
    'ComfyUI-KJNodes': 'kijai',
    'ComfyUI-VFI': 'GACLove',
}
PROTECTED = ('torch', 'torchvision', 'torchaudio', 'torchcodec')

def run(*args):
    subprocess.run(args, check=True)

before = {}
for name in PROTECTED:
    try:
        before[name] = md.version(name)
    except md.PackageNotFoundError:
        if name != 'torchcodec':
            raise
assert before['torch'] == '2.10.0+cu130', f'Unexpected base torch: {before["torch"]}'
constraints = Path('/opt/h3/torch-constraints.txt')
constraints.write_text(''.join(f'{n}=={v}\n' for n, v in before.items()))
requirements = []
revisions = {}
for name, owner in PACKS.items():
    dest = ROOT / name
    run('git', 'clone', '--depth', '1', f'https://github.com/{owner}/{name}.git', str(dest))
    revisions[name] = subprocess.check_output(['git', '-C', str(dest), 'rev-parse', 'HEAD'], text=True).strip()
    requirements += ['-r', str(dest / 'requirements.txt')]

# Resolve once. If the plan contains torch (even the same version), reject it.
# Installing only the resolver's exact URLs with --no-deps prevents a second
# dependency resolver from deciding to replace torch during installation.
report = '/tmp/h3-pip-plan.json'
run(sys.executable, '-m', 'pip', 'install', '--dry-run', '--report', report,
    '--no-cache-dir', '-c', str(constraints), *requirements)
plan = json.loads(Path(report).read_text())['install']
for item in plan:
    name = item['metadata']['name'].lower().replace('_', '-')
    assert name not in PROTECTED, f'Refusing to install protected package: {name}'
urls = [x['download_info']['url'] for x in plan]
if urls:
    run(sys.executable, '-m', 'pip', 'install', '--no-cache-dir', '--no-deps', *urls)
assert before == {n: md.version(n) for n in before}, 'Torch ecosystem changed'
Path('/opt/h3/build-versions.json').write_text(json.dumps({'torch': before, 'nodes': revisions}, indent=2))
# Check dependencies without loading a GPU or downloading models.
run(sys.executable, '-m', 'pip', 'check')
print('H3: torch preserved; public dependencies installed.')
