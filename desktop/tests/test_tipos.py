# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Tipos de questão: V/F, associação de colunas, ordenação e abertas."""

import sqlite3

import pytest
from sqlmodel import Session

from hamming.core import embaralhamento as E
from hamming.core.correcao import Situacao as S, corrigir
from hamming.core.qr import DadosFolha, codificar, decodificar
from hamming.db import Alternativa, ProvaQuestao, Questao, criar_engine
from hamming.servicos import ErroProva, gabarito_legivel, montar_folhas, nova_prova

SEED = bytes(range(16))


def multipla(id_, correta=0, n=4):
    return E.QuestaoBase(id_, tuple(E.AlternativaBase(f"{id_}.{j}", correta=j == correta) for j in range(n)))


def vf(id_, verdadeira=True):
    return E.QuestaoBase(id_, (E.AlternativaBase("V", correta=verdadeira), E.AlternativaBase("F", correta=not verdadeira)), tipo=E.VF)


def associacao(id_, pares=(2, 0, 1), opcoes=4):
    return E.QuestaoBase(
        id_, tipo=E.ASSOCIACAO,
        itens=tuple(E.ItemBase(f"i{k}", par=p) for k, p in enumerate(pares)),
        opcoes=tuple(f"o{k}" for k in range(opcoes)),
    )


def ordenacao(id_, n=4):
    return E.QuestaoBase(id_, tipo=E.ORDENACAO, itens=tuple(E.ItemBase(f"p{k}") for k in range(n)))


def aberta(id_):
    return E.QuestaoBase(id_, tipo=E.ABERTA)


PROVA = [multipla("m1"), aberta("ab1"), vf("v1", False), associacao("as1"), aberta("ab2"), ordenacao("or1")]


# --- núcleo ---------------------------------------------------------------------------------


@pytest.mark.parametrize("numero", range(1, 13))
def test_abertas_primeiro_e_sempre_na_mesma_ordem(numero):
    v = E.gerar_versao(PROVA, SEED, numero, 4)
    assert [q.id for q in v.questoes[:2]] == ["ab1", "ab2"]
    assert all(q.tipo != E.ABERTA for q in v.questoes[2:])
    # abertas numeradas 1..2, fechadas 3..6 na numeração original
    assert [q.numero_original for q in v.questoes[:2]] == [1, 2]
    assert sorted(v.ordem_original) == [3, 4, 5, 6]


@pytest.mark.parametrize("numero", range(1, 13))
def test_gabarito_de_cada_tipo_confere(numero):
    v = E.gerar_versao(PROVA, SEED, numero, 4)
    por_id = {q.id: q for q in v.questoes}
    assert por_id["v1"].respostas == "B" and por_id["v1"].alternativas == ("V", "F")  # V/F não embaralha
    # associação: a letra de cada item aponta para a opção que é seu par
    base = {i.id: i.par for i in associacao("as1").itens}
    qa = por_id["as1"]
    for item, letra in zip(qa.itens, qa.respostas):
        assert qa.opcoes["ABCD".index(letra)] == f"o{base[item]}"
    # ordenação: a letra de cada item é sua posição na sequência certa
    qo = por_id["or1"]
    for item, letra in zip(qo.itens, qo.respostas):
        assert int(item[1:]) == "ABCD".index(letra)
    assert len(v.gabarito) == 1 + 1 + 3 + 4
    assert v.linhas_por_questao.count(1) == 2


def test_tipos_de_linha():
    v = E.gerar_versao(PROVA, SEED, 1, 4)
    linhas = dict(zip([q.id for q in v.fechadas], [q.tipos_linha for q in v.fechadas]))
    assert linhas == {"m1": "L", "v1": "V", "as1": "444", "or1": "4444"}


def test_prova_so_de_multipla_nao_muda():
    """O sorteio das provas antigas continua igual (reimpressão)."""
    qs = [multipla(f"q{k}", k % 4) for k in range(8)]
    v = E.gerar_versao(qs, SEED, 3, 4)
    assert v.tipos_linha == "L" * 8 and v.linhas_por_questao == (1,) * 8


