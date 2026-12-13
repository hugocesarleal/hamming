# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
# Receita do PyInstaller: gera dist/Hamming/Hamming.exe (pasta com tudo, sem precisar de
# Python instalado). Roda pelo construir.ps1, que depois monta o instalador; no Linux, pelo
# linux/construir.sh, que monta o AppImage.
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

windows = sys.platform == "win32"

pasta = SPECPATH
dados = collect_data_files("hamming")
ocultos = collect_submodules("uvicorn") + collect_submodules("hamming")

a = Analysis(
    [pasta + "/iniciar.py"],
    pathex=[pasta + "/.."],
    datas=dados,
    hiddenimports=ocultos,
    excludes=["pytest", "tkinter", "zxingcpp", "pypdfium2"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Hamming",
    icon=pasta + "/../hamming/web/static/hamming.ico" if windows else None,
    console=not windows,  # Windows: sem janela preta; fecha pelo botão "Encerrar o Hamming"
    version=pasta + "/versao.txt" if windows else None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Hamming")
