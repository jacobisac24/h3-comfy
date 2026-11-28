"""Runtime-only AES-256 GPG unlock; no private source is needed during build."""
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tarfile
import tempfile
import uuid

NAME = 'ComfyUI-H3-SceneManager'

def unpack(archive, destination):
    # Reject traversal, links, device nodes, and unexpected archive roots.
    with tarfile.open(archive, 'r:gz') as tf:
        for member in tf.getmembers():
            p = PurePosixPath(member.name)
            if (p.is_absolute() or '..' in p.parts or not p.parts or
                    p.parts[0] != NAME or not (member.isdir() or member.isfile())):
                raise ValueError('Unsafe archive member')
        tf.extractall(destination, filter='data')
    if not (destination / NAME / '__init__.py').is_file():
        raise ValueError('Missing node entry point')

def main():
    os.umask(0o077)
    custom = Path(os.environ.get('COMFY_DIR', '/workspace/ComfyUI')) / 'custom_nodes'
    target = custom / NAME
    runtime = Path('/run/h3-node')
    # Never load a previously unlocked copy when this boot has no/wrong key.
    if target.is_symlink():
        target.unlink()
    elif target.exists():
        # Preserve an older user-installed copy, but disable ComfyUI discovery.
        disabled = custom / (NAME + '-' + uuid.uuid4().hex[:8] + '.disabled')
        target.rename(disabled)
    if runtime.exists():
        shutil.rmtree(runtime)
    key = os.environ.get('H3_KEY', '')
    if not key:
        print('H3: H3_KEY is missing; SceneManager disabled.', flush=True)
        return
    runtime.mkdir(mode=0o700)
    try:
        with tempfile.TemporaryDirectory(prefix='h3-unlock-', dir='/run') as tmp:
            tmp = Path(tmp)
            gnupg = tmp / 'gnupg'
            gnupg.mkdir(mode=0o700)
            archive = tmp / 'node.tar.gz'
            # Key travels through stdin, not a command-line argument or log.
            result = subprocess.run([
                'gpg', '--homedir', str(gnupg), '--batch', '--yes',
                '--pinentry-mode', 'loopback', '--passphrase-fd', '0',
                '--no-symkey-cache', '--output', str(archive),
                '--decrypt', '/opt/h3/h3sm.enc'],
                input=(key + '\n').encode(), stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL)
            if result.returncode:
                raise ValueError('Decrypt failed')
            unpack(archive, runtime)
        target.symlink_to(runtime / NAME, target_is_directory=True)
        print('H3: SceneManager unlocked.', flush=True)
    except Exception:
        shutil.rmtree(runtime, ignore_errors=True)
        print('H3: key incorrect, archive damaged, or extraction failed; SceneManager disabled.', flush=True)

if __name__ == '__main__':
    main()