@pytest.mark.parametrize("questao", [
    associacao("x", pares=(0, 1, 5)),  # par inexistente
    associacao("x", pares=(0, 1), opcoes=6),  # mais opções que bolhas (a=4)
    ordenacao("x", n=6),
    E.QuestaoBase("x", (E.AlternativaBase(1, correta=True),), tipo=E.VF),
])
def test_questoes_invalidas(questao):
    with pytest.raises(ValueError):
        E.validar([questao], 4)


def test_so_abertas_nao_gera_folha():
    with pytest.raises(ValueError):
        E.validar([aberta("a")], 4)


# --- QR e correção --------------------------------------------------------------------------


def dados_mistos(**kw):
    # folha: q3 (múltipla, 1 linha), q4 (V/F), q5 (associação, 3 linhas)
    return DadosFolha(
        versao=1, alternativas=4, gabarito="CBBAC", ordem_original=(3, 4, 5),
        tipos_linha="LV444", linhas_por_questao=(1, 1, 3), abertas=(2, 3), **kw,
    )


def test_qr_ida_e_volta_com_tipos():
    dados = dados_mistos(pesos=(1, 1, 3))
    chave, pid = bytes(32), bytes(8)
    texto = codificar(dados, chave, pid, nonce=bytes(12))
    assert decodificar(texto, chave) == dados
    j = dados.para_json()
    assert (j["r"], j["u"], j["d"]) == ("LV444", [1, 1, 3], [2, 3])


def test_qr_so_multipla_omite_campos_novos():
    j = DadosFolha(1, 4, "AB", (1, 2)).para_json()
    assert not {"r", "u", "d"} & set(j)


@pytest.mark.parametrize("kw", [
    {"tipos_linha": "VV444"},  # gabarito C numa linha V/F (só A ou B)
    {"linhas_por_questao": (1, 1, 2)},  # não soma 5
    {"ordem_original": (1, 2, 3)},  # deveria ser 3..5 (há 2 abertas)
    {"abertas": ()},
])
def test_dados_invalidos(kw):
    base = dict(versao=1, alternativas=4, gabarito="CBBAC", ordem_original=(3, 4, 5),
                tipos_linha="LV444", linhas_por_questao=(1, 1, 3), abertas=(2, 3))
    base.update(kw)
    with pytest.raises(ValueError):
        DadosFolha(**base)


def test_associacao_vale_ponto_parcial_e_abertas_entram_na_nota():
    dados = dados_mistos()
    # múltipla certa, V/F errada, associação 2 de 3
    r = corrigir(dados, "CABAD")
    assert r.situacoes == (S.CERTA, S.ERRADA, S.CERTA, S.CERTA, S.ERRADA)
    assert r.pontos_questoes == pytest.approx((1, 0, 2 / 3))
    assert r.abertas_pendentes
    assert r.total == 3 + 5
    assert r.nota == pytest.approx(10 * (5 / 3) / 8)
    # professor lança as abertas: 1ª inteira, 2ª metade
    r2 = corrigir(dados, "CABAD", notas_abertas=(1, 0.5))
    assert not r2.abertas_pendentes
    assert r2.nota == pytest.approx(10 * (5 / 3 + 2 + 1.5) / 8)


def test_anular_questao_de_varias_linhas():
    r = corrigir(dados_mistos(), "C----", anuladas_originais=[5])
    assert r.situacoes[2:] == (S.ANULADA,) * 3
    assert r.pontos_questoes[2] == 1


def test_resposta_fora_da_linha_vf():
    with pytest.raises(ValueError):
        corrigir(dados_mistos(), "CCBAC")  # C não existe numa linha V/F


def test_notas_abertas_invalidas():
    with pytest.raises(ValueError):
        corrigir(dados_mistos(), "CBBAC", notas_abertas=(1,))
    with pytest.raises(ValueError):
        corrigir(dados_mistos(), "CBBAC", notas_abertas=(1, 1.5))


# --- banco e serviços -----------------------------------------------------------------------


def q_banco(sessao, tipo, **kw):
    q = Questao(enunciado=f"Questão {tipo}", tipo=tipo, **kw)
    sessao.add(q)
    sessao.commit()
    return q


