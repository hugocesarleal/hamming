# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Banco de dados local (SQLite): turmas, alunos, questões e provas."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Field, Session, SQLModel, create_engine, select


def _agora() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


class Turma(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    nome: str
    criada_em: datetime = Field(default_factory=_agora)


class Aluno(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    turma_id: int = Field(foreign_key="turma.id", index=True, ondelete="CASCADE")
    nome: str
    numero: int | None = None  # número da chamada


class Questao(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    enunciado: str
    #: Se verdadeiro, o enunciado e as alternativas são interpretados como marcação Typst
    #: ($x^2$ para fórmulas, *negrito*, `código`).
    markup: bool = False
    imagem: str | None = None  # nome do arquivo em pasta_imagens()
    embaralhar_alternativas: bool = True
    tags: str = ""  # separadas por vírgula
    criada_em: datetime = Field(default_factory=_agora)


class Alternativa(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    questao_id: int = Field(foreign_key="questao.id", index=True, ondelete="CASCADE")
    ordem: int
    texto: str
    correta: bool = False
    fixa: bool = False


class Prova(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    prova_id: str = Field(index=True, unique=True)  # 16 hex, vai em claro no QR
    titulo: str
    disciplina: str = ""
    professor: str = ""
    data: date | None = None
    instrucoes: str = ""
    turma_id: int | None = Field(default=None, foreign_key="turma.id", ondelete="SET NULL")
    versoes: int = 1  # usado quando não há turma
    seed: str  # 32 hex
    chave: str  # chave da prova (o professor digita no celular)
    alternativas: int = 5  # bolhas por questão na folha
    nota_maxima: float = 10.0
    embaralhar_questoes: bool = True
    criada_em: datetime = Field(default_factory=_agora)


class ProvaQuestao(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    prova_id: int = Field(foreign_key="prova.id", index=True, ondelete="CASCADE")
    questao_id: int = Field(foreign_key="questao.id", ondelete="RESTRICT")
    ordem: int
    peso: float = 1.0
    fixa: bool = False


class Preferencia(SQLModel, table=True):
    chave: str = Field(primary_key=True)
    valor: str


@event.listens_for(Engine, "connect")
def _ativar_chaves_estrangeiras(conexao, _registro) -> None:  # pragma: no cover - trivial
    cursor = conexao.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def criar_engine(caminho: Path | str):
    url = "sqlite://" if str(caminho) == ":memory:" else f"sqlite:///{caminho}"
    kwargs = {"connect_args": {"check_same_thread": False}}
    if str(caminho) == ":memory:":
        from sqlalchemy.pool import StaticPool

        kwargs["poolclass"] = StaticPool
    engine = create_engine(url, **kwargs)
    SQLModel.metadata.create_all(engine)
    return engine


def sessoes(engine) -> Iterator[Session]:
    with Session(engine) as sessao:
        yield sessao


def preferencia(sessao: Session, chave: str, padrao: str) -> str:
    item = sessao.get(Preferencia, chave)
    return item.valor if item else padrao


def salvar_preferencia(sessao: Session, chave: str, valor: str) -> None:
    item = sessao.get(Preferencia, chave) or Preferencia(chave=chave, valor=valor)
    item.valor = valor
    sessao.add(item)
    sessao.commit()


def alternativas_de(sessao: Session, questao_id: int) -> list[Alternativa]:
    return list(
        sessao.exec(
            select(Alternativa).where(Alternativa.questao_id == questao_id).order_by(Alternativa.ordem)
        )
    )


def alunos_de(sessao: Session, turma_id: int) -> list[Aluno]:
    """Alunos na ordem da chamada (número, depois nome)."""
    alunos = list(sessao.exec(select(Aluno).where(Aluno.turma_id == turma_id)))
    return sorted(alunos, key=lambda a: (a.numero is None, a.numero or 0, a.nome.casefold()))


def questoes_da_prova(sessao: Session, prova_id: int) -> list[tuple[ProvaQuestao, Questao]]:
    linhas = sessao.exec(
        select(ProvaQuestao, Questao)
        .where(ProvaQuestao.prova_id == prova_id, ProvaQuestao.questao_id == Questao.id)
        .order_by(ProvaQuestao.ordem)
    )
    return list(linhas)
