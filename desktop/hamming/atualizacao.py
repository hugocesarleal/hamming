# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Procura versão nova do Hamming nas releases do GitHub e baixa o instalador.

Ao abrir, o app pergunta ao GitHub (sem login, só leitura) qual é a release mais nova. Se
for mais nova que esta, as páginas mostram um aviso; o professor pode baixar a versão nova e
instalá-la dali mesmo. O arquivo só é usado se o tamanho e o SHA-256 baterem com o que o
GitHub informa.

- Windows: ``Hamming-X.Y.Z-instalador.exe``, baixado para Downloads e aberto (assistente
  de instalação).
- Linux: ``Hamming-X.Y.Z-x86_64.AppImage``, baixado ao lado do AppImage em uso, que é
  trocado pelo novo; o Hamming fecha e abre de novo já na versão nova.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Callable
from urllib.parse import urlparse

from . import __version__

REPO = "hugocesarleal/hamming"
URL_RELEASES = f"https://api.github.com/repos/{REPO}/releases?per_page=20"
PAGINA_RELEASES = f"https://github.com/{REPO}/releases"
INSTALADOR = re.compile(r"^Hamming-(\d+\.\d+\.\d+)-instalador\.exe$")
APPIMAGE = re.compile(r"^Hamming-(\d+\.\d+\.\d+)-x86_64\.AppImage$")
LINUX = sys.platform.startswith("linux")


def padrao_do_sistema() -> re.Pattern:
    """Nome do arquivo da release que serve para este sistema."""
    return APPIMAGE if LINUX else INSTALADOR

#: url → arquivo aberto para leitura (com .read(n)); trocado nos testes.
Abrir = Callable[[str], BinaryIO]


