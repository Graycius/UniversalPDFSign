param([switch]$FullDrivers = $true)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$dest = Join-Path (Get-Location) 'package\drivers'
New-Item -ItemType Directory -Force $dest | Out-Null
$manifest = @()
function Get-VerifiedFile($url,$name,$hash) {
  $p = Join-Path $dest $name
  Invoke-WebRequest -Uri $url -OutFile $p
  if ((Get-FileHash $p -Algorithm SHA256).Hash.ToLower() -ne $hash) { Remove-Item $p; throw "Hash mismatch: $name" }
  return $p
}
$base = 'https://github.com/OpenSC/OpenSC/releases/download/0.27.1/'
$name = 'OpenSC-0.27.1-Light_x64.msi'
$hash = '2df6fb9078c5a6fc97d221f111158cb3f887e1e3c2dbb6892f58455a7015b5b8'
$p = Get-VerifiedFile ($base+$name) $name $hash
$s = Get-AuthenticodeSignature -LiteralPath $p
if ($s.Status -ne 'Valid') { throw 'OpenSC Authenticode verification failed' }
$null = Get-VerifiedFile ($base+'opensc-0.27.1.tar.gz') 'opensc-0.27.1.tar.gz' '976f4a23eaf3397a1a2c3a7aac80bf971a8c3d829c9a79f06145bfaeeae5eca7'
$manifest += @{name='OpenSC 0.27.1 Light x64';file=$name;sha256=$hash;signer=$s.SignerCertificate.Subject;source=$base+$name}
# Full installers, where available; on x64 the official OpenSC x64 installer
# may already provide both architectures. Do not install competing variants automatically.
if ($FullDrivers) {
  # Exact official OpenSC 0.27.1 asset digests. Never silently omit a full-bundle component.
  $variants = [ordered]@{
    'OpenSC-0.27.1_x64.msi' = '88ea45e848063ff5f3594a457b7f023223472eae9c9c543f8035f7689bb7b319'
    'OpenSC-0.27.1_x86.msi' = '266e1cc593922814a695951f9f39cafe22d9334ab5e5aa96b607bd045a9dfe49'
    'OpenSC-0.27.1-Light_x86.msi' = 'e3cc46e14bc3c49054f974928440f748039d142855690766e997f2567c461bce'
  }
  foreach ($variant in $variants.Keys) {
    $h = $variants[$variant]
    $v = Get-VerifiedFile ($base+$variant) $variant $h
    $vs = Get-AuthenticodeSignature -LiteralPath $v
    if ($vs.Status -ne 'Valid' -or $vs.SignerCertificate.Subject -ne $s.SignerCertificate.Subject) { throw "OpenSC publisher mismatch: $variant" }
    $manifest += @{name=$variant;file=$variant;sha256=$h;signer=$vs.SignerCertificate.Subject;source=$base+$variant}
  }
  $yb = 'https://developers.yubico.com/yubico-piv-tool/Releases/'
  $ys = 'yubico-piv-tool-2.7.3.tar.gz'
  Invoke-WebRequest -Uri ($yb+$ys) -OutFile (Join-Path $dest $ys)
  if ((Get-Item (Join-Path $dest $ys)).Length -le 0) { throw 'Yubico corresponding source missing' }
  foreach ($yn in @('yubico-piv-tool-2.7.3-win64.msi','yubico-piv-tool-2.7.3-win32.msi')) {
    $piv = Join-Path $dest $yn
    Invoke-WebRequest -Uri ($yb+$yn) -OutFile $piv
    $sig = Get-AuthenticodeSignature -LiteralPath $piv
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch '(^|,\s*)(O|CN)=Yubico(\s|,|$)') { throw "Yubico publisher not verified: $yn" }
    $manifest += @{name=$yn;file=$yn;sha256=(Get-FileHash $piv -Algorithm SHA256).Hash.ToLower();signer=$sig.SignerCertificate.Subject;source=$yb+$yn}
  }
  if ($manifest.Count -ne 6) { throw 'Full middleware inventory incomplete' }
  Write-Host 'Full distribution: all six verified official MSI packages, corresponding source and notices.'
} else {
  Write-Host 'Compact distribution: OpenSC Light x64 and matching source only. Other official drivers remain available separately.'
}
ConvertTo-Json -InputObject @($manifest) -Depth 4 | Set-Content -Encoding utf8 (Join-Path $dest 'manifest.json')
$profile = if ($FullDrivers) { 'full' } else { 'compact' }
$inventory = @{profile=$profile;installers=@($manifest | ForEach-Object {$_.file});files=@(Get-ChildItem -LiteralPath $dest -File | ForEach-Object { @{file=$_.Name;sha256=(Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower();bytes=$_.Length} })}
ConvertTo-Json -InputObject $inventory -Depth 5 | Set-Content -Encoding utf8 (Join-Path $dest 'distribution.json')
Copy-Item 'build\DRIVER-LICENSES.txt' $dest
Get-Content (Join-Path $dest 'manifest.json')
