# Windows PowerShell 5.1 launcher probes
$ErrorActionPreference = 'Stop'
$root = Join-Path ([IO.Path]::GetTempPath()) ("KeepGoing test " + [guid]::NewGuid())
New-Item -ItemType Directory -Path $root | Out-Null
$oldPath = $env:Path
try {
    Copy-Item "$PSScriptRoot\..\Start*.cmd" $root
    $exe = Join-Path $root 'KeepGoingDesktop.exe'
    Add-Type -OutputAssembly $exe -OutputType ConsoleApplication -TypeDefinition @"
using System;
using System.IO;
class Probe {
    static void Main(string[] args) {
        File.WriteAllText("args.txt", Path.GetFileName(System.Reflection.Assembly.GetExecutingAssembly().Location) + "|" + String.Join(" ",args));
    }
}
"@
    Copy-Item $exe (Join-Path $root 'python.exe')
    $env:Path = "$root;$env:SystemRoot\System32"
    $result = Join-Path $root 'args.txt'
    foreach ($binary in $true,$false) {
        if (!$binary) { Remove-Item -LiteralPath $exe }
        foreach ($suffix in '', '-ZH', '-EN') {
            $flag = if ($suffix) { '-' + $suffix.ToLowerInvariant() } else { '' }
            $expected = if ($binary) { "KeepGoingDesktop.exe|$flag" } else { "python.exe|-X utf8 desktop.py $flag".TrimEnd() }
            & (Join-Path $root "Start$suffix.cmd")
            for ($i=0; $i -lt 100 -and !(Test-Path $result); $i++) { Start-Sleep -Milliseconds 50 }
            $actual = [IO.File]::ReadAllText($result)
            if ($actual -ne $expected) { throw "Expected $expected, got $actual" }
            Write-Output "PASS $actual"
            Remove-Item -LiteralPath $result
        }
    }
} finally {
    $env:Path = $oldPath
    if ((Resolve-Path $root).Path -eq $root -and !(Get-Item $root).LinkType) { Remove-Item -LiteralPath $root -Force -Recurse }
}
