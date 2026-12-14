param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[0-9A-Fa-f]{40}$')][string]$Thumbprint,
    [switch]$TestOnly,
    [string]$TimestampUrl
)
$ErrorActionPreference = 'Stop'
$cert = Get-Item -LiteralPath "Cert:\CurrentUser\My\$Thumbprint"
if (!$cert.HasPrivateKey -or $cert.NotAfter -le (Get-Date) -or $cert.NotBefore -gt (Get-Date)) { throw 'Certificate unavailable or expired' }
if (@($cert.Extensions | Where-Object { $_.Oid.Value -eq '2.5.29.37' } | ForEach-Object { $_.EnhancedKeyUsages | ForEach-Object { $_.Value } }) -notcontains '1.3.6.1.5.5.7.3.3') { throw 'Code signing EKU required' }
if ($TestOnly) {
    if ($cert.Subject -ne 'CN=KeepGoing RC Test Only' -or $cert.Issuer -ne $cert.Subject) { throw 'Unexpected test certificate' }
    $tag = 'TEST-ONLY'
} else {
    if ($cert.Subject -eq $cert.Issuer -or $TimestampUrl -notmatch '^https://') { throw 'Provide a trusted signer and HTTPS RFC3161 timestamp URL' }
    $tool = (Get-Command signtool.exe -CommandType Application).Source
    $tag = 'signed'
}
function Invoke-CheckedPython {
    & python -B -X utf8 @args
    if ($LASTEXITCODE) { throw 'Build or signature check failed' }
}
function Protect-PackageFile([string]$File) {
    if ($TestOnly) {
        Set-AuthenticodeSignature -FilePath $File -Certificate $cert -HashAlgorithm SHA256 | Out-Null
        Invoke-CheckedPython "$PSScriptRoot\verify_signature.py" $File --test-only
    } else {
        & $tool sign /s My /sha1 $Thumbprint /fd SHA256 /tr $TimestampUrl /td SHA256 $File
        if ($LASTEXITCODE) { throw 'Signing failed' }
        Invoke-CheckedPython "$PSScriptRoot\verify_signature.py" $File
    }
    $sig = Get-AuthenticodeSignature -LiteralPath $File
    if ($sig.SignerCertificate.Thumbprint -ne $Thumbprint) { throw 'Signer mismatch' }
    if (!$TestOnly -and ($sig.Status -ne 'Valid' -or !$sig.TimeStamperCertificate)) { throw 'Missing timestamp or invalid signature' }
}
$repo = Split-Path $PSScriptRoot
$parent = Split-Path $repo
$stage = Join-Path $parent ('sign-' + [guid]::NewGuid().ToString('N'))
$src = Join-Path $stage 'app'
New-Item -ItemType Directory -Path $src | Out-Null
Push-Location $repo
try {
    Invoke-CheckedPython -c 'from tools.package_portable import ROOT, FILES; import shutil,sys,pathlib; dest=pathlib.Path(sys.argv[1]); files=FILES+sys.argv[2:]; [( (dest/f).parent.mkdir(parents=True,exist_ok=True),shutil.copyfile(ROOT/f,dest/f)) for f in files]' $src tools/package_portable.py tools/package_msi.py tests/test_instance.py kg_instance.py tests/test_launchers.ps1 desktop.py bridge.py kg_activity.py kg_locale.py kg_workflow.py
    Protect-PackageFile "$src\KeepGoingDesktop.exe"
    Invoke-CheckedPython "$src\tools\package_portable.py"
    Invoke-CheckedPython "$src\tools\package_msi.py"
    $msi = Get-Item "$stage\*.msi"
    Protect-PackageFile $msi.FullName
    $zip = Get-Item "$stage\*.zip"
    foreach ($file in $zip,$msi) {
        $name = $file.BaseName + '-' + $tag + $file.Extension
        $dest = Join-Path $parent $name
        Copy-Item -LiteralPath $file.FullName -Destination $dest -Force
        $hash = (Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash.ToLowerInvariant()
        "$hash  $name" | Set-Content -LiteralPath "$dest.sha256" -Encoding ascii
        Write-Output "$name $hash"
    }
} finally {
    Pop-Location
    if ((Resolve-Path -LiteralPath $stage).Path -eq $stage -and !(Get-Item -LiteralPath $stage).LinkType -and !(Get-ChildItem -LiteralPath $stage -Recurse -Force | Where-Object LinkType)) {
        Remove-Item -LiteralPath $stage -Recurse -Force
    }
}

