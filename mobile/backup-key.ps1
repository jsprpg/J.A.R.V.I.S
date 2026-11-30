# Sauvegarde la clé de signature de l'appli Android (dossier %USERPROFILE%\.jarvis\android) dans une archive datée.
# Sans cette clé, impossible de publier une mise à jour de l'appli déjà installée sur les téléphones : il faudrait
# la désinstaller (et perdre ses réglages) puis installer une appli signée avec une nouvelle clé.
#
#   mobile\backup-key.ps1 -Destination E:\Sauvegardes         clé USB, disque externe, dossier synchronisé chiffré…
#   mobile\backup-key.ps1 -Destination D:\x -KeyDir C:\cle      autre dossier de clé (sinon JARVIS_ANDROID_KEY_DIR,
#                                                               sinon %USERPROFILE%\.jarvis\android)
#
# La clé n'est ni déplacée ni modifiée : elle est seulement copiée. Un repère (sauvegarde.json) est écrit à côté
# d'elle pour que build.ps1 cesse d'avertir. Restauration : extraire l'archive dans %USERPROFILE%\.jarvis\android.
param(
    [Parameter(Mandatory = $true)][string]$Destination,
    [string]$KeyDir = ''
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

if (-not $KeyDir) { $KeyDir = $env:JARVIS_ANDROID_KEY_DIR }
if (-not $KeyDir) { $KeyDir = Join-Path $env:USERPROFILE ".jarvis\android" }
$KeyDir = [IO.Path]::GetFullPath($KeyDir)
$ks = Join-Path $KeyDir "jarvis-release.jks"
if (-not (Test-Path $ks -PathType Leaf)) {
    throw "Clé de signature introuvable : $ks (elle est créée par mobile\build.ps1 à la première compilation)."
}

$Destination = [IO.Path]::GetFullPath($Destination)
$sep = [IO.Path]::DirectorySeparatorChar
if (($Destination.TrimEnd($sep) + $sep).StartsWith($KeyDir.TrimEnd($sep) + $sep, [StringComparison]::OrdinalIgnoreCase)) {
    throw "La destination ne peut pas être dans le dossier de la clé : choisissez un autre disque ou dossier."
}
New-Item -ItemType Directory -Force $Destination | Out-Null

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$zip = Join-Path $Destination "jarvis-cle-android-$stamp.zip"
$tmp = "$zip.part"

# copie en lecture seule : chaque fichier du dossier de la clé (sauf le repère) est ajouté à l'archive
$files = Get-ChildItem $KeyDir -File -Recurse | Where-Object { $_.Name -ne 'sauvegarde.json' }
$archive = [IO.Compression.ZipFile]::Open($tmp, [IO.Compression.ZipArchiveMode]::Create)
try {
    foreach ($f in $files) {
        $rel = $f.FullName.Substring($KeyDir.TrimEnd($sep).Length + 1) -replace '\\', '/'
        [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, $f.FullName, "android/$rel") | Out-Null
    }
} finally { $archive.Dispose() }

# vérification : la clé relue dans l'archive est identique à l'originale
$hash = (Get-FileHash $ks -Algorithm SHA256).Hash.ToLower()
$check = [IO.Compression.ZipFile]::OpenRead($tmp)
try {
    $entry = $check.GetEntry("android/jarvis-release.jks")
    if (-not $entry) { throw "Vérification impossible : la clé manque dans l'archive." }
    $sha = [Security.Cryptography.SHA256]::Create()
    $s = $entry.Open()
    try { $inZip = (($sha.ComputeHash($s) | ForEach-Object { $_.ToString('x2') }) -join '') } finally { $s.Dispose() }
} finally { $check.Dispose() }
if ($inZip -ne $hash) { Remove-Item $tmp -Force; throw "Vérification échouée : l'archive ne contient pas une copie exacte de la clé." }
Move-Item $tmp $zip

# repère lu par build.ps1 (date, destination, empreinte de la clé sauvegardée)
$mark = [ordered]@{ date = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss"); archive = $zip; sha256 = $hash }
[IO.File]::WriteAllText((Join-Path $KeyDir "sauvegarde.json"), ($mark | ConvertTo-Json))

Write-Host "Clé sauvegardée : $zip ($($files.Count) fichiers, vérifiée)" -ForegroundColor Green
Write-Host "Cette archive contient la clé ET son mot de passe : gardez-la hors ligne ou chiffrée, ne la publiez jamais." -ForegroundColor Yellow
Write-Host "Gardez-en une copie à un autre endroit que ce PC (clé USB, disque externe)."
