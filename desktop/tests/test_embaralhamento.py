# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
import pytest

from hamming.core.embaralhamento import (
    AlternativaBase as A,
    QuestaoBase as Q,
    gerar_versao,
    gerar_versoes,
)


def questao(id_, n=5, correta=0, fixas=(), **kw):
    return Q(id_, tuple(A(f"{id_}{i}", correta=i == correta, fixa=i in fixas) for i in range(n)), **kw)


PROVA = [questao(f"q{i}", correta=i % 5) for i in range(10)]
SEED = bytes(range(16))


def test_deterministico():
    assert gerar_versao(PROVA, SEED, 3) == gerar_versao(PROVA, SEED, 3)


def test_valor_fixo_independente_da_versao_do_python():
    # Se isto mudar, provas já impressas não podem mais ser reimpressas iguais.
    v = gerar_versao(PROVA, SEED, 1)
    assert v.ordem_original == (9, 8, 7, 3, 6, 4, 10, 2, 5, 1)
    assert v.gabarito == "DBEBCDEBAE"


def test_versoes_diferentes():
    versoes = gerar_versoes(PROVA, SEED, 30)
    assert len({v.ordem_original for v in versoes}) == 30
    assert len({v.gabarito for v in versoes}) > 25


def test_gabarito_corresponde_a_alternativa_correta():
    for v in gerar_versoes(PROVA, SEED, 5):
        for qv, letra in zip(v.questoes, v.gabarito):
            original = PROVA[qv.numero_original - 1]
            certa = next(a.id for a in original.alternativas if a.correta)
            assert qv.alternativas["ABCDE".index(letra)] == certa


def test_fixos_ficam_no_lugar():
    prova = [questao("a"), questao("b", fixa=True), questao("c", fixas=(4,), correta=4), questao("d")]
    for v in gerar_versoes(prova, SEED, 20):
        assert v.questoes[1].id == "b"
        c = next(q for q in v.questoes if q.id == "c")
        assert c.alternativas[4] == "c4"


def test_sem_embaralhar():
    v = gerar_versao(PROVA, SEED, 2, embaralhar_questoes=False)
    assert v.ordem_original == tuple(range(1, 11))
    q = questao("z", embaralhar_alternativas=False, correta=2)
    assert gerar_versao([q], SEED, 1).gabarito == "C"


def test_questao_com_menos_alternativas():
    v = gerar_versao([questao("v", n=2, correta=1)], SEED, 1, alternativas=5)
    assert v.gabarito in ("A", "B")


@pytest.mark.parametrize(
    "prova",
    [
        [],
        [Q("x", (A("1"), A("2")))],  # nenhuma correta
        [Q("x", (A("1", correta=True), A("2", correta=True)))],  # duas corretas
        [questao("x", n=6)],  # mais alternativas que a folha
    ],
)
def test_prova_invalida(prova):
    with pytest.raises(ValueError):
        gerar_versao(prova, SEED, 1, alternativas=5)
