# =============================================================================
#  J.A.R.V.I.S - installation serveur Windows en une commande (PowerShell) :
#
#    irm https://raw.githubusercontent.com/jsprpg/J.A.R.V.I.S/main/install.ps1 | iex
#
#  ou depuis un clone :   powershell -ExecutionPolicy Bypass -File install.ps1
#
#  Variables d'environnement facultatives (installation sans questions) :
#    JARVIS_MODEL, JARVIS_PORT, JARVIS_PASSWORD, JARVIS_PANEL (on/off),
#    JARVIS_VOICE (on/off), JARVIS_WHISPER, JARVIS_OLLAMA_URL, JARVIS_YES=1,
#    JARVIS_BROWSER (off = sans navigateur pilote par l'IA)
# =============================================================================
$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"

$RepoZip    = if ($env:JARVIS_REPO_ZIP) { $env:JARVIS_REPO_ZIP } else { "https://github.com/jsprpg/J.A.R.V.I.S/archive/refs/heads/main.zip" }
$RepoApi    = "https://api.github.com/repos/jsprpg/J.A.R.V.I.S/commits/main"   # version installee (mises a jour)
$Root       = Join-Path $env:LOCALAPPDATA "Jarvis"
$AppDir     = Join-Path $Root "app"
$DataDir    = Join-Path $Root "data"
$VenvDir    = Join-Path $Root "venv"
$AssumeYes  = $env:JARVIS_YES -eq "1"

function Say($m)  { Write-Host "> $m" -ForegroundColor Cyan }
function Ok($m)   { Write-Host "OK $m" -ForegroundColor Green }
function Warn($m) { Write-Host "!  $m" -ForegroundColor Yellow }
function Fail($m) { Write-Host "X  $m" -ForegroundColor Red; throw $m }
function Ask($q, $def) {
    if ($AssumeYes) { return "$def" }
    $r = Read-Host "? $q [$def]"
    if ([string]::IsNullOrWhiteSpace($r)) { return "$def" } else { return $r.Trim() }
}
function Invoke-Py([string[]]$exe, [string[]]$arguments) {
    if ($exe.Count -gt 1) { & $exe[0] $exe[1..($exe.Count - 1)] @arguments } else { & $exe[0] @arguments }
}

