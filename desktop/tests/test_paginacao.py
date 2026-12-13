# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Ordem das questões ajustada para evitar espaços em branco no caderno."""

import pytest

from hamming.core.embaralhamento import AlternativaBase, QuestaoBase, gerar_versao
from hamming.pdf.paginacao import Medida, arrumar

TOPO = 281 - 100  # colunas de 100 mm na 1ª página


def test_questao_que_cabe_entra_no_lugar_da_que_nao_cabe():
    medidas = {1: Medida(60, 60), 2: Medida(60, 60), 3: Medida(30, 30)}
    # depois da 1, sobram ~33 mm: a 2 não cabe, a 3 cabe
    assert arrumar([], [1, 2, 3], set(), medidas, TOPO) == [1, 3, 2]


def test_ordem_sorteada_mantida_quando_nao_ha_vazio():
    medidas = {1: Medida(30, 30), 2: Medida(30, 30), 3: Medida(30, 30)}
    assert arrumar([], [3, 1, 2], set(), medidas, TOPO) == [3, 1, 2]


def test_questao_fixa_nao_muda_de_posicao():
    medidas = {1: Medida(60, 60), 2: Medida(60, 60), 3: Medida(30, 30)}
    assert arrumar([], [1, 2, 3], {2}, medidas, TOPO) == [1, 2, 3]


def test_abertas_ocupam_o_inicio_das_colunas():
    # aberta de 90 mm + 8 linhas: termina na 2ª coluna; depois dela cabe a de 30, não a de 60
    medidas = {9: Medida(90, 90, linhas=8), 1: Medida(60, 60), 2: Medida(30, 30)}
    ordem = arrumar([9], [1, 2], set(), medidas, TOPO)
    assert ordem == [2, 1]


def _prova():
    def q(i, fixa=False):
        alts = tuple(AlternativaBase(f"{i}{k}", correta=k == 0) for k in range(4))
        return QuestaoBase(i, alts, fixa=fixa)
    return [q("a"), q("b", fixa=True), q("c"), q("d")]


def test_gerar_versao_com_ordem_dada_mantem_as_alternativas_sorteadas():
    prova = _prova()
    seed = bytes(16)
    sorteada = gerar_versao(prova, seed, 2)
    ordem = [i for i, _ in sorted(enumerate(prova), key=lambda x: x[1].id)]
    posicao_b = [qv.id for qv in sorteada.questoes].index("b")
    livres = [i for i in ordem if prova[i].id != "b"][::-1]
    livres.insert(posicao_b, 1)
    nova = gerar_versao(prova, seed, 2, ordem_fechadas=livres)
    assert [qv.id for qv in nova.questoes] == [prova[i].id for i in livres]
    alternativas = {qv.id: qv.alternativas for qv in sorteada.questoes}
    assert all(qv.alternativas == alternativas[qv.id] for qv in nova.questoes)


def test_gerar_versao_recusa_mover_questao_fixa():
    prova = _prova()
    sorteada = gerar_versao(prova, bytes(16), 1)
    indices = {q.id: i for i, q in enumerate(prova)}
    ordem = [indices[qv.id] for qv in sorteada.questoes]
    k = ordem.index(1)
    outro = (k + 1) % len(ordem)
    ordem[k], ordem[outro] = ordem[outro], ordem[k]
    with pytest.raises(ValueError):
        gerar_versao(prova, bytes(16), 1, ordem_fechadas=ordem)
