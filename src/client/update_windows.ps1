param(
    [Parameter(Mandatory=$true)][string]$Install,
    [Parameter(Mandatory=$true)][string]$Download,
    [Parameter(Mandatory=$true)][int]$GamePid,
    [Parameter(Mandatory=$true)][string]$InstalledName
)
$ErrorActionPreference = 'Stop'
$exe = Join-Path $Install "bin/$InstalledName.exe"
$assets = Join-Path $Install "share/$InstalledName"
$lock = Join-Path $Install '.ironflare-update-lock'
$stage = Join-Path $Install ('.ironflare-update-' + [guid]::NewGuid())
$log = Join-Path $Download 'install.log'
$committed = $false
$backupExe = $false
$backupAssets = $false
$locked = $false
$staged = $false
$restoreOk = $true

try {
    $game = Get-Process -Id $GamePid -ErrorAction SilentlyContinue
    if ($game -and -not $game.WaitForExit(60000)) { throw 'Game did not exit' }
    if (-not (Test-Path -LiteralPath $exe -PathType Leaf) -or
        -not (Test-Path -LiteralPath $assets -PathType Container)) {
        throw 'Invalid installation directory'
    }
    New-Item -ItemType Directory -Path $lock | Out-Null
    $locked = $true
    New-Item -ItemType Directory -Path $stage | Out-Null
    $staged = $true

    $archive = Join-Path $Download 'ironflare-windows-x86_64.zip'
    $payload = Join-Path $Download 'payload'
    if (Test-Path -LiteralPath $archive -PathType Leaf) {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [System.IO.Compression.ZipFile]::ExtractToDirectory($archive, $stage)
        $payload = Join-Path $stage 'ironflare'
    }
    $newExe = Join-Path $payload 'bin/ironflare.exe'
    $newAssets = Join-Path $payload 'share/ironflare'
    if (-not (Test-Path -LiteralPath $newExe -PathType Leaf) -or
        -not (Test-Path -LiteralPath $newAssets -PathType Container)) {
        throw 'Invalid release package'
    }

    $oldExe = Join-Path $stage 'old.exe'
    $oldAssets = Join-Path $stage 'old-assets'
    Move-Item -LiteralPath $assets -Destination $oldAssets
    $backupAssets = $true
    Move-Item -LiteralPath $exe -Destination $oldExe
    $backupExe = $true
    Move-Item -LiteralPath $newAssets -Destination $assets
    Move-Item -LiteralPath $newExe -Destination $exe
    $committed = $true
} catch {
    $_ | Out-File -LiteralPath $log
    try {
        if ($backupExe) {
            if (Test-Path -LiteralPath $exe) { Move-Item -LiteralPath $exe -Destination (Join-Path $stage 'rejected.exe') }
            Move-Item -LiteralPath $oldExe -Destination $exe
        }
        if ($backupAssets) {
            if (Test-Path -LiteralPath $assets) { Move-Item -LiteralPath $assets -Destination (Join-Path $stage 'rejected-assets') }
            Move-Item -LiteralPath $oldAssets -Destination $assets
        }
    } catch {
        $restoreOk = $false
        $_ | Out-File -LiteralPath $log -Append
    }
} finally {
    if ($restoreOk) {
        if ($staged) { Remove-Item -LiteralPath $stage -Recurse }
        if ($locked) { Remove-Item -LiteralPath $lock }
        if ($locked) { Start-Process -FilePath $exe -WorkingDirectory $Install }
        if ($committed) { Remove-Item -LiteralPath $Download -Recurse }
    }
}
