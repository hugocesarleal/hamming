# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Aviso de versão nova e download do instalador, com um GitHub de mentira."""

import hashlib
import io
import json
import time

import pytest
from fastapi.testclient import TestClient

from hamming.atualizacao import URL_RELEASES, Atualizador, mais_nova, notas_html, numero
from hamming.web.app import criar_app

INSTALADOR = b"MZ" + b"instalador de mentira" * 1000
BASE = "https://github.com/hugocesarleal/hamming/releases/download"


def release(tag, *, draft=False, instalador=True, digest=None, url=None):
    nome = f"Hamming-{tag[1:]}-instalador.exe"
    assets = [{"name": f"hamming-{tag[1:]}.apk", "browser_download_url": f"{BASE}/{tag}/x.apk", "size": 3}]
    if instalador:
        assets.append({"name": nome, "browser_download_url": url or f"{BASE}/{tag}/{nome}", "size": len(INSTALADOR),
                       "digest": digest or "sha256:" + hashlib.sha256(INSTALADOR).hexdigest()})
    return {"tag_name": tag, "name": f"{tag} — novidades", "body": "- coisa nova\n- outra", "draft": draft,
            "html_url": f"https://github.com/hugocesarleal/hamming/releases/tag/{tag}", "assets": assets}


class GitHubFalso:
    def __init__(self, releases, falhar=False):
        self.releases, self.falhar, self.pedidos = releases, falhar, []

    def __call__(self, url):
        self.pedidos.append(url)
        if self.falhar:
            raise OSError("sem internet")
        if url == URL_RELEASES:
            return io.BytesIO(json.dumps(self.releases).encode())
        return io.BytesIO(INSTALADOR)


@pytest.fixture(autouse=True)
def windows(monkeypatch):
    """Os testes abaixo descrevem o Windows; os do Linux ligam LINUX por conta própria."""
    monkeypatch.setattr("hamming.atualizacao.LINUX", False)


def esperar_download(at):
    for _ in range(200):
        if not at.baixando:
            return
        time.sleep(0.01)
    raise AssertionError("download não terminou")


def test_numero_e_mais_nova():
    assert numero("v0.10.2") == (0, 10, 2) and numero("0.7.0") == (0, 7, 0) and numero("v1") is None
    rels = [release("v0.6.0"), release("v0.8.0", draft=True), release("v0.7.0"), release("v0.6.5")]
    n = mais_nova(rels, "0.6.0")
    assert n.versao == "0.7.0" and n.nome_arquivo == "Hamming-0.7.0-instalador.exe"
    assert n.sha256 == hashlib.sha256(INSTALADOR).hexdigest() and n.tamanho == len(INSTALADOR)
    assert mais_nova(rels, "0.7.0") is None
    assert mais_nova(rels, "0.10.0") is None  # 0.10 > 0.7 (não é comparação de texto)
    # instalador fora do GitHub do Hamming não é oferecido
    assert mais_nova([release("v0.7.0", url="https://exemplo.com/Hamming-0.7.0-instalador.exe")], "0.6.0").instalador is None


def test_procurar_e_baixar(tmp_path):
    gh = GitHubFalso([release("v0.7.0"), release("v0.6.0")])
    at = Atualizador("0.6.0", abrir=gh, pasta=tmp_path)
    at.procurar()
    assert at.estado == "disponivel" and at.novidade.versao == "0.7.0"
    at.baixar()
    esperar_download(at)
    assert at.erro_download is None and at.arquivo == tmp_path / "Hamming-0.7.0-instalador.exe"
    assert at.arquivo.read_bytes() == INSTALADOR
    assert at.situacao()["pronto"] is True


def test_download_que_nao_confere_e_descartado(tmp_path):
    gh = GitHubFalso([release("v0.7.0", digest="sha256:" + "0" * 64)])
    at = Atualizador("0.6.0", abrir=gh, pasta=tmp_path)
    at.procurar()
    at.baixar()
    esperar_download(at)
    assert at.arquivo is None and "não confere" in at.erro_download
    assert list(tmp_path.iterdir()) == []


def test_sem_internet_nao_atrapalha():
    at = Atualizador("0.6.0", abrir=GitHubFalso([], falhar=True))
    at.procurar()
    assert at.estado == "erro" and at.novidade is None
    at = Atualizador("0.7.0", abrir=GitHubFalso([release("v0.7.0")]))
    at.procurar()
    assert at.estado == "atual"


@pytest.fixture
def app_com_novidade(engine, tmp_path, monkeypatch):
    monkeypatch.setenv("HAMMING_DADOS", str(tmp_path / "dados"))
    at = Atualizador("0.6.0", abrir=GitHubFalso([release("v0.7.0")]), pasta=tmp_path)
    return TestClient(criar_app(engine, procurar_atualizacao=True, atualizador=at)), at


def test_aviso_nas_paginas_e_pular_versao(app_com_novidade):
    c, at = app_com_novidade
    for _ in range(200):  # a procura ao abrir roda em segundo plano
        if at.estado != "procurando" and at.estado != "nada":
            break
        time.sleep(0.01)
    assert at.estado == "disponivel"
    inicio = c.get("/").text
    assert 'class="avisos aviso-versao" data-versao="0.7.0"' in inicio and 'href="/atualizacao"' in inicio
    pagina = c.get("/atualizacao").text
    assert "Versão nova:" in pagina and "coisa nova" in pagina and "Baixar a versão 0.7.0" in pagina
    r = c.post("/atualizacao/opcoes", data={"pular": "0.7.0"}, follow_redirects=False)
    assert r.status_code == 303
    assert "aviso-versao" not in c.get("/").text
    assert "Baixar a versão 0.7.0" in c.get("/atualizacao").text  # continua dando para baixar


