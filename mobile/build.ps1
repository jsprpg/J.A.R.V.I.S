# Compile l'application Android de Jarvis (APK signée) et la range dans server/jarvis_server/mobile/,
# d'où chaque serveur la propose au téléchargement (page Appli mobile du panel).
#
#   mobile\build.ps1            compile
#   mobile\build.ps1 -Install   compile puis installe sur le téléphone branché en USB (débogage USB activé)
#
# Prérequis : Node.js, JDK 21, SDK Android (plateforme 35). La version vient de mobile/package.json.
param([switch]$Install)
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = Split-Path -Parent $here
Set-Location $here

function Find-Jdk21 {
    $cands = @()
    if ($env:JAVA_HOME) { $cands += $env:JAVA_HOME }
    foreach ($base in @("$env:ProgramFiles\Eclipse Adoptium", "$env:ProgramFiles\Java", "$env:ProgramFiles\Microsoft",
                        "$env:ProgramFiles\Android\Android Studio")) {
        if (Test-Path $base) { $cands += (Get-ChildItem $base -Directory | Where-Object { $_.Name -match 'jdk-?21|jbr' }).FullName }
    }
    foreach ($c in $cands) {
        if ($c -and (Test-Path "$c\bin\java.exe")) {
            $v = (cmd /c "`"$c\bin\java.exe`" -version 2>&1" | Out-String)     # java écrit sa version sur stderr
            if ($v -match 'version "2[1-9]') { return $c }
        }
    }
    throw "JDK 21 introuvable : installez Temurin 21 (https://adoptium.net) ou définissez JAVA_HOME."
}

$env:JAVA_HOME = Find-Jdk21
$sdk = @($env:ANDROID_HOME, $env:ANDROID_SDK_ROOT, "$env:LOCALAPPDATA\Android\Sdk") | Where-Object { $_ -and (Test-Path "$_\platforms") } | Select-Object -First 1
if (-not $sdk) { throw "SDK Android introuvable : installez Android Studio ou définissez ANDROID_HOME." }
$env:ANDROID_HOME = $sdk
[IO.File]::WriteAllText("$here\android\local.properties", "sdk.dir=" + ($sdk -replace '\\', '/') + "`n")
Write-Host "JDK : $env:JAVA_HOME"
Write-Host "SDK : $sdk"

# ---- version (package.json) -> code entier croissant
$pkg = Get-Content "$here\package.json" -Raw | ConvertFrom-Json
$ver = $pkg.version
$p = $ver.Split('.') | ForEach-Object { [int]$_ }
$code = $p[0] * 10000 + $p[1] * 100 + $p[2]
[IO.File]::WriteAllText("$here\www\version.js", "window.JARVIS_APP = { version: `"$ver`", code: $code };`n")
Copy-Item "$repo\server\jarvis_server\web\orb.js" "$here\www\orb.js" -Force      # la même boule que le panel
Write-Host "Version $ver (code $code)"

# ---- dépendances et copie de l'interface dans le projet Android
if (-not (Test-Path "$here\node_modules\@capacitor\android")) { npm ci --no-fund --no-audit; if ($LASTEXITCODE) { throw "npm ci a échoué" } }
npx cap sync android
if ($LASTEXITCODE) { throw "cap sync a échoué" }

# ---- clé de signature : créée une fois, gardée HORS du dépôt (à sauvegarder : sans elle, plus de mise à jour possible)
# dossier de la clé : JARVIS_ANDROID_KEY_DIR si défini (tests, autre emplacement), sinon %USERPROFILE%\.jarvis\android
$ksDir = if ($env:JARVIS_ANDROID_KEY_DIR) { $env:JARVIS_ANDROID_KEY_DIR } else { Join-Path $env:USERPROFILE ".jarvis\android" }
$ks = Join-Path $ksDir "jarvis-release.jks"
$props = Join-Path $ksDir "keystore.properties"
if (-not (Test-Path $ks)) {
    New-Item -ItemType Directory -Force $ksDir | Out-Null
    $bytes = New-Object byte[] 24
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $pw = [Convert]::ToBase64String($bytes) -replace '[+/=]', 'x'
    & "$env:JAVA_HOME\bin\keytool.exe" -genkeypair -keystore $ks -alias jarvis -keyalg RSA -keysize 4096 -validity 36500 `
        -storepass $pw -keypass $pw -dname "CN=Jarvis, O=J.A.R.V.I.S" -storetype PKCS12 | Out-Null
    if ($LASTEXITCODE) { throw "Création de la clé de signature impossible" }
    [IO.File]::WriteAllText($props, "storePassword=$pw`nkeyAlias=jarvis`n")
    Write-Host "Nouvelle clé de signature : $ks  (SAUVEGARDEZ ce dossier)" -ForegroundColor Yellow
}
# rappel tant que la clé n'a pas été sauvegardée (repère écrit par backup-key.ps1), ou si elle a changé depuis
$mark = Join-Path $ksDir "sauvegarde.json"
$saved = $null
if (Test-Path $mark) { try { $saved = Get-Content $mark -Raw | ConvertFrom-Json } catch { $saved = $null } }
if (-not $saved -or $saved.sha256 -ne (Get-FileHash $ks -Algorithm SHA256).Hash.ToLower()) {
    Write-Host ""
    Write-Host "ATTENTION : la clé de signature ($ksDir) n'est pas sauvegardée." -ForegroundColor Yellow
    Write-Host "Si elle est perdue, l'appli installée sur les téléphones ne pourra plus être mise à jour." -ForegroundColor Yellow
    Write-Host "Sauvegardez-la : mobile\backup-key.ps1 -Destination <clé USB ou disque externe>" -ForegroundColor Yellow
    Write-Host ""
} else {
    Write-Host "Clé de signature sauvegardée le $($saved.date)"
}
$kv = @{}
Get-Content $props | ForEach-Object { if ($_ -match '^(\w+)=(.*)$') { $kv[$Matches[1]] = $Matches[2] } }
# transmis à Gradle par l'environnement (jamais sur la ligne de commande)
$env:ORG_GRADLE_PROJECT_jarvisStoreFile = $ks
$env:ORG_GRADLE_PROJECT_jarvisStorePassword = $kv.storePassword
$env:ORG_GRADLE_PROJECT_jarvisKeyPassword = $kv.storePassword
$env:ORG_GRADLE_PROJECT_jarvisKeyAlias = $kv.keyAlias
$env:ORG_GRADLE_PROJECT_jarvisVersionCode = "$code"
$env:ORG_GRADLE_PROJECT_jarvisVersionName = $ver

# ---- compilation
Push-Location "$here\android"
try {
    .\gradlew.bat assembleRelease --console=plain --no-daemon
    if ($LASTEXITCODE) { throw "La compilation Gradle a échoué" }
} finally { Pop-Location }
$apk = "$here\android\app\build\outputs\apk\release\app-release.apk"
if (-not (Test-Path $apk)) { throw "APK introuvable : $apk" }

$bt = Get-ChildItem "$sdk\build-tools" -Directory | Sort-Object { [version]($_.Name -replace '[^\d.]', '') } | Select-Object -Last 1
& "$($bt.FullName)\apksigner.bat" verify $apk
if ($LASTEXITCODE) { throw "Signature de l'APK invalide" }

# ---- dépôt dans le serveur (livré avec ses mises à jour) + fiche de version
$dest = "$repo\server\jarvis_server\mobile"
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item $apk "$dest\Jarvis.apk" -Force
$sha = (Get-FileHash "$dest\Jarvis.apk" -Algorithm SHA256).Hash.ToLower()
$info = [ordered]@{ version = $ver; code = $code; sha256 = $sha; size = (Get-Item "$dest\Jarvis.apk").Length;
                    built = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss") }
[IO.File]::WriteAllText("$dest\Jarvis.apk.json", ($info | ConvertTo-Json))
Write-Host ("APK prête : $dest\Jarvis.apk ({0:N1} Mo)" -f ($info.size / 1MB)) -ForegroundColor Green

if ($Install) {
    $adb = "$sdk\platform-tools\adb.exe"
    & $adb install -r "$dest\Jarvis.apk"
}