def alt(sessao, q, ordem, texto, **kw):
    sessao.add(Alternativa(questao_id=q.id, ordem=ordem, texto=texto, **kw))


@pytest.fixture
def prova_mista(sessao):
    m = q_banco(sessao, "multipla")
    for j in range(4):
        alt(sessao, m, j, f"alt {j}", correta=j == 2)
    v = q_banco(sessao, "vf")
    alt(sessao, v, 0, "Verdadeiro", correta=True)
    alt(sessao, v, 1, "Falso")
    a = q_banco(sessao, "associacao")
    for j, (item, par) in enumerate([("Brasília", 1), ("Lima", 0), ("Quito", 2)]):
        alt(sessao, a, j, item, coluna=0, par=par)
    for j, pais in enumerate(["Peru", "Brasil", "Equador", "Chile"]):
        alt(sessao, a, j, pais, coluna=1)
    o = q_banco(sessao, "ordenacao")
    for j, passo in enumerate(["Ler", "Pensar", "Escrever"]):
        alt(sessao, o, j, passo)
    ab = q_banco(sessao, "aberta", linhas_resposta=5)
    sessao.commit()
    prova = nova_prova(titulo="Mista", versoes=4, alternativas=4)
    sessao.add(prova)
    sessao.commit()
    for ordem, q in enumerate([m, v, a, o, ab]):
        sessao.add(ProvaQuestao(prova_id=prova.id, questao_id=q.id, ordem=ordem, peso=2 if q is ab else 1))
    sessao.commit()
    return prova


def test_folhas_da_prova_mista(sessao, prova_mista):
    for f in montar_folhas(sessao, prova_mista):
        assert f.questoes[0].tipo == "aberta" and f.questoes[0].numero == 1
        assert f.dados.abertas == (2,)
        assert f.dados.questoes == 1 + 1 + 3 + 3
        assert sorted(f.dados.tipos_linha) == sorted("LV444333")
        legivel = dict(gabarito_legivel(f))
        tipos = {qi.numero: qi.tipo for qi in f.questoes}
        for n, resposta in legivel.items():
            if tipos[n] == "vf":
                assert resposta == "V"
            if tipos[n] == "associacao":
                qi = next(q for q in f.questoes if q.numero == n)
                capitais = {"Brasília": "Brasil", "Lima": "Peru", "Quito": "Equador"}
                for item, num in zip(qi.itens, resposta.split()):
                    assert qi.opcoes[int(num) - 1].texto == capitais[item.texto]
            if tipos[n] == "ordenacao":
                qi = next(q for q in f.questoes if q.numero == n)
                ordem = {"Ler": "1", "Pensar": "2", "Escrever": "3"}
                assert resposta.split() == [ordem[i.texto] for i in qi.itens]
        # nota cheia com o gabarito
        assert corrigir(f.dados, f.gabarito, notas_abertas=(1,)).nota == pytest.approx(10)


def test_associacao_sem_par_e_recusada(sessao, prova_mista):
    a = sessao.exec(__import__("sqlmodel").select(Alternativa).where(Alternativa.texto == "Lima")).one()
    a.par = None
    sessao.add(a)
    sessao.commit()
    with pytest.raises(ErroProva, match="Associação de colunas"):
        montar_folhas(sessao, prova_mista)


def test_migra_banco_antigo(tmp_path):
    caminho = tmp_path / "antigo.db"
    c = sqlite3.connect(caminho)
    c.execute(
        "CREATE TABLE questao (id INTEGER PRIMARY KEY, enunciado VARCHAR NOT NULL, markup BOOLEAN NOT NULL,"
        " imagem VARCHAR, embaralhar_alternativas BOOLEAN NOT NULL, tags VARCHAR NOT NULL, criada_em DATETIME NOT NULL)"
    )
    c.execute("INSERT INTO questao VALUES (1, 'x', 0, NULL, 1, '', '2026-01-01 00:00:00')")
    c.commit()
    c.close()
    with Session(criar_engine(caminho)) as s:
        q = s.get(Questao, 1)
        assert (q.tipo, q.linhas_resposta) == ("multipla", 8)