def numero(texto: str) -> tuple[int, int, int] | None:
    """"v0.7.0" ou "0.7.0" → (0, 7, 0)."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", (texto or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None  # type: ignore[return-value]


@dataclass
class Novidade:
    versao: str
    titulo: str
    notas: str
    pagina: str
    instalador: str | None = None
    nome_arquivo: str | None = None
    tamanho: int = 0
    sha256: str | None = None


def mais_nova(releases: list, atual: str = __version__, padrao: re.Pattern | None = None) -> Novidade | None:
    """A release mais nova que ``atual`` (rascunhos não contam), ou None."""
    padrao = padrao or padrao_do_sistema()
    melhor, versao_melhor = None, numero(atual) or (0, 0, 0)
    for r in releases if isinstance(releases, list) else []:
        if not isinstance(r, dict) or r.get("draft"):
            continue
        v = numero(str(r.get("tag_name", "")))
        if v and v > versao_melhor:
            melhor, versao_melhor = r, v
    if melhor is None:
        return None
    versao = ".".join(map(str, versao_melhor))
    novidade = Novidade(
        versao=versao,
        titulo=str(melhor.get("name") or f"v{versao}"),
        notas=str(melhor.get("body") or "").strip(),
        pagina=str(melhor.get("html_url") or PAGINA_RELEASES),
    )
    for a in melhor.get("assets") or []:
        nome = str(a.get("name", ""))
        url = str(a.get("browser_download_url", ""))
        if padrao.match(nome) and _url_do_github(url):
            digest = str(a.get("digest") or "")
            novidade.instalador = url
            novidade.nome_arquivo = nome
            novidade.tamanho = int(a.get("size") or 0)
            novidade.sha256 = digest.removeprefix("sha256:").lower() if digest.startswith("sha256:") else None
            break
    return novidade


def _url_do_github(url: str) -> bool:
    u = urlparse(url)
    return u.scheme == "https" and u.hostname == "github.com" and u.path.startswith(f"/{REPO}/releases/download/")


def _abrir(url: str) -> BinaryIO:
    pedido = urllib.request.Request(url, headers={"User-Agent": "Hamming", "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(pedido, timeout=15)


def instalado() -> bool:
    """Rodando pelo instalador (Hamming.exe ou AppImage), e não pela pasta do projeto."""
    return bool(getattr(sys, "frozen", False))


def appimage() -> Path | None:
    """O arquivo AppImage em uso (Linux), ou None."""
    caminho = os.environ.get("APPIMAGE")
    return Path(caminho) if LINUX and instalado() and caminho and Path(caminho).is_file() else None


def pasta_downloads() -> Path:
    pasta = Path.home() / "Downloads"
    return pasta if pasta.is_dir() else Path.home()


class Atualizador:
    """Estado da procura e do download, compartilhado pelas páginas (uma instância por app)."""

    def __init__(self, atual: str = __version__, abrir: Abrir | None = None, pasta: Path | None = None):
        self.atual = atual
        self._abrir = abrir or _abrir
        self._pasta = pasta
        self._trava = threading.Lock()
        self.estado = "nada"  # nada · procurando · atual · disponivel · erro
        self.novidade: Novidade | None = None
        self.erro: str | None = None
        self.baixando = False
        self.baixados = 0
        self.arquivo: Path | None = None
        self.erro_download: str | None = None

    # ------------------------------------------------------------------ procurar
    def procurar(self) -> None:
        with self._trava:
            self.estado, self.erro = "procurando", None
        try:
            with self._abrir(URL_RELEASES) as r:
                releases = json.loads(r.read())
            novidade = mais_nova(releases, self.atual)
        except Exception:  # sem internet, GitHub fora, resposta estranha: só não avisa
            with self._trava:
                self.estado, self.erro = "erro", "Não foi possível conectar ao GitHub. Verifique a conexão com a internet."
            return
        with self._trava:
            if novidade and (self.novidade is None or novidade.versao != self.novidade.versao):
                self.arquivo, self.erro_download, self.baixados = None, None, 0
            self.novidade = novidade
            self.estado = "disponivel" if novidade else "atual"

    def procurar_em_segundo_plano(self) -> None:
        threading.Thread(target=self.procurar, name="hamming-atualizacao", daemon=True).start()

    # ------------------------------------------------------------------ baixar
    def destino(self) -> Path | None:
        n = self.novidade
        if not n or not n.nome_arquivo:
            return None
        atual = appimage()
        if self._pasta is None and atual and os.access(atual.parent, os.W_OK):
            return atual.parent / n.nome_arquivo  # o novo AppImage fica no lugar do atual
        return (self._pasta or pasta_downloads()) / n.nome_arquivo

    def baixar(self) -> None:
        """Baixa o instalador (em segundo plano: acompanhe por ``situacao()``)."""
        with self._trava:
            if self.baixando or not self.novidade or not self.novidade.instalador:
                return
            self.baixando, self.baixados, self.erro_download, self.arquivo = True, 0, None, None
        threading.Thread(target=self._baixar, name="hamming-download", daemon=True).start()

    def _baixar(self) -> None:
        n = self.novidade
        destino = self.destino()
        assert n and n.instalador and destino
        parcial = destino.with_name(destino.name + ".parcial")
        try:
            soma = hashlib.sha256()
            with self._abrir(n.instalador) as r, open(parcial, "wb") as f:
                while bloco := r.read(256 * 1024):
                    f.write(bloco)
                    soma.update(bloco)
                    self.baixados += len(bloco)
            if n.tamanho and self.baixados != n.tamanho:
                raise ValueError("Download incompleto. Tente novamente.")
            if n.sha256 and soma.hexdigest() != n.sha256:
                raise ValueError("O arquivo baixado não confere com o publicado. Tente novamente.")
            os.replace(parcial, destino)
            self.arquivo = destino
        except Exception as e:
            parcial.unlink(missing_ok=True)
            self.erro_download = str(e) if isinstance(e, ValueError) else \
                "Não foi possível baixar o instalador. Verifique a conexão e tente novamente."
        finally:
            self.baixando = False

    def abrir_instalador(self) -> bool:
        """Windows: abre o instalador baixado (assistente de instalação). Linux: deixa o AppImage
        novo executável e, se o Hamming roda de um AppImage, troca o antigo pelo novo e agenda
        a abertura do novo (quem chama encerra este)."""
        if not self.arquivo or not self.arquivo.is_file():
            return False
        if not LINUX:
            os.startfile(self.arquivo)  # type: ignore[attr-defined]  # só existe no Windows
            return True
        self.arquivo.chmod(0o755)
        atual = appimage()
        if atual is None:
            return True
        novo = self.arquivo
        if novo.parent != atual.parent:  # não deu para baixar ao lado do atual
            novo = atual.parent / self.arquivo.name
            shutil.copyfile(self.arquivo, novo)
            novo.chmod(0o755)
        if novo != atual:
            atual.unlink(missing_ok=True)
        # abre o novo depois que este fechar (a porta precisa estar livre)
        subprocess.Popen(["sh", "-c", 'sleep 2; exec "$0"', str(novo)], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True

    def situacao(self) -> dict:
        n = self.novidade
        return {
            "estado": self.estado,
            "versao": n.versao if n else None,
            "baixando": self.baixando,
            "baixados": self.baixados,
            "tamanho": n.tamanho if n else 0,
            "pronto": bool(self.arquivo),
            "erro": self.erro_download,
        }


def notas_html(texto: str) -> str:
    """O básico do Markdown das notas da release (títulos, listas, negrito, código, links),
    com todo o resto escapado: as notas vêm da internet."""
    def em_linha(t: str) -> str:
        t = html.escape(t)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
        return re.sub(r"\[([^\]]+)\]\((https://[^)\s\"]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', t)

    partes, lista = [], False
    for linha in (texto or "").splitlines():
        item = re.match(r"\s*[-*]\s+(.*)", linha)
        if item:
            if not lista:
                partes.append("<ul>")
                lista = True
            partes.append(f"<li>{em_linha(item.group(1))}</li>")
            continue
        if lista and linha.startswith(("  ", "\t")) and linha.strip():
            partes[-1] = partes[-1][:-5] + " " + em_linha(linha.strip()) + "</li>"  # continuação do item
            continue
        if lista:
            partes.append("</ul>")
            lista = False
        titulo = re.match(r"#{1,6}\s+(.*)", linha)
        if titulo:
            partes.append(f"<h3>{em_linha(titulo.group(1))}</h3>")
        elif linha.strip():
            partes.append(f"<p>{em_linha(linha.strip())}</p>")
    if lista:
        partes.append("</ul>")
    return "\n".join(partes)
