# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Correção no PC a partir das fotos das folhas (para quem não usa o app Android)."""

import io
import random

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from gerar_amostras import _folha_renderizada, _preencher, _prova, fotografar
from hamming.db import Correcao, Prova
from hamming.web.app import criar_app

ORIGEM = {"Origin": "http://127.0.0.1:8765"}


@pytest.fixture
def cliente(engine, tmp_path, monkeypatch):
    monkeypatch.setenv("HAMMING_DADOS", str(tmp_path / "dados"))
    return TestClient(criar_app(engine), base_url="http://127.0.0.1:8765")


def _foto(sessao, prova, respostas_de, seed=1, impressa=None, **opcoes):
    """Foto de uma folha preenchida. `impressa` reaproveita a folha de outra chamada (o QR
    muda a cada vez que a folha é gerada)."""
    folha, img, texto = impressa or _folha_renderizada(sessao, prova)
    img = img.copy()
    respostas = respostas_de(folha.dados.gabarito)
    rng = random.Random(seed)
    _preencher(img, folha, respostas, rng)
    return folha, respostas, fotografar(img, rng, **opcoes)


def _enviar(cliente, conteudo):
    r = cliente.post("/correcao/foto", content=conteudo, headers=ORIGEM | {"Content-Type": "application/octet-stream"})
    assert r.status_code == 200
    return r.json()


def _errar(gabarito, linhas):
    return "".join(("B" if g == "A" else "A") if i in linhas else g for i, g in enumerate(gabarito))


def test_corrige_a_foto_e_guarda(cliente, sessao):
    prova = _prova(sessao, "Prova de fotos", 12, aluno="Maria Souza")
    impressa = _folha_renderizada(sessao, prova)
    folha, respostas, foto = _foto(sessao, prova, lambda g: _errar(g, {0, 5, 9}), impressa=impressa)
    j = _enviar(cliente, foto)
    assert j["ok"], j
    assert j["prova"] == prova.id and j["aluno"] == "Maria Souza" and j["nota"] == "7,5" and not j["substituiu"]
    c = sessao.get(Correcao, j["id"])
    assert c.respostas == respostas and c.lidas == respostas

    pagina = cliente.get(f"/provas/{prova.id}/correcao")
    assert pagina.status_code == 200 and "Maria Souza" in pagina.text and "7,5" in pagina.text
    detalhe = cliente.get(f"/correcoes/{c.id}")
    assert detalhe.status_code == 200 and "Questão" in detalhe.text
    foto_marcada = cliente.get(f"/correcoes/{c.id}/foto.jpg")
    assert foto_marcada.headers["content-type"] == "image/jpeg"
    assert max(Image.open(io.BytesIO(foto_marcada.content)).size) <= 2000

    # a mesma folha de novo (mesmo arquivo ou outra foto dela) substitui a correção, sem duplicar
    j2 = _enviar(cliente, foto)
    assert j2["substituiu"] and j2["id"] == c.id
    _, _, outra = _foto(sessao, prova, lambda g: _errar(g, {0, 5, 9}), seed=2, impressa=impressa)
    j3 = _enviar(cliente, outra)
    assert j3["substituiu"] and j3["id"] == c.id, j3

    csv = cliente.get(f"/provas/{prova.id}/notas.csv")
    assert "Maria Souza;1º A;1;7,50;9;12" in csv.content.decode("utf-8-sig")


def test_folhas_sem_nome_da_mesma_versao_nao_se_substituem(cliente, sessao):
    # sem turma, todas as cópias de uma versão têm o mesmo QR: cada foto é um aluno
    prova = _prova(sessao, "Prova sem turma", 10)
    prova.turma_id = None
    sessao.add(prova)
    sessao.commit()
    impressa = _folha_renderizada(sessao, prova)
    fotos = [_foto(sessao, prova, lambda g, k=k: _errar(g, set(range(k))), seed=k, impressa=impressa)[2] for k in range(3)]
    ids = []
    for foto in fotos:
        j = _enviar(cliente, foto)
        assert j["ok"] and not j["substituiu"] and j["aluno"] == "", j
        ids.append(j["id"])
    assert len(set(ids)) == 3
    # a mesma foto enviada de novo não duplica
    j = _enviar(cliente, fotos[1])
    assert j["substituiu"] and j["id"] == ids[1]
    notas = cliente.get(f"/provas/{prova.id}/correcao").text
    assert notas.count("Sem nome</a>") == 3 and f'href="/correcoes/{ids[0]}"' in notas


