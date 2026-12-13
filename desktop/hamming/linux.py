# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Atalho do Hamming no menu de aplicativos do Linux, quando ele roda de um AppImage."""

from __future__ import annotations

import os
from importlib.resources import files
from pathlib import Path

from .atualizacao import appimage

COMENTARIO = "Provas de múltipla escolha embaralhadas, com correção pelo celular"


def _dados_xdg() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")


def atalho(executavel: Path) -> str:
    caminho = str(executavel).replace("\\", "\\\\").replace('"', '\\"')
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Hamming\n"
        f"Comment={COMENTARIO}\n"
        f'Exec="{caminho}"\n'
        "Icon=hamming\n"
        "Terminal=false\n"
        "Categories=Education;Office;\n"
        "StartupWMClass=Hamming\n"
    )


def integrar_ao_menu(executavel: Path | None = None, pasta: Path | None = None) -> bool:
    """Cria ou atualiza o atalho e o ícone (em ~/.local/share) apontando para o AppImage em uso.
    Devolve True se escreveu algo."""
    executavel = executavel or appimage()
    if executavel is None:
        return False
    base = pasta or _dados_xdg()
    mudou = False
    icone = base / "icons" / "hicolor" / "256x256" / "apps" / "hamming.png"
    if not icone.is_file():
        icone.parent.mkdir(parents=True, exist_ok=True)
        icone.write_bytes(files("hamming.web").joinpath("static/hamming-256.png").read_bytes())
        mudou = True
    desktop = base / "applications" / "hamming.desktop"
    texto = atalho(executavel)
    if not desktop.is_file() or desktop.read_text(encoding="utf-8") != texto:
        desktop.parent.mkdir(parents=True, exist_ok=True)
        desktop.write_text(texto, encoding="utf-8")
        mudou = True
    return mudou