function Install-Jarvis {
    Write-Host ""
    Write-Host "   J . A . R . V . I . S" -ForegroundColor Cyan
    Write-Host "   Assistant IA local - installation serveur Windows" -ForegroundColor DarkCyan
    Write-Host ""

    $ramGB = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
    $gpu = (Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name) -join ", "
    # Carte utilisable par Ollama : NVIDIA ou Radeon dediee. Les puces integrees (Intel, Radeon Graphics) ne comptent pas.
    $hasGpu = $gpu -match "NVIDIA|Radeon (RX|PRO|VII)|Instinct"
    if ($env:JARVIS_PROFILE -eq "cpu") { $hasGpu = $false } elseif ($env:JARVIS_PROFILE -eq "gpu") { $hasGpu = $true }
    Ok ("Machine : $ramGB Go RAM - GPU : $gpu" + $(if ($hasGpu) { "" } else { " (aucun utilisable : modeles optimises CPU)" }))

    # --- Python -------------------------------------------------------------------------
    $python = $null
    foreach ($cand in @(@("py", "-3.12"), @("py", "-3.11"), @("py", "-3"), @("python"))) {
        try {
            $v = Invoke-Py $cand @("-c", "import sys; print('%d.%d' % sys.version_info[:2])") 2>$null
            if ($LASTEXITCODE -eq 0 -and $v -and [version]$v -ge [version]"3.10") { $python = $cand; break }
        } catch {}
    }
    if (-not $python) {
        Say "Installation de Python 3.12 (winget)..."
        winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements | Out-Null
        $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
        $python = @("py", "-3.12")
        Invoke-Py $python @("--version") 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) { Fail "Python introuvable : installez Python 3.12 depuis python.org puis relancez." }
    }
    Ok ("Python : " + (Invoke-Py $python @("--version")))

    # --- Code -------------------------------------------------------------------------------
    New-Item -ItemType Directory -Force $Root, $DataDir | Out-Null
    $here = $PSScriptRoot
    if ($here -and (Test-Path (Join-Path $here "server\jarvis_server\main.py"))) {
        Say "Copie des fichiers depuis $here..."
        if (Test-Path $AppDir) { Remove-Item $AppDir -Recurse -Force }
        New-Item -ItemType Directory -Force $AppDir | Out-Null
        Copy-Item (Join-Path $here "server") $AppDir -Recurse -Force
        Copy-Item (Join-Path $here "install.ps1") $AppDir -Force
        Get-ChildItem (Join-Path $AppDir "server") -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
        if (Test-Path (Join-Path $AppDir "server\data")) { Remove-Item (Join-Path $AppDir "server\data") -Recurse -Force }
    } else {
        Say "Telechargement de Jarvis..."
        $zip = Join-Path $env:TEMP "jarvis.zip"
        $tmp = Join-Path $env:TEMP "jarvis-src"
        Invoke-WebRequest $RepoZip -OutFile $zip -UseBasicParsing
        if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
        Expand-Archive $zip $tmp -Force
        $src = Get-ChildItem $tmp -Directory | Select-Object -First 1
        if (Test-Path $AppDir) { Remove-Item $AppDir -Recurse -Force }
        Move-Item $src.FullName $AppDir
    }
    # Version installee : permet au bouton "Mettre a jour" du panel de savoir s'il y a du nouveau
    $commit = ""
    if ($here -and (Test-Path (Join-Path $here ".git")) -and (Get-Command git -ErrorAction SilentlyContinue)) {
        $commit = (& git -C $here rev-parse HEAD 2>$null)
    } else {
        try { $commit = (Invoke-RestMethod $RepoApi -Headers @{ "User-Agent" = "Jarvis-Installer" } -TimeoutSec 15).sha } catch { }
    }
    if ($commit) { Set-Content -Encoding ASCII (Join-Path $AppDir "COMMIT") $commit.Trim() }
    Ok "Code installe dans $AppDir"

    # --- Ollama ---------------------------------------------------------------------------
    $ollamaUrl = if ($env:JARVIS_OLLAMA_URL) { $env:JARVIS_OLLAMA_URL } else { "http://127.0.0.1:11434" }
    $ollamaExe = (Get-Command ollama -ErrorAction SilentlyContinue).Source
    if (-not $ollamaExe) { $ollamaExe = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe" }
    if (-not $env:JARVIS_OLLAMA_URL) {
        if (-not (Test-Path $ollamaExe)) {
            Say "Installation d'Ollama (winget)..."
            winget install -e --id Ollama.Ollama --silent --accept-package-agreements --accept-source-agreements | Out-Null
        }
        $up = $false
        for ($i = 0; $i -lt 40; $i++) {
            try { Invoke-RestMethod "$ollamaUrl/api/version" -TimeoutSec 2 | Out-Null; $up = $true; break } catch {
                if ($i -eq 2 -and (Test-Path $ollamaExe)) { Start-Process $ollamaExe -ArgumentList "serve" -WindowStyle Hidden }
                Start-Sleep 1
            }
        }
        if (-not $up) { Fail "Ollama ne repond pas sur $ollamaUrl" }
    }
    Ok ("Ollama " + (Invoke-RestMethod "$ollamaUrl/api/version").version)

    # --- Choix ---------------------------------------------------------------------------------
    Write-Host ""
    Write-Host "--- Configuration ---" -ForegroundColor White
    $panel = $env:JARVIS_PANEL
    if (-not $panel) {
        Write-Host "  Interface :"
        Write-Host "    1) Panel web complet (tableau de bord, chat vocal, modeles, integrations, rapports) [recommande]"
        Write-Host "    2) API seule (sans site web)"
        $panel = if ((Ask "Votre choix" "1") -eq "2") { "off" } else { "on" }
    }

    $model = $env:JARVIS_MODEL
    if (-not $model) {
        if ($hasGpu) {
            $catalog = @(
                @("llama3.2:3b", 2.0, 4, "tres leger"), @("qwen2.5:7b", 4.7, 8, "excellent en francais + outils"),
                @("llama3.1:8b", 4.9, 8, "polyvalent"), @("mistral-nemo:12b", 7.1, 12, "Mistral, francais natif"),
                @("qwen2.5:14b", 9.0, 16, "plus intelligent"), @("mistral-small:24b", 14, 24, "tres bonne qualite, GPU"),
                @("gemma4:26b", 18.7, 24, "Gemma 4 26B A4B : voit les images, GPU 24 Go"),
                @("qwen2.5:32b", 20, 32, "haut de gamme"), @("llama3.3:70b", 43, 64, "qualite maximale"))
            $rec = 1; if ($ramGB -lt 7) { $rec = 0 }; if ($ramGB -ge 20) { $rec = 4 }; if ($ramGB -ge 40) { $rec = 6 }
            $title = "Modele d'IA (RAM detectee : $ramGB Go)"
        } else {
            # Sans carte graphique : la vitesse depend des parametres ACTIFS ; les modeles MoE restent rapides sur CPU
            $catalog = @(
                @("granite4:micro-h", 1.9, 4, "tres rapide, petites machines"), @("qwen3:4b", 2.5, 6, "tres bon en francais pour sa taille"),
                @("granite4:tiny-h", 4.2, 8, "MoE 1 Md actif sur 7 : tres rapide"), @("ministral-3:8b", 6.0, 10, "Mistral, francais natif (plus lent)"),
                @("gpt-oss:20b", 13.8, 20, "MoE 3,6 Md actifs sur 21 : raisonnement"), @("gemma4:26b", 18.7, 28, "Gemma 4 MoE ~4 Md actifs : voit les images"),
                @("qwen3:30b", 18.6, 28, "MoE 3 Md actifs sur 30 : le plus rapide (texte)"),
                @("qwen3-next:80b", 50.4, 64, "MoE 3 Md actifs sur 80 : grande qualite"), @("gpt-oss:120b", 65.4, 96, "MoE 5,1 Md actifs sur 117"))
            $rec = 0
            foreach ($pair in @(@(6, 1), @(8, 2), @(20, 4), @(28, 5), @(64, 7), @(96, 8))) { if ($ramGB -ge $pair[0]) { $rec = $pair[1] } }
            $title = "Modele d'IA optimise CPU (pas de carte graphique utilisable) - RAM : $ramGB Go"
        }
        $installed = @()
        try { $installed = @((Invoke-RestMethod "$ollamaUrl/api/tags").models.name) } catch {}
        Write-Host ""
        Write-Host "  $title :"
        for ($i = 0; $i -lt $catalog.Count; $i++) {
            $c = $catalog[$i]
            $star = if ($i -eq $rec) { "*" } else { " " }
            $inst = if ($installed -contains $c[0]) { " (deja installe)" } else { "" }
            Write-Host ("   {0}{1}) {2,-18} {3,5} Go  {4}{5}" -f $star, ($i + 1), $c[0], $c[1], $c[3], $inst)
        }
        if ($installed.Count) { Write-Host "     i) Un modele deja installe : $($installed -join ', ')" }
        Write-Host "     Ou tapez directement un nom de modele Ollama (ex. gemma4:26b)"
        $choice = Ask "Numero ou nom du modele" ($rec + 1)
        if ($choice -match '^[1-9]$' -and [int]$choice -le $catalog.Count) { $model = $catalog[[int]$choice - 1][0] }
        elseif ($choice -eq "i" -and $installed.Count) { $model = Ask "Nom du modele installe" $installed[0] }
        else { $model = $choice }
    }

    $port = if ($env:JARVIS_PORT) { $env:JARVIS_PORT } else { Ask "Port du serveur Jarvis" "8765" }
    $voice = $env:JARVIS_VOICE
    if (-not $voice) { $voice = if ((Ask "Installer la voix serveur Whisper + Piper (~1 Go) ? (o/n)" "o") -match '^[nN]') { "off" } else { "on" } }
    $whisper = $env:JARVIS_WHISPER
    if ($voice -eq "on" -and -not $whisper) {
        $def = if ($gpu -match "NVIDIA") { "large-v3-turbo" } else { "small" }
        $whisper = Ask "Modele Whisper (tiny/base/small/medium/large-v3-turbo)" $def
    }
    $password = $env:JARVIS_PASSWORD
    $generated = $false
    if (-not $password) {
        if ($AssumeYes) {
            $password = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 14 | ForEach-Object { [char]$_ }); $generated = $true
        } else {
            while ($true) {
                $p1 = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR((Read-Host "? Mot de passe du panel (6 car. min.)" -AsSecureString)))
                $p2 = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR((Read-Host "? Confirmez" -AsSecureString)))
                if ($p1.Length -ge 6 -and $p1 -eq $p2) { $password = $p1; break }
                Warn "Mots de passe differents ou trop courts."
            }
        }
    }

    # --- Environnement Python ----------------------------------------------------------------
    Say "Creation de l'environnement Python..."
    if (-not (Test-Path $VenvDir)) { Invoke-Py $python @("-m", "venv", $VenvDir) }
    $py = Join-Path $VenvDir "Scripts\python.exe"
    $pyw = Join-Path $VenvDir "Scripts\pythonw.exe"
    & $py -m pip install --quiet --disable-pip-version-check -r (Join-Path $AppDir "server\requirements.txt")
    if ($LASTEXITCODE -ne 0) { Fail "Installation des dependances impossible" }
    if ($voice -eq "on") {
        Say "Installation de la voix (Whisper + Piper), patience..."
        & $py -m pip install --quiet --disable-pip-version-check -r (Join-Path $AppDir "server\requirements-voice.txt")
        if ($LASTEXITCODE -ne 0) { Warn "Voix incomplete : Jarvis fonctionnera en texte." }
    }
    if ($env:JARVIS_BROWSER -ne "off") {
        Say "Navigateur pilote par l'IA (Playwright + Chromium, ~150 Mo)..."
        & $py -m pip install --quiet --disable-pip-version-check -r (Join-Path $AppDir "server\requirements-browser.txt")
        if ($LASTEXITCODE -eq 0) { & $py -m playwright install chromium --only-shell }
        if ($LASTEXITCODE -ne 0) { Warn "Navigateur non installe : Jarvis utilisera read_url pour lire les pages." }
    }
    Ok "Environnement pret"

    # --- Modele -------------------------------------------------------------------------------------
    Say "Telechargement du modele $model (peut etre long)..."
    if ((Test-Path $ollamaExe) -and -not $env:JARVIS_OLLAMA_URL) { & $ollamaExe pull $model }
    else { Invoke-RestMethod "$ollamaUrl/api/pull" -Method Post -Body (@{ model = $model; stream = $false } | ConvertTo-Json) -TimeoutSec 7200 | Out-Null }
    Ok "Modele $model pret"
    Say "Modele de recherche dans les fichiers (nomic-embed-text, 270 Mo)..."
    try { Invoke-RestMethod "$ollamaUrl/api/pull" -Method Post -Body (@{ model = "nomic-embed-text"; stream = $false } | ConvertTo-Json) -TimeoutSec 3600 | Out-Null }
    catch { Warn "nomic-embed-text non installe : recherche dans les fichiers par mots-cles." }

    # --- Configuration --------------------------------------------------------------------------------
    $env:JARVIS_DATA = $DataDir
    $stt = if ($voice -eq "on") { $whisper } else { "off" }
    $tts = if ($voice -eq "on") { "on" } else { "off" }
    Push-Location (Join-Path $AppDir "server")
    $cpuArgs = @()
    if (-not $hasGpu) {
        # sur CPU, la reflexion des modeles "thinking" multiplie le temps de reponse ; on garde le modele charge 1 h
        $cpuArgs = @("--think", $(if ($model -like "gpt-oss*") { "low" } else { "off" }), "--keep-alive", "1h")
        Say "Serveur sans GPU : reflexion $($cpuArgs[1]), modele garde en memoire 1 h"
    }
    $out = & $py -m jarvis_server setup --model $model --port $port --panel $panel --ollama-url $ollamaUrl --stt $stt --tts $tts --password $password --create-token "PC" @cpuArgs
    Pop-Location
    $token = (($out | Select-String "^JETON_CLIENT=(.+)$").Matches | Select-Object -First 1).Groups[1].Value
    Ok "Configuration enregistree dans $DataDir"

    # --- Demarrage automatique ------------------------------------------------------------------------
    $launcher = Join-Path $Root "jarvis-server.cmd"
    @"
