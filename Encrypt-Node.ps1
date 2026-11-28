# Run in Windows PowerShell. GPG prompts privately; never put the key in this script.
param([string]$Source = 'D:\AI\ComfyUI\custom_nodes\ComfyUI-H3-SceneManager')
$ErrorActionPreference = 'Stop'
$repoDir = $PSScriptRoot
$gpgPaths = @('C:\Program Files (x86)\GnuPG\bin\gpg.exe', 'C:\Program Files\GnuPG\bin\gpg.exe')
$gpgExe = $gpgPaths | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $gpgExe) {
    $gpgCommand = Get-Command gpg.exe -ErrorAction SilentlyContinue
    if ($gpgCommand) { $gpgExe = $gpgCommand.Source }
}
if (-not $gpgExe) { throw 'Install Gpg4win from https://www.gpg4win.org/ then run again.' }
$tempDir = Join-Path ([IO.Path]::GetTempPath()) ('h3-pack-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tempDir | Out-Null
$plainArchive = Join-Path $tempDir 'node.tar.gz'
$cipherArchive = Join-Path $tempDir 'h3sm.enc'
try {
    python (Join-Path $repoDir 'pack_node.py') $Source $plainArchive
    if ($LASTEXITCODE -ne 0) { throw 'Packing failed.' }
    # A GPG password dialog opens. Enter the SAME saved random password twice.
    & $gpgExe --rfc4880 --no-symkey-cache --symmetric --cipher-algo AES256 --s2k-mode 3 --s2k-count 65011712 --output $cipherArchive $plainArchive
    if ($LASTEXITCODE -ne 0) { throw 'Encryption failed; existing encrypted file unchanged.' }
    # Verify decryption before replacing a previously working archive.
    Write-Host 'Enter the password once more to verify the encrypted archive.'
    $verifiedArchive = Join-Path $tempDir 'verified.tar.gz'
    & $gpgExe --no-symkey-cache --output $verifiedArchive --decrypt $cipherArchive
    if ($LASTEXITCODE -ne 0) { throw 'Decryption verification failed.' }
    if ((Get-FileHash -LiteralPath $plainArchive).Hash -ne (Get-FileHash -LiteralPath $verifiedArchive).Hash) { throw 'Archive verification mismatch.' }
    Copy-Item -LiteralPath $cipherArchive -Destination (Join-Path $repoDir 'h3sm.enc') -Force
    Write-Host 'Verified h3sm.enc created. Password was not saved in the repo.'
} finally {
    # Delete only this verified, newly created temporary folder.
    $resolvedTemp = [IO.Path]::GetFullPath($tempDir)
    $tempRoot = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\') + '\'
    if (-not $resolvedTemp.StartsWith($tempRoot, [StringComparison]::OrdinalIgnoreCase)) { throw 'Unsafe cleanup path.' }
    Remove-Item -LiteralPath $resolvedTemp -Recurse -Force
}
