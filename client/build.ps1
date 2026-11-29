# Compile le client PC en un seul exécutable : client\dist\Jarvis.exe
#   powershell -ExecutionPolicy Bypass -File client\build.ps1
param(
    [string]$Python = "python",
    [switch]$Publish   # copie aussi Jarvis.exe dans server\data\downloads (bouton de téléchargement du panel)
)
$ErrorActionPreference = "Continue"   # les erreurs des commandes natives sont vérifiées via $LASTEXITCODE
Set-Location $PSScriptRoot

Write-Host "==> Environnement de build" -ForegroundColor Cyan
if (-not (Test-Path .venv)) { & $Python -m venv .venv }
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $py -m pip install --quiet --disable-pip-version-check -r requirements.txt pyinstaller pillow
if ($LASTEXITCODE -ne 0) { throw "Installation des dépendances impossible" }

Write-Host "==> Modèles « Hey Jarvis » (openWakeWord)" -ForegroundColor Cyan
& $py -c "import openwakeword.utils as u; u.download_models(['hey_jarvis'], target_directory='models')"
if ($LASTEXITCODE -ne 0) { throw "Téléchargement des modèles impossible" }
Remove-Item models\*.tflite -ErrorAction SilentlyContinue

Write-Host "==> Ressources" -ForegroundColor Cyan
Copy-Item ..\server\jarvis_server\web\orb.js jarvis_client\ui\orb.js -Force
& $py tools\make_icon.py assets\jarvis.ico
if ($LASTEXITCODE -ne 0) { throw "Génération de l'icône impossible" }

# Version gravée dans l'exe : le logiciel compare avec celle du serveur pour proposer sa mise à jour
$version = (& $py -c "import jarvis_client; print(jarvis_client.__version__)").Trim()
$commit = ""
if (Get-Command git -ErrorAction SilentlyContinue) { $commit = (& git rev-parse HEAD 2>$null) }
if (-not $commit) { $commit = "local" }
$built = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss")
@"
# Généré par build.ps1 : ne pas modifier
VERSION = "$version"
COMMIT = "$($commit.Trim())"
BUILT = "$built"
"@ | Set-Content -Encoding UTF8 jarvis_client\_build.py
Write-Host "==> Version $version ($($commit.Substring(0, [Math]::Min(7, $commit.Length)))) du $built" -ForegroundColor Cyan

Write-Host "==> PyInstaller" -ForegroundColor Cyan
& $py -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name Jarvis `
    --icon assets\jarvis.ico `
    --add-data "jarvis_client\ui;jarvis_client\ui" `
    --add-data "jarvis_client\blender;jarvis_client\blender" `
    --add-data "models;models" `
    --hidden-import comtypes.client `
    --collect-submodules webview `
    --exclude-module tkinter --exclude-module matplotlib --exclude-module tflite_runtime `
    run_jarvis.py
if ($LASTEXITCODE -ne 0) { throw "Échec de PyInstaller" }

$exe = Join-Path $PSScriptRoot "dist\Jarvis.exe"
Write-Host ("==> OK : {0} ({1:N1} Mo)" -f $exe, ((Get-Item $exe).Length / 1MB)) -ForegroundColor Green

# Fiche de version (lue par le serveur et par les logiciels PC pour leurs mises à jour)
$meta = [ordered]@{
    version = $version
    commit  = $commit.Trim()
    built   = $built
    sha256  = (Get-FileHash $exe -Algorithm SHA256).Hash.ToLower()
    size    = (Get-Item $exe).Length
}
[System.IO.File]::WriteAllText((Join-Path $PSScriptRoot "dist\Jarvis.exe.json"), ($meta | ConvertTo-Json),
    (New-Object System.Text.UTF8Encoding $false))     # UTF-8 sans BOM (lisible par Python)

if ($Publish) {
    $dl = Join-Path $PSScriptRoot "..\server\data\downloads"
    New-Item -ItemType Directory -Force $dl | Out-Null
    Copy-Item $exe $dl -Force
    Copy-Item (Join-Path $PSScriptRoot "dist\Jarvis.exe.json") $dl -Force
    Write-Host "==> Copié dans $dl (téléchargeable depuis le panel)" -ForegroundColor Green
}
