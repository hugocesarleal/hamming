# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Regras do app do PC: criar provas e montar as versões de cada folha."""

from __future__ import annotations

from dataclasses import dataclass

from sqlmodel import Session

from .core import layout as L
from .core.embaralhamento import (
    AlternativaBase,
    QuestaoBase,
    gerar_versao,
    nova_seed,
)
from .core.qr import DadosFolha, codificar, derivar_chave, novo_prova_id, sugerir_senha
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


@dataclass(frozen=True)
class QuestaoImpressa:
    numero: int  # posição na folha (1-based)
    questao: Questao
    alternativas: tuple[Alternativa, ...]  # na ordem desta versão
    peso: float


@dataclass(frozen=True)
class Folha:
    """Tudo o que é preciso para imprimir o caderno e a folha de um aluno/versão."""

    versao: int
    aluno: Aluno | None
    turma: Turma | None
    questoes: tuple[QuestaoImpressa, ...]
    dados: DadosFolha
    texto_qr: str

    @property
    def gabarito(self) -> str:
        return self.dados.gabarito


def validar_prova(sessao: Session, prova: Prova) -> None:
    itens = questoes_da_prova(sessao, prova.id)
    if not itens:
        raise ErroProva("A prova não tem questões.")
    cap = L.capacidade(prova.alternativas)
    if len(itens) > cap:
        raise ErroProva(
            f"A folha comporta no máximo {cap} questões com {prova.alternativas} alternativas."
        )
    for pq, q in itens:
        alts = alternativas_de(sessao, q.id)
        if not 2 <= len(alts) <= prova.alternativas:
            raise ErroProva(
                f"A questão #{q.id} tem {len(alts)} alternativas; a folha desta prova tem "
                f"{prova.alternativas}."
            )
        if sum(a.correta for a in alts) != 1:
            raise ErroProva(f"A questão #{q.id} precisa ter exatamente uma alternativa correta.")
    if prova.turma_id is not None and not alunos_de(sessao, prova.turma_id):
        raise ErroProva("A turma escolhida não tem alunos.")


def montar_folhas(sessao: Session, prova: Prova) -> list[Folha]:
    """Gera todas as versões da prova: uma por aluno da turma, ou ``prova.versoes``."""
    validar_prova(sessao, prova)
    itens = questoes_da_prova(sessao, prova.id)
    alternativas = {q.id: alternativas_de(sessao, q.id) for _, q in itens}
    bases = [
        QuestaoBase(
            id=pq.id,
            alternativas=tuple(
                AlternativaBase(a.id, correta=a.correta, fixa=a.fixa) for a in alternativas[q.id]
            ),
            embaralhar_alternativas=q.embaralhar_alternativas,
            fixa=pq.fixa,
        )
        for pq, q in itens
    ]
    turma = sessao.get(Turma, prova.turma_id) if prova.turma_id else None
    alunos: list[Aluno | None] = alunos_de(sessao, turma.id) if turma else [None] * prova.versoes

    seed = bytes.fromhex(prova.seed)
    pid = bytes.fromhex(prova.prova_id)
    chave = derivar_chave(prova.chave, pid)
    pesos_originais = [pq.peso for pq, _ in itens]
    usa_pesos = any(p != 1 for p in pesos_originais)
    alt_por_id = {a.id: a for lista in alternativas.values() for a in lista}

    folhas: list[Folha] = []
    for numero, aluno in enumerate(alunos, start=1):
        versao = gerar_versao(bases, seed, numero, prova.alternativas, prova.embaralhar_questoes)
        impressas = []
        for pos, qv in enumerate(versao.questoes, start=1):
            pq, q = itens[qv.numero_original - 1]
            impressas.append(
                QuestaoImpressa(pos, q, tuple(alt_por_id[i] for i in qv.alternativas), pq.peso)
            )
        dados = DadosFolha(
            versao=numero,
            alternativas=prova.alternativas,
            gabarito=versao.gabarito,
            ordem_original=versao.ordem_original,
            nota_maxima=prova.nota_maxima,
            pesos=tuple(pesos_originais[o - 1] for o in versao.ordem_original) if usa_pesos else None,
            nome=aluno.nome if aluno else None,
            turma=turma.nome if turma else None,
        )
        folhas.append(Folha(numero, aluno, turma, tuple(impressas), dados, codificar(dados, chave, pid)))
    return folhas


def alternativas_necessarias(sessao: Session, questao_ids: list[int]) -> int:
    """Bolhas por questão na folha: o maior número de alternativas entre as questões."""
    maior = max((len(alternativas_de(sessao, i)) for i in questao_ids), default=5)
    return max(2, min(maior, 6))
