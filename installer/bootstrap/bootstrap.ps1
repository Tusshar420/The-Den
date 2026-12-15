# Downloads the latest The Den from GitHub and installs it. Started by Setup-The-Den.exe.
# Choices come in as environment variables (see installer\windows\install.ps1); the folder is -InstallDir.
#   DEN_REPO  GitHub "owner/name" (default Tusshar420/The-Den)     DEN_REF  branch or tag (default main)
#   DEN_STATUS_FILE  progress lines are written here

param([string]$InstallDir = (Join-Path $env:LOCALAPPDATA 'TheDen\app'))

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Repo = if ($env:DEN_REPO) { $env:DEN_REPO } else { 'Tusshar420/The-Den' }
$Ref = if ($env:DEN_REF) { $env:DEN_REF } else { 'main' }
$env:DEN_INSTALL_YES = '1'
function Report([string]$Line) { if ($env:DEN_STATUS_FILE) { try { [System.IO.File]::AppendAllText($env:DEN_STATUS_FILE, $Line + "`r`n") } catch { } } }
function Die([string]$Text) { Write-Host "  The install stopped: $Text" -ForegroundColor Red; Report "ERROR: $Text"; exit 1 }

try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch { }
$work = Join-Path ([IO.Path]::GetTempPath()) ('theden-' + [Guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Force -Path $work | Out-Null
try {
    Report 'STEP 0/7: Downloading the latest The Den from GitHub'
    Write-Host "Downloading the latest The Den from GitHub ($Repo, $Ref)..."
    $url = if ($Ref -match '^v\d') { "https://github.com/$Repo/archive/refs/tags/$Ref.zip" } else { "https://github.com/$Repo/archive/refs/heads/$Ref.zip" }
    $zip = Join-Path $work 'den.zip'
    $ok = $false
    for ($i = 0; $i -lt 3 -and -not $ok; $i++) {
        try { Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $zip -TimeoutSec 300; $ok = $true } catch { Start-Sleep -Seconds 3 }
    }
    if (-not $ok) { Die "I couldn't download The Den from GitHub. Please check your internet connection and try again." }
    try { Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $work 'src') -Force } catch { Die 'The download was damaged. Please try again.' }
    $src = Get-ChildItem -LiteralPath (Join-Path $work 'src') -Directory | Select-Object -First 1
    if (-not $src -or -not (Test-Path (Join-Path $src.FullName 'main.py'))) { Die "The download doesn't look like The Den." }

    $prune = Join-Path $src.FullName 'installer\bootstrap\prune.txt'
    if (Test-Path $prune) {
        foreach ($line in [IO.File]::ReadAllLines($prune)) {
            $t = $line.Trim()
            if (-not $t -or $t.StartsWith('#') -or $t.Contains('..') -or $t.StartsWith('/')) { continue }
            $target = Join-Path $src.FullName ($t.TrimEnd('/') -replace '/', '\')
            Remove-Item -LiteralPath $target -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
    $inst = Join-Path $src.FullName 'installer\windows\install.ps1'
    if (-not (Test-Path $inst)) { Die 'This download has no installer inside.' }
    $ver = Join-Path $src.FullName 'VERSION'
    if (Test-Path $ver) { Write-Host ("Got version " + (Get-Content $ver -Raw).Trim() + '.') }

    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $inst -InstallDir $InstallDir -NoOpen
    exit $LASTEXITCODE
} finally {
    Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
}
