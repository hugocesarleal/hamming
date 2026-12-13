# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
import pytest

from hamming.core.correcao import Situacao as S, corrigir
from hamming.core.qr import DadosFolha


def test_situacoes_e_nota():
    dados = DadosFolha(1, 4, "ABCD", (1, 2, 3, 4))
    r = corrigir(dados, "A-*C")
    assert r.situacoes == (S.CERTA, S.BRANCO, S.MULTIPLA, S.ERRADA)
    assert (r.acertos, r.nota) == (1, 2.5)


def test_anulada_depois_pela_questao_original():
    dados = DadosFolha(1, 4, "ABCD", (4, 3, 2, 1))
    r = corrigir(dados, "ABC-", anuladas_originais=[1])  # original 1 está na posição 4
    assert r.situacoes[3] == S.ANULADA
    assert r.nota == 10


def test_pesos():
    dados = DadosFolha(1, 2, "AB", (1, 2), nota_maxima=5, pesos=(3, 1))
    assert corrigir(dados, "AA").nota == pytest.approx(3.75)


@pytest.mark.parametrize("respostas", ["AB", "ABCDE", "ABCE", "abcd"])
def test_respostas_invalidas(respostas):
    with pytest.raises(ValueError):
        corrigir(DadosFolha(1, 4, "ABCD", (1, 2, 3, 4)), respostas)
