# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Garante que o código Python continua batendo com os vetores salvos em spec/vetores/.

Se este teste falhar, ou o código quebrou o contrato com o app Android, ou a spec mudou
de propósito e os vetores precisam ser regenerados (python tests/gerar_vetores.py).
"""

import json

import pytest

import gerar_vetores as gv
from hamming.core import layout as L
from hamming.core.correcao import corrigir
from hamming.core.qr import (
    ChaveIncorreta,
    DadosFolha,
    FormatoInvalido,
    decodificar,
    derivar_chave,
    ler_prova_id,
)


def carregar(nome):
    return json.loads((gv.PASTA_VETORES / nome).read_text(encoding="utf-8"))


@pytest.mark.parametrize("nome", ["chave.json", "qr.json", "layout.json", "correcao.json"])
def test_arquivo_salvo_igual_ao_gerado(nome):
    salvo = (gv.PASTA_VETORES / nome).read_text(encoding="utf-8")
    assert salvo == gv.serializar(gv.todos()[nome])


def test_vetores_de_chave():
    for caso in carregar("chave.json"):
        assert derivar_chave(caso["senha"], bytes.fromhex(caso["prova_id"])).hex() == caso["chave"]


def test_vetores_de_qr_validos_decodificam():
    v = carregar("qr.json")
    chave = bytes.fromhex(v["chave"])
    for caso in v["validos"]:
        assert ler_prova_id(caso["texto"]).hex() == v["prova_id"]
        assert decodificar(caso["texto"], chave).para_json() == caso["dados"]
    por_nome = {c["caso"]: c for c in v["validos"]}
    for caso in v["variantes"]:
        esperado = por_nome[caso["igual_a"]]["dados"]
        assert decodificar(caso["texto"], chave).para_json() == esperado


def test_qr_comeca_com_autoria_em_claro():
    v = carregar("qr.json")
    assert v["autoria"] == "Gerado por Hamming © Hugo Leal"
    for caso in v["validos"]:
        assert caso["texto"].split("\n")[0] == v["autoria"]


def test_vetores_de_qr_invalidos_falham():
    v = carregar("qr.json")
    erros = {"chave_incorreta": ChaveIncorreta, "formato_invalido": FormatoInvalido}
    for caso in v["invalidos"]:
        chave = derivar_chave(caso["senha"], bytes.fromhex(v["prova_id"]))
        with pytest.raises(erros[caso["erro"]]):
            decodificar(caso["texto"], chave)


def test_vetores_de_layout():
    v = carregar("layout.json")
    for esperado in v["validos"]:
        assert L.layout(esperado["questoes"], esperado["alternativas"]).para_json() == esperado
    for caso in v["invalidos"]:
        with pytest.raises(ValueError):
            L.layout(caso["questoes"], caso["alternativas"])


def test_vetores_do_layout_2():
    """Folhas impressas antes do layout 3 (QR GP2/GP1) continuam sendo corrigidas."""
    v = carregar("layout-v2.json")
    for esperado in v["validos"]:
        assert L.layout(esperado["questoes"], esperado["alternativas"], versao=2).para_json() == esperado
    for caso in v["invalidos"]:
        with pytest.raises(ValueError):
            L.layout(caso["questoes"], caso["alternativas"], versao=2)
    for a, n in v["capacidade"].items():
        assert L.capacidade(int(a), versao=2) == n


def test_vetores_de_correcao():
    for caso in carregar("correcao.json"):
        r = corrigir(
            DadosFolha.de_json(caso["dados"]), caso["respostas"], caso["anuladas_originais"], caso["notas_abertas"]
        )
        e = caso["esperado"]
        assert list(r.pontos_questoes) == pytest.approx(e["pontos_questoes"])
        assert r.abertas_pendentes == e["abertas_pendentes"]
        assert [s.value for s in r.situacoes] == e["situacoes"]
        assert r.acertos == e["acertos"]
        assert r.pontos == pytest.approx(e["pontos"])
        assert r.total == pytest.approx(e["total"])
        assert r.nota == pytest.approx(e["nota"])
