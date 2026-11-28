# H3 Comfy: Windows setup, one step at a time

This bundle builds `ghcr.io/YOUR-GITHUB-USERNAME/h3-comfy:latest`.
The workflow determines YOUR-GITHUB-USERNAME automatically. No Docker installation
is needed on Windows for the GitHub build. You still need your own GitHub account.

Prepared on 28 November 2026. This is a prepared configuration, not a published or
GPU-tested image. The encrypted archive must be created privately on your PC before
the first build. No password has been generated or requested in this conversation.

## What is included

| File | Purpose |
| --- | --- |
| Dockerfile | Exact Vast base, public nodes and their dependencies, encrypted archive only |
| start.sh | Normal base startup plus a hook after workspace copy and before ComfyUI |
| unlock_node.py | GPG decryption and safe extraction at runtime |
| install_nodes.py | Dependency resolution that refuses any torch package installation |
| h3_server_downloads.sh / download_models.py | Your six existing model downloads, resumable, no package installation |
| tg_watcher.py | Included, disabled; no messages are sent at boot |
| Encrypt-Node.ps1 / pack_node.py | Windows packing, encryption and decryption verification |
| .github/workflows/build.yml | Automatic/main and manual builds, GHCR push |
| .dockerignore / .gitignore | Explicit file allowlists |

`h3sm.enc` is intentionally absent until you run encryption. Do not create an empty
placeholder. Do not put the plaintext SceneManager folder anywhere inside this folder.

## A. Encrypt on Windows

1. Keep this folder at `D:\AI\h3-comfy`.
2. Leave your private source at
   `D:\AI\ComfyUI\custom_nodes\ComfyUI-H3-SceneManager`.