def test_baixar_pela_pagina_e_desligar_procura(app_com_novidade):
    c, at = app_com_novidade
    at.procurar()
    assert c.post("/atualizacao/baixar", follow_redirects=False).status_code == 303
    esperar_download(at)
    assert c.get("/atualizacao/situacao").json()["pronto"] is True
    assert "Abrir o instalador" in c.get("/atualizacao").text
    c.post("/atualizacao/opcoes", data={})
    assert 'name="auto" ' in c.get("/atualizacao").text and 'name="auto" checked' not in c.get("/atualizacao").text


def test_app_comum_nao_procura_sozinho(engine, tmp_path, monkeypatch):
    monkeypatch.setenv("HAMMING_DADOS", str(tmp_path / "dados"))
    gh = GitHubFalso([release("v0.7.0")])
    c = TestClient(criar_app(engine, atualizador=Atualizador("0.6.0", abrir=gh)))
    assert c.get("/").status_code == 200 and gh.pedidos == []


def test_notas_da_release_em_html_seguro():
    h = notas_html("## Adicionado\n\n- **Novo** `x`\n  continua\n- <script>alert(1)</script>\n\nVer [aqui](https://github.com/a) e [ruim](javascript:alert(1)).")
    assert "<h3>Adicionado</h3>" in h and "<li><strong>Novo</strong> <code>x</code> continua</li>" in h
    assert "<script>" not in h and "&lt;script&gt;" in h
    assert '<a href="https://github.com/a"' in h and 'href="javascript' not in h


# ---------------------------------------------------------------------- Linux (AppImage)

APPIMAGE_NOVO = b"\x7fELF" + b"appimage de mentira" * 1000


def release_linux(tag):
    r = release(tag)
    nome = f"Hamming-{tag[1:]}-x86_64.AppImage"
    r["assets"].append({"name": nome, "browser_download_url": f"{BASE}/{tag}/{nome}", "size": len(APPIMAGE_NOVO),
                        "digest": "sha256:" + hashlib.sha256(APPIMAGE_NOVO).hexdigest()})
    return r


class GitHubLinux(GitHubFalso):
    def __call__(self, url):
        resposta = super().__call__(url)
        return io.BytesIO(APPIMAGE_NOVO) if url.endswith(".AppImage") else resposta


def test_no_linux_procura_o_appimage(monkeypatch):
    monkeypatch.setattr("hamming.atualizacao.LINUX", True)
    n = mais_nova([release_linux("v0.9.0")], "0.8.1")
    assert n.nome_arquivo == "Hamming-0.9.0-x86_64.AppImage"
    assert n.sha256 == hashlib.sha256(APPIMAGE_NOVO).hexdigest()
    # release sem AppImage: avisa a versão, mas sem arquivo para baixar
    assert mais_nova([release("v0.9.0")], "0.8.1").instalador is None


def test_no_linux_troca_o_appimage_em_uso_e_reabre(monkeypatch, tmp_path):
    import os
    import subprocess

    monkeypatch.setattr("hamming.atualizacao.LINUX", True)
    monkeypatch.setattr("hamming.atualizacao.instalado", lambda: True)
    atual = tmp_path / "Hamming-0.8.1-x86_64.AppImage"
    atual.write_bytes(b"antigo")
    monkeypatch.setenv("APPIMAGE", str(atual))
    abertos = []
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: abertos.append(cmd))

    at = Atualizador("0.8.1", abrir=GitHubLinux([release_linux("v0.9.0")]))
    at.procurar()
    assert at.destino() == tmp_path / "Hamming-0.9.0-x86_64.AppImage"  # ao lado do atual
    at.baixar()
    esperar_download(at)
    assert at.abrir_instalador()
    novo = tmp_path / "Hamming-0.9.0-x86_64.AppImage"
    assert novo.read_bytes() == APPIMAGE_NOVO
    if os.name != "nt":
        assert os.access(novo, os.X_OK)
    assert not atual.exists()  # o antigo sai
    assert abertos and abertos[0][-1] == str(novo)


def test_atalho_no_menu(tmp_path):
    from pathlib import PurePosixPath

    from hamming.linux import integrar_ao_menu

    exe = PurePosixPath("/home/ana/Aplicativos/Hamming-0.9.0-x86_64.AppImage")
    base = tmp_path / "share"
    assert integrar_ao_menu(exe, base)
    texto = (base / "applications" / "hamming.desktop").read_text(encoding="utf-8")
    assert f'Exec="{exe}"' in texto and "Icon=hamming" in texto and "Name=Hamming" in texto
    assert (base / "icons" / "hicolor" / "256x256" / "apps" / "hamming.png").read_bytes()[:4] == b"\x89PNG"
    assert not integrar_ao_menu(exe, base)  # nada mudou
    assert integrar_ao_menu(PurePosixPath("/home/ana/outro.AppImage"), base)  # o AppImage mudou de lugar


def test_pasta_de_documentos_do_linux(monkeypatch, tmp_path):
    from hamming import config

    monkeypatch.setattr(config.sys, "platform", "linux")
    monkeypatch.setattr(config.Path, "home", lambda: tmp_path)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    (tmp_path / ".config").mkdir()
    (tmp_path / ".config" / "user-dirs.dirs").write_text('XDG_DOCUMENTS_DIR="$HOME/Documentos"\n', encoding="utf-8")
    assert config.pasta_documentos() == tmp_path / "Documentos"
    (tmp_path / "Documents" / "Hamming").mkdir(parents=True)  # quem já usava ~/Documents continua lá
    assert config.pasta_documentos() == tmp_path / "Documents"
