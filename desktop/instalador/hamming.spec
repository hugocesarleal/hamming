# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
# Receita do PyInstaller: gera dist/Hamming/Hamming.exe (pasta com tudo, sem precisar de
# Python instalado). Roda pelo construir.ps1, que depois monta o instalador.
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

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
    icon=pasta + "/../hamming/web/static/hamming.ico",
    console=False,  # sem janela preta; fecha pelo botão "Encerrar o Hamming"
    version=pasta + "/versao.txt",
)
coll = COLLECT(exe, a.binaries, a.datas, name="Hamming")
