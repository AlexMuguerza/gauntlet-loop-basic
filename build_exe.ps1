# Build de gauntlet.py como un solo .exe descargable (PyInstaller).
# Uso:  powershell -ExecutionPolicy Bypass -File build_exe.ps1
# Salida: dist\gauntlet.exe  (puede correrse en cualquier máquina Windows sin Python)
#
# Requisitos en la máquina de destino para USAR el exe:
#   - git (para snapshots/rollback; sin git sigue funcionando)
#   - el harness de IA (opencode / claude / codex) configurado en gauntlet.yaml
$ErrorActionPreference = "Stop"

$here = $PSScriptRoot
if (-not $here) { $here = (Get-Location).Path }
Set-Location $here

python -m pip show pyinstaller *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Instalando PyInstaller..."
    python -m pip install --user pyinstaller
    if ($LASTEXITCODE -ne 0) { throw "No se pudo instalar PyInstaller" }
}

# Limpia builds previos
Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue

# Empaqueta templates/ dentro del exe (--add-data). En Windows el separador es ';'.
Write-Host "Empaquetando (onefile)..."
python -m PyInstaller --noconfirm --onefile --console `
    --name gauntlet `
    --add-data "templates;templates" `
    gauntlet.py

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "OK: dist\gauntlet.exe"
    Write-Host "Probalo:  .\dist\gauntlet.exe --version"
} else {
    throw "PyInstaller falló"
}
