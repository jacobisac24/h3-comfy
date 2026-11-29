"""Resumable downloads; authentication and signed URLs never enter logs."""
from concurrent.futures import ThreadPoolExecutor
import json
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit

HF = 'https://huggingface.co/Comfy-Org/MiniMax-H3/resolve/main'
FILES = [
    ('10Eros_Max_h3_TURBO-hybrid_beta4_int8_convrot.safetensors', 'diffusion_models',
     'https://civitai.com/api/download/models/3275279?fileId=3159357'),
    ('qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors', 'text_encoders',
     HF + '/text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors'),
    ('minimax_h3_video_vae_int8_convrot.safetensors', 'vae',
     HF + '/vae/minimax_h3_video_vae_int8_convrot.safetensors'),
    ('minimax_h3_audio_vae_fp32.safetensors', 'vae',
     HF + '/vae/minimax_h3_audio_vae_fp32.safetensors'),
    ('minimax_h3_latent_upscaler_3d_conv_v1_bf16.safetensors', 'latent_upscale_models',
     'https://huggingface.co/LBH-123-AI/Minimax_h3_latent_Upscaler/resolve/main/minimax_h3_latent_upscaler_3d_conv_v1/minimax_h3_latent_upscaler_3d_conv_v1_bf16.safetensors'),
    ('taeh3.safetensors', 'vae_approx', 'https://huggingface.co/OzzyGT/taeh3/resolve/main/taeh3.safetensors'),
]

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def lora_files():
    # Opaque deterministic names avoid logging private URL path/query contents.
    # Different URLs cannot accidentally overwrite an identically named LoRA.
    items = []
    for url in dict.fromkeys(os.environ.get('LORA_URLS', '').split()):
        try:
            parsed = urlsplit(url)
            if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError('Use HTTPS download links without embedded login credentials')
            extension = Path(parsed.path).suffix.lower()
            if extension not in {'.safetensors', '.pt', '.pth', '.ckpt', '.bin'}:
                extension = '.safetensors'  # Civitai API URLs have numeric paths.
            name = 'lora_' + hashlib.sha256(url.encode()).hexdigest()[:16] + extension
            items.append((name, 'loras', url))
        except ValueError:
            print('H3: invalid LoRA link skipped (use a direct HTTPS download link).', flush=True)
    return items

def hf_lora_files():
    # All .safetensors files of a (private) Hugging Face repo, kept under their real names.
    repo, token = os.environ.get('HF_LORA_REPO', '').strip(), os.environ.get('HF_TOKEN', '').strip()
    if not repo or not token:
        return []
    try:
        request = urllib.request.Request(f'https://huggingface.co/api/models/{repo}/tree/main?recursive=true',
                                         headers={'Authorization': 'Bearer ' + token, 'User-Agent': 'H3-model-downloader'})
        with urllib.request.urlopen(request, timeout=60) as r:
            tree = json.load(r)
    except Exception:
        print('H3: could not list the Hugging Face LoRA repo (check HF_LORA_REPO and HF_TOKEN).', flush=True)
        return []
    items = []
    for entry in tree:
        path = entry.get('path', '')
        if entry.get('type') == 'file' and path.lower().endswith('.safetensors'):
            items.append((Path(path).name, 'loras', f'https://huggingface.co/{repo}/resolve/main/{path}', 'hf'))
    print(f'H3: {len(items)} LoRAs found in the Hugging Face repo.', flush=True)
    return items

def signed_url(url):
    # Do not forward the Civitai bearer token to a different host.
    token = os.environ.get('CIVITAI_TOKEN', '')
    if not token:
        raise ValueError('Missing token')
    request = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + token,
                                                  'User-Agent': 'H3-model-downloader'})
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=45):
            raise ValueError('Expected download redirect')
    except urllib.error.HTTPError as exc:
        if exc.code not in (301, 302, 303, 307, 308):
            raise
        location = exc.headers.get('Location', '')
        if not location.startswith('https://') or '\n' in location or '\r' in location:
            raise ValueError('Invalid redirect')
        return location

def download(item):
    name, folder, url = item[:3]
    hf_auth = len(item) > 3 and item[3] == 'hf'
    root = Path(os.environ.get('COMFY_DIR', '/workspace/ComfyUI')) / 'models' / folder
    root.mkdir(parents=True, exist_ok=True)
    final = root / name
    part = root / (name + '.part')
    # Only final files are skipped; incomplete transfers use .part + .aria2.
    if final.is_file() and final.stat().st_size > 0 and not Path(str(final) + '.aria2').exists():
        print('SKIP (exists): ' + name, flush=True)
        return True
    try:
        if url.startswith('https://civitai.com/') and os.environ.get('CIVITAI_TOKEN'):
            url = signed_url(url)
        print('DOWNLOADING: ' + name, flush=True)
        # URL is stdin data, never a process argument or aria2 log file.
        command = ['aria2c', '--input-file=-', '--continue=true', '--auto-file-renaming=false',
                   '--allow-overwrite=true', '--max-connection-per-server=8', '--split=8',
                   '--min-split-size=1M', '--max-tries=5', '--retry-wait=5',
                   '--connect-timeout=30', '--timeout=60', '--summary-interval=0',
                   '--console-log-level=error', '--download-result=hide']
        # aria2 ignores a global --out for links read from --input-file, which saved Hugging Face files
        # under hash names: give dir/out (and the private token header) per link, inside the stdin input.
        spec = url + '\n  dir=' + str(root) + '\n  out=' + part.name + '\n'
        if hf_auth:
            spec += '  header=Authorization: Bearer ' + os.environ.get('HF_TOKEN', '') + '\n'
        result = subprocess.run(command, input=spec.encode(),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if result.returncode or not part.is_file() or part.stat().st_size == 0:
            raise ValueError('Transfer incomplete')
        # Reject an HTML/JSON error page masquerading as safetensors.
        if name.endswith('.safetensors'):
            with part.open('rb') as f:
                length = int.from_bytes(f.read(8), 'little')
                if not 2 <= length <= min(100_000_000, part.stat().st_size - 8):
                    raise ValueError('Invalid safetensors header')
                header = json.loads(f.read(length))
                if not isinstance(header, dict):
                    raise ValueError('Invalid safetensors header')
        os.replace(part, final)
        print('DONE: ' + name, flush=True)
        return True
    except Exception:
        # Exception text can contain signed URLs. Deliberately do not print it.
        print('FAILED: ' + name + ' (check token, network, access and free disk; partial file retained)', flush=True)
        return False

def main():
    # Base models retain their original CIVITAI_TOKEN gate; LoRAs work independently.
    items = (FILES if os.environ.get('CIVITAI_TOKEN') else []) + lora_files() + hf_lora_files()
    if len(sys.argv) > 1 and sys.argv[1] == 'status':
        base = Path(os.environ.get('COMFY_DIR', '/workspace/ComfyUI')) / 'models'
        for name, folder, *_ in FILES + lora_files() + hf_lora_files():
            p = base / folder / name
            if p.is_file():
                print(f'EXISTS {p.stat().st_size / 1e9:.2f} GB  {name}')
            else:
                partial = p.with_name(name + '.part')
                size = partial.stat().st_size / 1e9 if partial.exists() else 0
                print(f'PARTIAL/WAITING {size:.2f} GB  {name}')
        return 0
    with ThreadPoolExecutor(max_workers=3) as pool:
        ok = list(pool.map(download, items))
    print('H3: all model files available.' if all(ok) else 'H3: some model downloads failed.', flush=True)
    return 0 if all(ok) else 1

if __name__ == '__main__':
    sys.exit(main())
