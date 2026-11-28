"""Create a temporary tar.gz OUTSIDE the repo; exclude old and local metadata."""
from pathlib import Path
import sys
import tarfile

source, output = map(lambda x: Path(x).resolve(), sys.argv[1:])
repo = Path(__file__).resolve().parent
if source.name != 'ComfyUI-H3-SceneManager' or not (source / '__init__.py').is_file():
    raise SystemExit('Select the ComfyUI-H3-SceneManager folder.')
if source.is_relative_to(repo) or output.is_relative_to(repo):
    raise SystemExit('Plaintext source and temporary archive must be outside this repo.')
SKIP = {'old', '.git', '__pycache__', '.venv', 'venv', 'node_modules'}
with tarfile.open(output, 'w:gz') as tf:
    for path in sorted(source.rglob('*')):
        rel = path.relative_to(source)
        if any(p.lower() in SKIP for p in rel.parts):
            continue
        if path.is_symlink():
            raise SystemExit('Symlinks are not allowed in the node archive.')
        if path.suffix.lower() in {'.pyc', '.pyo'}:
            continue
        if path.name == '.env' or path.name.startswith('.env.') or path.suffix.lower() in {'.pem', '.key'}:
            raise SystemExit('Possible credential file found. Review source before packing.')
        if path.is_file():
            tf.add(path, arcname=str(Path(source.name) / rel), recursive=False)
print('Temporary archive created outside the repository; old/ excluded.')
