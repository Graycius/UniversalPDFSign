$ErrorActionPreference='Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$certs=@()
try {
  $certs += New-SelfSignedCertificate -Subject 'CN=UniversalPDFSign CI disposable CNG' -Type Custom -KeyUsage DigitalSignature,NonRepudiation -KeyAlgorithm RSA -KeyLength 2048 -Provider 'Microsoft Software Key Storage Provider' -CertStoreLocation 'Cert:\CurrentUser\My' -NotAfter (Get-Date).AddDays(1)
  $certs += New-SelfSignedCertificate -Subject 'CN=UniversalPDFSign CI disposable CAPI' -Type Custom -KeyUsage DigitalSignature,NonRepudiation -KeyAlgorithm RSA -KeyLength 2048 -KeySpec Signature -Provider 'Microsoft Enhanced RSA and AES Cryptographic Provider' -CertStoreLocation 'Cert:\CurrentUser\My' -NotAfter (Get-Date).AddDays(1)
  $certs += New-SelfSignedCertificate -Subject 'CN=UniversalPDFSign CI disposable CNG ECDSA' -Type Custom -KeyUsage DigitalSignature,NonRepudiation -KeyAlgorithm ECDSA_nistP256 -Provider 'Microsoft Software Key Storage Provider' -CertStoreLocation 'Cert:\CurrentUser\My' -NotAfter (Get-Date).AddDays(1)
  $sha=[System.Security.Cryptography.SHA256]::Create()
  try { $env:TEST_NATIVE_CERTS=($certs | ForEach-Object { [Convert]::ToHexString($sha.ComputeHash($_.RawData)).ToLower() }) -join ',' } finally { $sha.Dispose() }
  & '.venv\Scripts\python.exe' -m unittest discover -s tests -p test_windows_store.py -v
  if ($LASTEXITCODE -ne 0) { throw 'Windows native signature tests failed' }
} finally {
  Remove-Item Env:\TEST_NATIVE_CERTS -ErrorAction SilentlyContinue
  foreach ($cert in $certs) { Remove-Item ('Cert:\CurrentUser\My\'+$cert.Thumbprint) -DeleteKey -ErrorAction SilentlyContinue }
}