@echo off
set JARVIS_DATA=$DataDir
cd /d "$AppDir\server"
"$py" -m jarvis_server %*
"@ | Set-Content -Encoding ASCII $launcher

    $startup = [Environment]::GetFolderPath("Startup")
    $ws = New-Object -ComObject WScript.Shell
    $lnk = $ws.CreateShortcut((Join-Path $startup "Jarvis Server.lnk"))
    $lnk.TargetPath = $pyw
    $lnk.Arguments = "-m jarvis_server run"
    $lnk.WorkingDirectory = Join-Path $AppDir "server"
    $lnk.WindowStyle = 7
    $lnk.Save()
    [Environment]::SetEnvironmentVariable("JARVIS_DATA", $DataDir, "User")

    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object { $_.CommandLine -match "jarvis_server" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    Start-Process $pyw -ArgumentList "-m jarvis_server run" -WorkingDirectory (Join-Path $AppDir "server") -WindowStyle Hidden

    $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if ($isAdmin) {
        New-NetFirewallRule -DisplayName "Jarvis Server" -Direction Inbound -Protocol TCP -LocalPort $port -Action Allow -ErrorAction SilentlyContinue | Out-Null
        Ok "Port $port ouvert dans le pare-feu"
    } else {
        Warn "Pour acceder a Jarvis depuis un autre appareil, autorisez le port $port dans le pare-feu Windows (ou relancez en administrateur)."
    }

    $ok = $false
    for ($i = 0; $i -lt 40; $i++) { try { Invoke-RestMethod "http://127.0.0.1:$port/api/health" -TimeoutSec 2 | Out-Null; $ok = $true; break } catch { Start-Sleep 1 } }
    if (-not $ok) { Fail "Le serveur ne demarre pas. Lancez '$launcher run' pour voir l'erreur." }

    $ip = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -notmatch '^(127\.|169\.254)' } | Select-Object -First 1).IPAddress
    if (-not $ip) { $ip = "localhost" }
    Write-Host ""
    Write-Host "=== J.A.R.V.I.S est en ligne ===" -ForegroundColor Green
    if ($panel -eq "on") { Write-Host "  Panel web    : http://${ip}:$port" } else { Write-Host "  API          : http://${ip}:$port/api/docs" }
    if ($generated) { Write-Host "  Mot de passe : $password" }
    Write-Host "  Modele       : $model"
    Write-Host ""
    Write-Host "  Client PC (Jarvis.exe) :"
    Write-Host "    Adresse    : http://${ip}:$port"
    Write-Host "    Jeton      : $token" -ForegroundColor White
    Write-Host ""
    Write-Host "  Demarrage automatique a l'ouverture de session : active"
    Write-Host "  Outils : $launcher [run|token NOM|passwd|status]"
    Write-Host ""
    if ($panel -eq "on") { Start-Process "http://127.0.0.1:$port" }
}

Install-Jarvis
