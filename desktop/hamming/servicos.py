# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Regras do app do PC: criar provas e montar as versões de cada folha."""

from __future__ import annotations

from dataclasses import dataclass

from sqlmodel import Session

from .core import layout as L
from .core import embaralhamento as E
from .core.embaralhamento import nova_seed
from .core.qr import (
    LINHA_LETRAS,
    MAX_ALTERNATIVAS,
    MIN_ALTERNATIVAS,
    DadosFolha,
    codificar,
    derivar_chave,
    novo_prova_id,
    sugerir_senha,
)
from .db import (
    Aluno,
    Alternativa,
    Prova,
    Questao,
    Turma,
    alternativas_de,
    alunos_de,
    questoes_da_prova,
)


class ErroProva(ValueError):
    """Prova que não pode ser gerada (mensagem para o usuário)."""


def nova_prova(**campos) -> Prova:
    """Prova nova com identificador, seed e chave sugerida."""
    campos.setdefault("chave", sugerir_senha())
    return Prova(prova_id=novo_prova_id().hex(), seed=nova_seed().hex(), **campos)


TIPO_NOME = {
    E.MULTIPLA: "Múltipla escolha",
    E.VF: "Verdadeiro ou falso",
    E.ASSOCIACAO: "Associação de colunas",
    E.ORDENACAO: "Ordenação",
    E.ABERTA: "Aberta",
}


@dataclass(frozen=True)
class QuestaoImpressa:
    numero: int  # número no caderno (abertas primeiro)
    questao: Questao
    alternativas: tuple[Alternativa, ...]  # múltipla e V/F, na ordem desta versão
    peso: float
    itens: tuple[Alternativa, ...] = ()  # associação (coluna A) e ordenação, nesta ordem
    opcoes: tuple[Alternativa, ...] = ()  # associação (coluna B), nesta ordem
    linhas: tuple[str, ...] = ()  # rótulo de cada linha que ocupa na folha

    @property
    def tipo(self) -> str:
        return self.questao.tipo


@dataclass(frozen=True)
class Folha:
    """Tudo o que é preciso para imprimir o caderno e a folha de um aluno/versão."""

    versao: int
    aluno: Aluno | None
    turma: Turma | None
    questoes: tuple[QuestaoImpressa, ...]  # abertas primeiro
    dados: DadosFolha
    texto_qr: str

    @property
    def gabarito(self) -> str:
        return self.dados.gabarito

    @property
    def abertas(self) -> tuple[QuestaoImpressa, ...]:
        return tuple(q for q in self.questoes if q.tipo == E.ABERTA)

    @property
    def fechadas(self) -> tuple[QuestaoImpressa, ...]:
        return tuple(q for q in self.questoes if q.tipo != E.ABERTA)


def base_da_questao(q: Questao, alternativas: list[Alternativa], fixa: bool = False, id_=None) -> E.QuestaoBase:
    """Converte a questão do banco na estrutura que o núcleo embaralha."""
    col_a = [a for a in alternativas if a.coluna == 0]
    col_b = [a for a in alternativas if a.coluna == 1]
    ordem_b = [a.ordem for a in col_b]
    return E.QuestaoBase(
        id=id_ if id_ is not None else q.id,
        alternativas=tuple(
            E.AlternativaBase(a.id, correta=a.correta, fixa=a.fixa) for a in alternativas
        ) if q.tipo in (E.MULTIPLA, E.VF) else (),
        embaralhar_alternativas=q.embaralhar_alternativas,
        fixa=fixa,
        tipo=q.tipo,
        itens=tuple(
            E.ItemBase(a.id, ordem_b.index(a.par) if q.tipo == E.ASSOCIACAO and a.par in ordem_b else None)
            for a in col_a
        ) if q.tipo in (E.ASSOCIACAO, E.ORDENACAO) else (),
        opcoes=tuple(a.id for a in col_b) if q.tipo == E.ASSOCIACAO else (),
    )