def test_conferir_a_mao_anular_e_excluir(cliente, sessao):
    prova = _prova(sessao, "Prova de fotos", 10, aluno="João")
    _, respostas, foto = _foto(sessao, prova, lambda g: _errar(g, {2}))
    cid = _enviar(cliente, foto)["id"]
    # o professor corrige a linha 3 e troca o nome
    r = cliente.post(f"/correcoes/{cid}", data={"aluno": "João Pedro", "r2": sessao.get(Correcao, cid).respostas[2]}, headers=ORIGEM)
    assert r.status_code == 200
    gabarito = _folha_renderizada(sessao, prova)[0].dados.gabarito
    cliente.post(f"/correcoes/{cid}", data={"r2": gabarito[2]}, headers=ORIGEM)
    sessao.expire_all()
    c = sessao.get(Correcao, cid)
    assert c.aluno == "João Pedro" and c.respostas[2] == gabarito[2] and c.lidas[2] != gabarito[2]
    assert "10,0" in cliente.get(f"/provas/{prova.id}/correcao").text

    # anular uma questão vale como certa para todos
    cliente.post(f"/correcoes/{cid}", data={"r2": c.lidas[2]}, headers=ORIGEM)
    from hamming.correcoes import dados_da_folha

    sessao.expire_all()
    original = dados_da_folha(sessao.get(Prova, prova.id), sessao.get(Correcao, cid)).ordem_original[2]
    cliente.post(f"/provas/{prova.id}/anuladas", data={"anulada": [str(original)]}, headers=ORIGEM)
    sessao.expire_all()
    assert sessao.get(Prova, prova.id).anuladas == str(original)
    assert "10,0" in cliente.get(f"/provas/{prova.id}/correcao").text

    r = cliente.post(f"/correcoes/{cid}/excluir", headers=ORIGEM)
    sessao.expire_all()
    assert r.status_code == 200 and sessao.get(Correcao, cid) is None


def test_abertas_lancadas_no_pc(cliente, sessao):
    prova = _prova(sessao, "Com aberta", 4, alternativas=4, tipos=["aberta", "multipla", "multipla", "multipla"])
    _, _, foto = _foto(sessao, prova, lambda g: g)
    j = _enviar(cliente, foto)
    assert j["ok"] and j["abertas"] and j["nota"] == "7,5"
    cliente.post(f"/correcoes/{j['id']}", data={"a0": "0,5"}, headers=ORIGEM)
    assert "8,8" in cliente.get(f"/correcoes/{j['id']}").text


def test_fotos_que_nao_dao_para_corrigir(cliente, sessao):
    assert not _enviar(cliente, b"isto nao e uma imagem")["ok"]
    branca = io.BytesIO()
    Image.new("RGB", (900, 1200), "white").save(branca, "JPEG")
    j = _enviar(cliente, branca.getvalue())
    assert not j["ok"] and "quadrados pretos" in j["erro"]
    # folha de uma prova que não está neste computador
    prova = _prova(sessao, "Outra", 8)
    _, _, foto = _foto(sessao, prova, lambda g: g)
    sessao.delete(sessao.get(Prova, prova.id))
    sessao.commit()
    j = _enviar(cliente, foto)
    assert not j["ok"] and "não está cadastrada" in j["erro"]


def test_foto_heic_do_iphone(cliente, sessao):
    pillow_heif = pytest.importorskip("pillow_heif")
    prova = _prova(sessao, "iPhone", 8)
    _, _, foto = _foto(sessao, prova, lambda g: g)
    heic = io.BytesIO()
    pillow_heif.from_pillow(Image.open(io.BytesIO(foto))).save(heic, quality=90)
    j = _enviar(cliente, heic.getvalue())
    assert j["ok"] and j["nota"] == "10,0"
