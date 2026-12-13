# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
import pytest

from conftest import criar_questao
from hamming.core.qr import decodificar, derivar_chave, ler_prova_id
from hamming.db import ProvaQuestao
from hamming.servicos import ErroProva, alternativas_necessarias, montar_folhas, nova_prova


def test_uma_folha_por_aluno_com_nome_e_turma(sessao, prova_pronta):
    folhas = montar_folhas(sessao, prova_pronta)
    assert [f.aluno.nome for f in folhas] == ["Ana Souza", "Bruno Lima", "Carla Dias"]
    assert all(f.dados.turma == "1º A" for f in folhas)
    assert [f.versao for f in folhas] == [1, 2, 3]


def test_qr_decifra_com_a_chave_da_prova(sessao, prova_pronta):
    folha = montar_folhas(sessao, prova_pronta)[0]
    pid = ler_prova_id(folha.texto_qr)
    assert pid.hex() == prova_pronta.prova_id
    dados = decodificar(folha.texto_qr, derivar_chave(prova_pronta.chave, pid))
    assert dados == folha.dados


def test_gabarito_aponta_para_a_alternativa_correta(sessao, prova_pronta):
    for folha in montar_folhas(sessao, prova_pronta):
        for qi, letra in zip(folha.questoes, folha.gabarito):
            assert qi.alternativas["ABCD".index(letra)].correta


def test_reimprimir_gera_o_mesmo_gabarito(sessao, prova_pronta):
    a = [f.gabarito for f in montar_folhas(sessao, prova_pronta)]
    b = [f.gabarito for f in montar_folhas(sessao, prova_pronta)]
    assert a == b


def test_sem_turma_usa_numero_de_versoes(sessao):
    q = criar_questao(sessao, "Única", n=3, correta=2)
    prova = nova_prova(titulo="Sem turma", versoes=5, alternativas=3)
    sessao.add(prova)
    sessao.commit()
    sessao.add(ProvaQuestao(prova_id=prova.id, questao_id=q.id, ordem=0))
    sessao.commit()
    folhas = montar_folhas(sessao, prova)
    assert len(folhas) == 5
    assert all(f.aluno is None and f.dados.nome is None for f in folhas)


def test_pesos_vao_para_o_qr_na_ordem_da_folha(sessao, prova_pronta):
    pq = sessao.get(ProvaQuestao, 1)
    pq.peso = 3
    sessao.add(pq)
    sessao.commit()
    folha = montar_folhas(sessao, prova_pronta)[0]
    pos = folha.dados.ordem_original.index(1)
    assert folha.dados.pesos[pos] == 3


def test_prova_sem_questoes(sessao):
    prova = nova_prova(titulo="Vazia")
    sessao.add(prova)
    sessao.commit()
    with pytest.raises(ErroProva):
        montar_folhas(sessao, prova)


def test_questao_com_alternativas_demais(sessao, prova_pronta):
    q = criar_questao(sessao, "Cinco", n=5)
    sessao.add(ProvaQuestao(prova_id=prova_pronta.id, questao_id=q.id, ordem=99))
    sessao.commit()
    with pytest.raises(ErroProva, match="5 alternativas"):
        montar_folhas(sessao, prova_pronta)
    assert alternativas_necessarias(sessao, [q.id]) == 5