def necessidades_folha(sessao: Session, questao_ids: list[int]) -> tuple[int, int]:
    """(linhas de bolhas, bolhas por linha) que estas questões ocupam na folha."""
    linhas, bolhas = 0, 0
    for qid in questao_ids:
        q = sessao.get(Questao, qid)
        base = base_da_questao(q, alternativas_de(sessao, qid))
        linhas += len(base.linhas(MAX_ALTERNATIVAS))
        bolhas = max(bolhas, base.bolhas())
    return linhas, max(MIN_ALTERNATIVAS, min(bolhas or 5, MAX_ALTERNATIVAS))


def alternativas_necessarias(sessao: Session, questao_ids: list[int]) -> int:
    """Bolhas por linha na folha: o maior número entre as questões."""
    return necessidades_folha(sessao, questao_ids)[1]


def validar_prova(sessao: Session, prova: Prova) -> None:
    itens = questoes_da_prova(sessao, prova.id)
    if not itens:
        raise ErroProva("A prova não tem questões.")
    if all(q.tipo == E.ABERTA for _, q in itens):
        raise ErroProva("A prova precisa de pelo menos uma questão de marcar no gabarito.")
    linhas, _ = necessidades_folha(sessao, [q.id for _, q in itens])
    cap = L.capacidade(prova.alternativas)
    if linhas > cap:
        raise ErroProva(
            f"A folha comporta no máximo {cap} linhas de bolhas com {prova.alternativas} "
            f"alternativas; esta prova precisa de {linhas}."
        )
    for pq, q in itens:
        alts = alternativas_de(sessao, q.id)
        base = base_da_questao(q, alts)
        if base.bolhas() > prova.alternativas:
            raise ErroProva(
                f"A questão #{q.id} precisa de {base.bolhas()} bolhas por linha "
                f"({len(alts)} alternativas); a folha desta prova tem {prova.alternativas}."
            )
        try:
            E.validar_questao(base_da_questao(q, alts), prova.alternativas)
        except ValueError as erro:
            raise ErroProva(f"A questão #{q.id} ({TIPO_NOME.get(q.tipo, q.tipo)}) está incompleta: "
                            f"{str(erro).split(': ', 1)[-1]}.") from erro
    if prova.turma_id is not None and not alunos_de(sessao, prova.turma_id):
        raise ErroProva("A turma escolhida não tem alunos.")


def montar_folhas(sessao: Session, prova: Prova, paginar: bool = True) -> list[Folha]:
    """Gera todas as versões da prova: uma por aluno da turma, ou ``prova.versoes``.

    Com ``paginar`` e questões embaralhadas, a ordem das questões fechadas de cada versão é
    ajustada para evitar espaços grandes em branco no caderno (``pdf/paginacao.py``). O
    resultado é determinístico: o PDF, o gabarito do professor e a página da prova coincidem.
    """
    folhas = _montar_folhas(sessao, prova, {})
    if not (paginar and prova.embaralhar_questoes):
        return folhas
    from .pdf.paginacao import ordens_sem_vazios  # o pdf importa este módulo

    fixas = {q.id for pq, q in questoes_da_prova(sessao, prova.id) if pq.fixa}
    ordens = ordens_sem_vazios(prova, folhas, fixas)
    return _montar_folhas(sessao, prova, ordens) if ordens else folhas


