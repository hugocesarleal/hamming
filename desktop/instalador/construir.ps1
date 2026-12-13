# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
# Monta o instalador do Hamming para Windows:
#   1. PyInstaller: dist\Hamming\Hamming.exe (com o Python e as bibliotecas dentro);
#   2. Inno Setup 6: dist\Hamming-<versão>-instalador.exe.
# Uso (na pasta desktop):  powershell -ExecutionPolicy Bypass -File instalador\construir.ps1
$ErrorActionPreference = "Stop"
$desktop = Split-Path -Parent $PSScriptRoot
Set-Location $desktop
$python = Join-Path $desktop ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "Crie antes o ambiente: python -m venv .venv e pip install -e .[dev]" }

$versao = (& $python -c "import hamming; print(hamming.__version__)").Trim()
Write-Host "Hamming $versao"

# Informações de versão do Hamming.exe (Propriedades > Detalhes no Windows).
$n = ($versao -split "\.") + @("0") | Select-Object -First 4
$tupla = ($n | ForEach-Object { [int]($_ -replace "\D.*", "") }) -join ", "
@"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($tupla), prodvers=($tupla)),
  kids=[StringFileInfo([StringTable('041604B0', [
    StringStruct('CompanyName', 'Hugo Leal'),
    StringStruct('FileDescription', 'Hamming: gerador de provas'),
    StringStruct('FileVersion', '$versao'),
    StringStruct('LegalCopyright', 'Copyright (c) 2026 Hugo Leal. Todos os direitos reservados.'),
    StringStruct('ProductName', 'Hamming'),
    StringStruct('ProductVersion', '$versao')])]),
    VarFileInfo([VarStruct('Translation', [0x0416, 1200])])]
)
"@ | Set-Content -Encoding utf8 (Join-Path $PSScriptRoot "versao.txt")

& $python -m pip install --disable-pip-version-check -q "pyinstaller>=6.10"
& $python -m PyInstaller --noconfirm --clean --distpath dist --workpath build\pyinstaller instalador\hamming.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller falhou" }

$iscc = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    Write-Host "Inno Setup 6 não encontrado (https://jrsoftware.org/isdl.php)."
    Write-Host "O programa já está em dist\Hamming\Hamming.exe; falta só o instalador."
    exit 1
}
& $iscc /Q "/DVersao=$versao" instalador\hamming.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup falhou" }
Write-Host "Pronto: dist\Hamming-$versao-instalador.exe"
