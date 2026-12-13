# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Busca das telas: sem acento, sem maiúsculas, todas as palavras."""

import pytest
from fastapi.testclient import TestClient

from hamming.busca import combina, normalizar
from hamming.web.app import criar_app


def test_normalizar_e_combinar():
    assert normalizar("  Ação   É  ") == "acao e"
    assert combina("LACO repeticao", "Qual destes é um laço de repetição?")
    assert not combina("laço while", "Qual destes é um laço de repetição?")
    assert combina("", "qualquer coisa")
    assert combina("hexa", "Pergunta", None, "base hexadecimal")


@pytest.fixture
def cliente(engine, tmp_path, monkeypatch):
    monkeypatch.setenv("HAMMING_DADOS", str(tmp_path / "dados"))
    return TestClient(criar_app(engine))


def test_busca_nas_telas(cliente):
    cliente.post("/questoes/nova", data={"enunciado": "Qual é um laço de repetição?", "alt_0": "while",
                                         "alt_1": "print", "correta": "0", "tags": "Algoritmos"})
    cliente.post("/questoes/nova", data={"enunciado": "Base do sistema hexadecimal?", "alt_0": "16",
                                         "alt_1": "8", "correta": "0"})
    cliente.post("/turmas", data={"nome": "2º B — Tarde"})

    r = cliente.get("/questoes", params={"busca": "LACO"})
    assert "laço de repetição" in r.text and "hexadecimal" not in r.text
    r = cliente.get("/questoes", params={"busca": "while"})  # texto da alternativa
    assert "laço de repetição" in r.text
    r = cliente.get("/questoes", params={"tipo": "vf"})
    assert "Nada encontrado" in r.text

    r = cliente.get("/busca", params={"q": "tarde"})
    assert "2º B — Tarde" in r.text
    r = cliente.get("/busca", params={"q": "hexadecimal"})
    assert "Base do sistema" in r.text and "1 resultado" in r.text
    r = cliente.get("/busca", params={"q": "nada-disso"})
    assert "Nada encontrado" in r.text
