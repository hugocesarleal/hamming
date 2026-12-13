# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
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
