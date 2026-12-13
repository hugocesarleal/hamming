# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Leitura das fotos no PC, com as mesmas amostras do app Android (spec/amostras)."""

import json
import time
from pathlib import Path

import pytest

from hamming.core.correcao import corrigir
from hamming.core.leitura import FolhaNaoEncontrada, abrir_foto, ler_bolhas, localizar, recortar_nome
from hamming.core.qr import DadosFolha, decodificar, derivar_chave, ler_prova_id

AMOSTRAS = Path(__file__).resolve().parents[2] / "spec" / "amostras"


def casos(pasta: Path):
    return [pytest.param(pasta, c, id=f"{pasta.name}-{c['caso']}")
            for c in json.loads((pasta / "amostras.json").read_text(encoding="utf-8"))]


@pytest.mark.parametrize("pasta,caso", casos(AMOSTRAS) + casos(AMOSTRAS / "layout2"))
def test_amostras(pasta, caso):
    inicio = time.perf_counter()
    img, _ = abrir_foto((pasta / caso["arquivo"]).read_bytes())
    folha = localizar(img)
    assert folha.texto_qr == caso["texto_qr"]
    dados = decodificar(folha.texto_qr, derivar_chave(caso["senha"], ler_prova_id(folha.texto_qr)))
    assert dados == DadosFolha.de_json(caso["dados"])
    lidas = ler_bolhas(folha, img, dados)
    assert lidas.respostas == caso["respostas"]
    assert corrigir(dados, lidas.respostas).nota == pytest.approx(caso["nota"])
    print(f"{caso['caso']}: {img.shape[1]}x{img.shape[0]}, {time.perf_counter() - inicio:.2f} s")


def test_nome_escrito_a_mao():
    caso = json.loads((AMOSTRAS / "amostras.json").read_text(encoding="utf-8"))[0]
    img, _ = abrir_foto((AMOSTRAS / caso["arquivo"]).read_bytes())
    nome = recortar_nome(img, localizar(img))
    assert nome is not None and nome.shape == (36, 660)


def test_foto_sem_folha():
    from io import BytesIO

    from PIL import Image

    buf = BytesIO()
    Image.new("RGB", (800, 600), "white").save(buf, "JPEG")
    img, _ = abrir_foto(buf.getvalue())
    with pytest.raises(FolhaNaoEncontrada):
        localizar(img)
