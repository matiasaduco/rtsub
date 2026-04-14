# build.ps1 — Genera rtsub.exe en Windows
# Ejecutar desde PowerShell en la raiz del repositorio:
#   Set-ExecutionPolicy -Scope Process Bypass
#   .\build.ps1

$ErrorActionPreference = "Stop"

$projectRoot = $PSScriptRoot
$localBase   = Join-Path $env:LOCALAPPDATA "rtsub-build"
$venv        = Join-Path $localBase ".venv-win"
$dist        = Join-Path $localBase "dist"
$build       = Join-Path $localBase "build"
$pip         = Join-Path $venv "Scripts\pip.exe"
$py          = Join-Path $venv "Scripts\python.exe"
$pyi         = Join-Path $venv "Scripts\pyinstaller.exe"

New-Item -ItemType Directory -Force -Path $localBase | Out-Null

# ── Verificar Python ──────────────────────────────────────────────────────────
$pythonExe = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $pythonExe) {
    Write-Error "No se encontro 'python' en el PATH. Instala Python 3.11/3.12 desde python.org."
    exit 1
}
Write-Host "Python encontrado: $pythonExe"
python --version

# ── 1. Crear venv en disco local ──────────────────────────────────────────────
if (Test-Path $venv) {
    Write-Host "Venv ya existe en $venv"
} else {
    Write-Host "Creando venv en $venv ..."
    python -m venv $venv
}

# Si pip.exe no existe, intentar instalarlo con ensurepip
if (-not (Test-Path $pip)) {
    Write-Host "pip.exe no encontrado, ejecutando ensurepip..."
    & $py -m ensurepip --upgrade
}

# Verificacion final
if (-not (Test-Path $pip)) {
    Write-Host ""
    Write-Host "Contenido de Scripts:"
    Get-ChildItem (Join-Path $venv "Scripts") | Select-Object Name
    Write-Error "Aun no hay pip.exe. Revisa la instalacion de Python."
    exit 1
}

# Actualizar pip
& $py -m pip install --quiet --upgrade pip

# ── 2. Instalar PyTorch CPU ────────────────────────────────────────────────────
Write-Host "Instalando PyTorch CPU (puede tardar varios minutos)..."
& $pip install --quiet torch torchaudio --index-url https://download.pytorch.org/whl/cpu

# ── 3. Instalar dependencias del proyecto ─────────────────────────────────────
Write-Host "Instalando dependencias del proyecto..."
& $pip install --quiet -e $projectRoot

# ── 4. Instalar PyInstaller ───────────────────────────────────────────────────
Write-Host "Instalando PyInstaller..."
& $pip install --quiet pyinstaller

# ── 5. Limpiar builds anteriores ─────────────────────────────────────────────
if (Test-Path $dist)  { Remove-Item -Recurse -Force $dist }
if (Test-Path $build) { Remove-Item -Recurse -Force $build }

# ── 6. Compilar ───────────────────────────────────────────────────────────────
Write-Host "Compilando con PyInstaller..."
$spec = Join-Path $projectRoot "rtsub.spec"
& $pyi $spec --distpath $dist --workpath $build --noconfirm

if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller fallo con codigo $LASTEXITCODE"
    exit $LASTEXITCODE
}

# ── 7. Copiar resultado junto al proyecto ─────────────────────────────────────
$finalDist = Join-Path $projectRoot "dist"
if (Test-Path $finalDist) { Remove-Item -Recurse -Force $finalDist }
Copy-Item -Recurse (Join-Path $dist "rtsub") $finalDist

Write-Host ""
Write-Host "Build completado."
Write-Host "Ejecutable: $dist\rtsub\rtsub.exe"
$size = (Get-ChildItem -Recurse (Join-Path $dist "rtsub") |
         Measure-Object -Property Length -Sum).Sum / 1MB
Write-Host ("Tamanio: {0:N0} MB" -f $size)