def _montar_folhas(sessao: Session, prova: Prova, ordens: dict[int, list[int]]) -> list[Folha]:
    """``ordens``: versão → ids das questões fechadas na ordem desejada."""
    validar_prova(sessao, prova)
    itens = questoes_da_prova(sessao, prova.id)
    alternativas = {q.id: alternativas_de(sessao, q.id) for _, q in itens}
    bases = [base_da_questao(q, alternativas[q.id], pq.fixa, pq.id) for pq, q in itens]
    por_pq = {pq.id: (pq, q) for pq, q in itens}
    turma = sessao.get(Turma, prova.turma_id) if prova.turma_id else None
    alunos: list[Aluno | None] = alunos_de(sessao, turma.id) if turma else [None] * prova.versoes

    seed = bytes.fromhex(prova.seed)
    pid = bytes.fromhex(prova.prova_id)
    chave = derivar_chave(prova.chave, pid)
    alt_por_id = {a.id: a for lista in alternativas.values() for a in lista}
    abertas_pesos = tuple(pq.peso for pq, q in itens if q.tipo == E.ABERTA)
    indice_por_questao = {q.id: i for i, (pq, q) in enumerate(itens)}

    folhas: list[Folha] = []
    for numero, aluno in enumerate(alunos, start=1):
        ordem = ordens.get(numero)
        indices = [indice_por_questao[qid] for qid in ordem] if ordem else None
        versao = E.gerar_versao(bases, seed, numero, prova.alternativas, prova.embaralhar_questoes, indices)
        impressas = []
        for pos, qv in enumerate(versao.questoes, start=1):
            pq, q = por_pq[qv.id]
            n_linhas = len(qv.respostas)
            rotulos = (str(pos),) if n_linhas == 1 else tuple(f"{pos}{chr(97 + k)}" for k in range(n_linhas))
            impressas.append(QuestaoImpressa(
                pos, q, tuple(alt_por_id[i] for i in qv.alternativas), pq.peso,
                tuple(alt_por_id[i] for i in qv.itens), tuple(alt_por_id[i] for i in qv.opcoes),
                rotulos if n_linhas else (),
            ))
        pesos = tuple(por_pq[qv.id][0].peso for qv in versao.fechadas)
        tipos = versao.tipos_linha
        lpq = versao.linhas_por_questao
        dados = DadosFolha(
            versao=numero,
            alternativas=prova.alternativas,
            gabarito=versao.gabarito,
            ordem_original=versao.ordem_original,
            nota_maxima=prova.nota_maxima,
            pesos=pesos if any(p != 1 for p in pesos) else None,
            nome=aluno.nome if aluno else None,
            turma=turma.nome if turma else None,
            tipos_linha=None if set(tipos) <= {LINHA_LETRAS} else tipos,
            linhas_por_questao=None if all(u == 1 for u in lpq) else lpq,
            abertas=abertas_pesos or None,
        )
        folhas.append(Folha(numero, aluno, turma, tuple(impressas), dados, codificar(dados, chave, pid)))
    return folhas


def resposta_legivel(qi: QuestaoImpressa, letras_linhas: str) -> str:
    """Gabarito de uma questão fechada como o aluno marca: ``B``, ``V``, ``2 1 3``."""
    if qi.tipo == E.VF:
        return {"A": "V", "B": "F"}.get(letras_linhas, letras_linhas)
    if qi.tipo in (E.ASSOCIACAO, E.ORDENACAO):
        return " ".join(str("ABCDEF".index(c) + 1) if c in "ABCDEF" else c for c in letras_linhas)
    return letras_linhas


def gabarito_legivel(folha: Folha) -> list[tuple[int, str]]:
    """(número no caderno, resposta) de cada questão fechada da folha."""
    resultado, inicio = [], 0
    for qi in folha.fechadas:
        n = len(qi.linhas)
        resultado.append((qi.numero, resposta_legivel(qi, folha.gabarito[inicio:inicio + n])))
        inicio += n
    return resultado


def info_questao(q: Questao, alternativas: list[Alternativa]) -> dict:
    """Resumo para as telas: tipo, descrição curta e o espaço que ocupa na folha."""
    base = base_da_questao(q, alternativas)
    if q.tipo == E.MULTIPLA:
        resumo = f"{len(alternativas)} alternativas"
    elif q.tipo == E.VF:
        resumo = "V ou F"
    elif q.tipo == E.ASSOCIACAO:
        resumo = f"{len(base.itens)} itens × {len(base.opcoes)} opções"
    elif q.tipo == E.ORDENACAO:
        resumo = f"{len(base.itens)} itens"
    else:
        resumo = "resposta no caderno"
    return {
        "tipo": q.tipo,
        "nome": TIPO_NOME.get(q.tipo, q.tipo),
        "resumo": resumo,
        "linhas": len(base.linhas(MAX_ALTERNATIVAS)),
        "bolhas": base.bolhas(),
    }