3. Open [Gpg4win](https://www.gpg4win.org/download.html) in your browser.
   Click the Gpg4win download button. If a donation choice appears, a donation is optional.
4. Open the downloaded installer, approve the Windows prompt, select your language,
   click Next, keep GnuPG and Kleopatra selected, then Install and Finish.
   You do not need to create a personal OpenPGP certificate: this uses a password.
5. Open your password manager and create an entry named `H3 image encryption`.
   Generate and save a random password of at least 32 characters. A 64-character
   random hexadecimal password is convenient for private template fields.
   Do not send the password to ChatGPT or save it in a text file in this folder.
6. Optional exact Windows command to generate 256 random bits directly to the
   clipboard without printing the password: click Start, type PowerShell, open it,
   and paste this block. Then paste into your password manager and SAVE the entry.

```powershell
$randomBytes = New-Object byte[] 32
$rng = [Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($randomBytes)
$rng.Dispose()
Set-Clipboard -Value ([BitConverter]::ToString($randomBytes).Replace('-', '').ToLowerInvariant())
[Array]::Clear($randomBytes, 0, $randomBytes.Length)
```

7. In the same PowerShell window, run:

```powershell
Set-Location -LiteralPath 'D:\AI\h3-comfy'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Encrypt-Node.ps1
```

   The execution-policy override applies only to this process; it does not change
   Windows policy permanently. Python is already available on this PC.
8. A password prompt opens. Paste your saved password, confirm it, and click OK.
9. The script asks for it again to verify that the encrypted archive decrypts
   correctly. Enter the same saved password. Wait for `Verified h3sm.enc created`.
10. Open File Explorer, paste `D:\AI\h3-comfy` into its address bar, press Enter,
    and confirm `h3sm.enc` exists. This is the ONLY private-node file to upload.
11. Clear the clipboard after saving the password: `Set-Clipboard -Value ''`.

The exact encryption command inside the script is:

```powershell
& $gpgExe --rfc4880 --no-symkey-cache --symmetric --cipher-algo AES256 --s2k-mode 3 --s2k-count 65011712 --output $cipherArchive $plainArchive
```

The script finds GPG, packs the node into a temporary directory OUTSIDE the repo,
excludes every `old` directory, encrypts with AES-256, verifies decrypted bytes with
SHA-256, copies only `h3sm.enc` into the repo, and removes the temporary archives.
Plaintext remains in its original local source folder. Normal deletion is not
forensic secure erasure; use a disk-encrypted PC for protection of local source.

## B. Create the GitHub repository and upload

Use a PUBLIC repository for free standard GitHub-hosted Actions builds.
GHCR container image storage/bandwidth is currently free. This does not make GPU
rental, GPU storage, or provider-side transfer charges free.

1. Visit [GitHub](https://github.com), sign in, or click Sign up and create your
   account. Account signup/verification requires you; no shared assistant account
   should own your image.
2. Click the **+** near the top-right, then **New repository**.
3. Repository name: `h3-comfy`. Owner: your own account.
4. Choose **Public**. Do not select a template. Click **Create repository**.
5. On the new page click **uploading an existing file** (or **Add file → Upload files**).
6. In File Explorer open `D:\AI\h3-comfy`. Select the listed project files and `.github`
   folder, plus `h3sm.enc`, and drag them into the upload area. Include Encrypt-Node.ps1.
   NEVER select `__pycache__` or a plaintext `ComfyUI-H3-SceneManager` folder.
   Upload the CONTENTS, not a ZIP or a parent directory. The GitHub browser uploader
   does NOT obey .gitignore: you must exclude those folders yourself. Git's normal
   add/commit flow obeys .gitignore; Docker separately obeys .dockerignore.
   Enable **View → Show → Hidden items** if you cannot see `.github`.
7. Review the list: there must be NO `ComfyUI-H3-SceneManager` directory, `.env`,
   token file, plaintext `.tar.gz`, output video, or model file.
8. Enter commit message `Initial encrypted H3 image setup`. Select commit to
   `main`, then click **Commit changes**.
9. Open **Actions → Build H3 Comfy image**. Click the current run, then **build**
   to see progress. A green check means build/push succeeded; red means stop and
   inspect the failing step before renting anything.

If the browser did not upload `.github/workflows/build.yml`, click **Add file →
Create new file**, type `.github/workflows/build.yml` as the filename, open the
local file in Notepad, paste its complete contents, and click **Commit changes**.
The same method works for other dotfiles. GitHub rejects files above 100 MiB;
browser uploads have a lower 25 MiB per-file limit. Check `h3sm.enc` size first;
if it exceeds 25 MiB, use GitHub Desktop to commit/push the same allowlisted folder.

The workflow uses `GITHUB_TOKEN` automatically. Do NOT create Actions secrets
named H3_KEY or CIVITAI_TOKEN. No decryption happens during the build.
The runner cleanup removes unused SDKs, browsers, package caches and Docker images.
The old 45 GB cutoff is removed: it was an estimate, not a measured minimum.
Buildx pushes directly to GHCR with load=false, without a second locally loaded
image, exported image tar, Actions cache, or build-record artifact. This stays on
the standard ubuntu-24.04 runner even below 45 GB. A successful build is still
required to establish actual disk feasibility; no paid runner fallback exists.

Manual build: **Actions → Build H3 Comfy image → Run workflow → main → Run workflow**.
The completed run's Summary displays the exact image name and dated tag.

## C. Make the IMAGE package public

The repository and container package have separate visibility settings.

1. After the first successful build, click your GitHub avatar → **Your profile**.
2. Open **Packages**, then **h3-comfy**.
3. Click **Package settings** on the right.
4. Find **Danger Zone → Change visibility**, choose **Public**, enter the
   requested package name, and confirm.
5. Open the package page in an incognito/private browser window. It should be
   visible without signing in. The GPU templates need no GHCR login credentials.

Anyone can download the encrypted archive. A long random password protects it
against offline guessing. Once unlocked on a server, the code exists in runtime
storage; anyone with root/host access can read it. Do not commit/snapshot an
unlocked running container into a public image. Encryption is not a host sandbox.

## D. Vast.ai PRIVATE template

This setup uses **SSH launch mode with an explicit on-start command**. Vast SSH
mode replaces the Docker entrypoint, so the on-start command is required. It
retains Vast-provided SSH and invokes the image's normal portal/supervisor boot.

1. Open [Vast Templates](https://cloud.vast.ai/templates), sign in, click
   **Create Template** (or **New Template**).
2. Name: `H3 Comfy Private`. Leave publishing/sharing OFF; save as PRIVATE.
3. Image Path:Tag: paste the image name from the Actions Summary, for example
   `ghcr.io/YOUR-GITHUB-USERNAME/h3-comfy:latest`.
4. Leave registry username/password blank: the image package is public.
5. Under **Ports**, add TCP **8188**, **1111**, and **22**.
   Add **8080** only if you want Jupyter; use Jupyter+SSH launch mode for that option.
6. Under **Environment Variables**, add these rows using the UI fields, not shell commands:

| Name | Value |
| --- | --- |
| H3_KEY | Your saved encryption password |
| CIVITAI_TOKEN | Your private Civitai API token |
| LORA_URLS | Direct HTTPS LoRA download links separated by spaces; optional |
| OPEN_BUTTON_PORT | `1111` |
| PORTAL_CONFIG | `localhost:8188:18188:/:ComfyUI` |

7. Select **Interactive shell server, SSH** under Launch Mode.
8. In **On-start Script**, paste exactly:

```bash
exec /opt/h3/start.sh
```

9. Leave provisioning script/manifest fields empty; do not add a script that
   installs dependencies, updates ComfyUI, or changes torch.
10. Save the template as **PRIVATE**. In account **Keys**, add your SSH public
    key if you use an SSH client. Never paste the SSH private key.
11. Select the template in the rental search. Set disk space to **at least 150 GB**;
    200 GB gives more room for output videos. Choose an **x86_64 NVIDIA CUDA-13-compatible
    host**; prefer a host explicitly supporting CUDA 13.2 or newer for this base.
12. Review cost and hardware before clicking Rent. This is the first paid step;
    nothing in this bundle rents hardware automatically.
13. After boot, open the instance card's portal (**Open**) and select **ComfyUI**.
    Container port 8188 is the authenticated proxy; ComfyUI itself remains at 18188.
    Vast maps container ports to random external ports; do not assume HOST:8188.

Optional Jupyter: use **Jupyter-python notebook + SSH**, keep the same on-start
command, expose 8080, and set PORTAL_CONFIG to
`localhost:8188:18188:/:ComfyUI|localhost:8080:18080:/:Jupyter`.

## E. RunPod PRIVATE template

1. Open [RunPod console](https://console.runpod.io), then **Templates → New Template**.
2. Name: `H3 Comfy Private`. Select GPU Pod, not Serverless.
3. Container Image: your exact GHCR image name. Registry authentication: blank.
4. Container Start Command / Docker command: **leave blank** so start.sh runs.
5. Container disk: **at least 80 GB**; 120–150 GB gives more space for LoRAs and videos.
   Volume disk: **0 GB** if the UI permits. No network volume is required.
   ComfyUI and models use `/opt/workspace-internal/ComfyUI` on the container disk.
   A volume mounted at `/workspace` will not be used for models.
6. Expose HTTP port **8188**. Expose TCP port **22** if you want direct SSH.
7. Add H3_KEY, CIVITAI_TOKEN and optional LORA_URLS under **Environment Variables**. Keep template
   visibility **Private**; do not enable Public/Share.
8. Save. Under account Settings add your SSH public key. Ensure the Pod passes
   that public key through `PUBLIC_KEY` if using direct SSH.
9. Deploy from this template only after the GHCR build is green/public. Select
   x86_64 NVIDIA hardware compatible with this CUDA 13 base. Review billing first.
10. Open the Pod → **Connect → HTTP Service / port 8188**.

The RunPod branch detects RUNPOD_POD_ID and does NOT run any Vast boot script,
portal or Supervisor. It sets up SSH from PUBLIC_KEY, unlocks the node, starts
background downloads, then runs ComfyUI on 0.0.0.0:8188 with /venv/main/bin/python.
The foreground controller forwards shutdown signals and restarts ComfyUI five
seconds after it exits. Models and outputs stay on container disk, which is not
durable network storage; download wanted outputs before resetting/terminating.
RunPod's normal 8188 HTTP service is the access path. Treat that URL as access to the application; do not
share it. Port exposure alone does not add ComfyUI login authentication.

Do not mount over /opt, /root or /venv: those contain the built installation.
Reusing an old /workspace/ComfyUI can retain older core/public nodes because Vast
copies its seed only when the destination is absent. Use a fresh workspace when
updating the image's software; move only the desired model/output/user data.
Private-node-only updates are unlocked again on every container boot.

## F. Check without generating a video

At guided Step 5, compare current suitable offers on BOTH platforms (GPU, CUDA
compatibility, disk and transfer costs). Rent on the cheaper suitable platform
first, verify the checks below, then test the other platform. Do not rent both
simultaneously or leave an idle test GPU billing. Confirm each paid rental at that
step. Neither platform has been boot-tested by this preparation work.

1. Open logs in the provider's instance/Pod panel.
2. Look for `H3: SceneManager unlocked.` and
   `H3: model/LoRA downloader started`.
3. ComfyUI's startup should report `pytorch version: 2.10.0+cu130`.
4. Open ComfyUI and search the node menu for your H3 SceneManager nodes. An unlock
   message proves decryption, not successful node import: also check for
   `IMPORT FAILED` in ComfyUI logs.
5. Open a terminal/SSH session and run:

```bash
/venv/main/bin/python -c "import torch; print(torch.__version__)"
cat /opt/h3/build-versions.json
tail -n 30 /workspace/dl_logs/downloads.log
/venv/main/bin/python /opt/h3/download_models.py status
```

For RunPod, use these last two commands instead (SSH shells do not inherit the
COMFY_DIR value exported inside the startup process):

```bash
tail -n 30 /var/log/h3/downloads.log
COMFY_DIR=/opt/workspace-internal/ComfyUI /venv/main/bin/python /opt/h3/download_models.py status
```

LORA_URLS is a whitespace-separated list of direct HTTPS download links, not model
web pages. URLs containing literal spaces must encode them as %20. It is read only
at runtime; URLs, query tokens and redirect URLs are never printed. Downloads go
into models/loras with stable names such as lora_<16-character-hash>.safetensors;
these names avoid disclosing URL contents and collisions between equal filenames.
The same exact URL reuses the same filename and skips a completed download.
Changing a signed URL can change its generated filename. Civitai links can use
CIVITAI_TOKEN; public or already-authorized links also work without that variable.
LoRA downloads run even when CIVITAI_TOKEN is absent; the six base models retain
their CIVITAI_TOKEN gate. Download links ending .pt/.pth/.ckpt/.bin retain that
extension; extensionless links are treated as safetensors. Failed downloads retain
partial files for retry and report only their generated filename, never the URL.

Expected: DOWNLOADING, then DONE for each of the six model files, or SKIP for an
existing nonempty final file. ComfyUI can open before downloads finish. Refresh
its model list/browser once all six are done. Do not queue until they are ready.

If H3_KEY is missing or wrong, ComfyUI still starts and SceneManager stays disabled.
Correct the private template value and launch with it; edits to a template do not
retroactively change an existing container's environment. Do not print `env` or
`/etc/environment` into logs or screenshots: they may contain your template secrets.

Downloads resume `.part` files. New completed downloads receive a basic safetensors
header check, not a full checksum verification; your source manifest has no hashes.
Existing final files are trusted as requested. Failures never trigger torch repair.
The exact model URLs were copied from your local downloader; availability/access
and actual model loading have not been verified by downloading 40 GB here.

## G. Update the node or change the password

Node update, same password:

1. Edit the original local node folder (outside this repo).
2. Run Encrypt-Node.ps1 again and enter your saved password.
3. In GitHub, **Add file → Upload files**, upload only the new `h3sm.enc`, then
   **Commit changes** to main. Actions rebuilds automatically.
4. Wait for green, copy the new dated tag from the run Summary, update your private
   template image to that dated tag, then use it for your next instance.
   A dated tag avoids stale cached `latest` images.

Password change:

1. Generate and save a new random password. Keep the old one until migration succeeds.
2. Re-encrypt the local source using the new password; upload/commit h3sm.enc.
3. Wait for the successful new image build; note its dated tag.
4. Edit BOTH private templates: choose that new dated image tag and change H3_KEY
   to the new password together. Save them privately.
5. Use the new template for a new instance and verify node import. Do not expect
   a running old container to update automatically.
6. Retire old containers and old template copies when no longer needed.

A password change does not revoke old public ciphertext or plaintext already
copied by someone. Git history and old image tags can retain old encrypted builds;
assume those copies remain obtainable even if you delete your own tags.

## Checked facts and limits

- Exact base tag metadata lists PyTorch 2.10.0/cu130 and the normal entrypoint
  `/opt/instance-tools/bin/entrypoint.sh`.
- Upstream base source seeds `/opt/workspace-internal/ComfyUI`, uses `/venv/main`,
  syncs workspace at stage 36, and starts Supervisor at stage 65. Build assertions
  stop if the expected layout/launcher has changed.
- The chosen base already includes an SD1.5 benchmark model in an inherited
  layer. This Dockerfile adds NONE of your 40 GB of models. Removing that inherited
  model in a later layer would not remove its bytes from the public image.
- Public node repositories are cloned at build time. Their exact commits are
  recorded in build-versions.json; rebuilding later can pick up upstream changes.
- Local Python syntax, PowerShell parsing and synthetic archive tests are checked.
  Docker is not installed here. Full Docker build, Linux GPG unlock, live services,
  GPU imports and rendering remain unverified until the corresponding checks run.
- No paid server was rented, restarted or used for testing. No model download,
  Telegram send, GitHub publication or password handling was performed here.

## Final checklist

- [ ] Password saved privately; plaintext node remains outside h3-comfy.
- [ ] old/ is excluded; h3sm.enc is encrypted and round-trip verified locally.
- [ ] GitHub upload contains only allowlisted files and encrypted archive.
- [ ] Public repository uses a standard free runner; Actions build is green.
- [ ] GHCR h3-comfy package is PUBLIC and its dated tag is recorded.
- [ ] Vast/RunPod templates are PRIVATE; no keys or tokens in GitHub.
- [ ] Vast SSH on-start calls /opt/h3/start.sh; RunPod start override is blank.
- [ ] Ports and disk match the provider instructions above.
- [ ] ComfyUI opens; torch is 2.10.0+cu130; H3 imports without errors.
- [ ] All six model files finish downloading; watcher remains disabled.

Official references:

- [Vast base source](https://github.com/vast-ai/base-image)
- [Exact base tag](https://hub.docker.com/r/vastai/comfy/tags?name=v0.46.0-cuda-13.2-py312)
- [Vast template settings](https://docs.vast.ai/guides/templates/template-settings)
- [RunPod template settings](https://docs.runpod.io/pods/templates/create-custom-template)
- [GitHub Actions billing](https://docs.github.com/en/actions/concepts/billing-and-usage)
- [GHCR billing](https://docs.github.com/en/billing/concepts/product-billing/github-packages)
- [Package visibility](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility)
- [GnuPG manual](https://www.gnupg.org/documentation/manuals/gnupg/)
