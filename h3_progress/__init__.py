"""Download progress page: open <your ComfyUI link>/h3/downloads (auto refreshes)."""
import html
import os
from pathlib import Path
from aiohttp import web
from server import PromptServer

NODE_CLASS_MAPPINGS = {}
FOLDERS = ('diffusion_models', 'text_encoders', 'vae', 'latent_upscale_models', 'vae_approx', 'loras')


def _root():
    return Path(os.environ.get('COMFY_DIR') or os.environ.get('WORKSPACE', '/workspace') + '/ComfyUI') / 'models'


def _page():
    rows, total = [], 0
    for folder in FOLDERS:
        d = _root() / folder
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if not p.is_file() or p.name.endswith('.aria2'):
                continue
            size = p.stat().st_size
            partial = p.name.endswith('.part')
            if not partial:
                total += size
            rows.append((folder, p.name, size / 1e9, 'DOWNLOADING' if partial else 'done'))
    log = Path(os.environ.get('H3_LOG_DIR') or os.environ.get('WORKSPACE', '/workspace') + '/dl_logs') / 'downloads.log'
    tail = ''
    if log.is_file():
        tail = ''.join(log.read_text(errors='replace').splitlines(True)[-15:])
    body = ''.join(
        '<tr><td>%s</td><td>%s</td><td>%.2f GB</td><td><b>%s</b></td></tr>'
        % (html.escape(f), html.escape(n), g, s) for f, n, g, s in rows)
    return ('<html><head><meta http-equiv="refresh" content="5"><title>H3 downloads</title>'
            '<style>body{font:15px sans-serif;background:#111;color:#eee;padding:20px}'
            'td{padding:3px 14px}pre{background:#222;padding:10px}</style></head><body>'
            '<h2>H3 downloads (refreshes every 5 s)</h2><p>Finished files: %.1f GB</p>'
            '<table>%s</table><h3>Log</h3><pre>%s</pre></body></html>'
            % (total / 1e9, body, html.escape(tail)))


@PromptServer.instance.routes.get('/h3/downloads')
async def h3_downloads(request):
    return web.Response(text=_page(), content_type='text/html')
