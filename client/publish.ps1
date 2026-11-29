# Publie une nouvelle version du logiciel PC (Jarvis.exe) en « release » GitHub.
# Les serveurs Jarvis la récupèrent avec le bouton « Mettre à jour » du panel, puis chaque logiciel PC connecté
# propose sa propre mise à jour en un clic.
#
#   powershell -ExecutionPolicy Bypass -File client\publish.ps1
#
# Prérequis (une seule fois) : GitHub CLI   →   winget install GitHub.cli   puis   gh auth login
param(
    [string]$Notes = ""      # texte de la release (défaut : liste des commits depuis la release précédente)
)
$ErrorActionPreference = "Continue"   # commandes natives (git, gh) vérifiées via $LASTEXITCODE
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

function Fail($m) { Write-Host "X  $m" -ForegroundColor Red; exit 1 }

# 1. Outils
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Fail "git est introuvable." }
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    Fail "GitHub CLI est introuvable : installez-le (winget install GitHub.cli), puis connectez-vous (gh auth login)."
}
& gh auth status 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) { Fail "Vous n'êtes pas connecté à GitHub : lancez « gh auth login »." }

# 2. Le code publié doit correspondre exactement à ce qui est sur GitHub
if (& git status --porcelain --untracked-files=no) { Fail "Des modifications ne sont pas enregistrées : faites git commit d'abord." }
$branch = (& git rev-parse --abbrev-ref HEAD).Trim()
& git fetch -q origin $branch
$ahead = [int](& git rev-list --count "origin/$branch..HEAD")
if ($ahead -gt 0) { Fail "$ahead commit(s) pas encore envoyé(s) sur GitHub : faites git push d'abord." }
$commit = (& git rev-parse HEAD).Trim()

# 3. Compilation (grave la version et le commit dans l'exe, produit Jarvis.exe.json)
& (Join-Path $PSScriptRoot "build.ps1")
if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne $null) { Fail "Échec de la compilation." }
$exe = Join-Path $PSScriptRoot "dist\Jarvis.exe"
$json = Join-Path $PSScriptRoot "dist\Jarvis.exe.json"
$meta = Get-Content $json -Raw | ConvertFrom-Json
if ($meta.commit -ne $commit) { Fail "L'exe compilé ne correspond pas au commit $commit." }

# 4. Release GitHub
$short = $commit.Substring(0, 7)
$tag = "client-$($meta.version)-$short"
if (-not $Notes) {
    $prev = (& gh release list --limit 1 --json tagName --jq ".[0].tagName" 2>$null)
    $range = if ($prev) { "$prev..HEAD" } else { "-20" }
    $log = (& git log $range --pretty="- %s" 2>$null) -join "`n"
    $Notes = "Logiciel PC Jarvis $($meta.version) ($short).`n`n$log`n`nSHA-256 : $($meta.sha256)"
}
Write-Host "==> Publication de la release $tag" -ForegroundColor Cyan
& gh release create $tag $exe $json --target $commit --title "Jarvis.exe $($meta.version) ($short)" --notes $Notes
if ($LASTEXITCODE -ne 0) { Fail "Création de la release impossible." }
Write-Host "==> Publié. Dans le panel de chaque serveur : Mises à jour > Mettre à jour maintenant." -ForegroundColor Green
