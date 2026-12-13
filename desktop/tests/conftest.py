# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
import pytest
from sqlmodel import Session

from hamming.db import Aluno, Alternativa, ProvaQuestao, Questao, Turma, criar_engine
from hamming.servicos import nova_prova


@pytest.fixture
def engine():
    return criar_engine(":memory:")


@pytest.fixture
def sessao(engine):
    with Session(engine) as s:
        yield s


def criar_questao(sessao, enunciado, n=4, correta=0, **kw):
    q = Questao(enunciado=enunciado, **kw)
    sessao.add(q)
    sessao.commit()
    for j in range(n):
        sessao.add(Alternativa(questao_id=q.id, ordem=j, texto=f"{enunciado} — alternativa {j}", correta=j == correta))
    sessao.commit()
    return q


@pytest.fixture
def prova_pronta(sessao):
    """Turma com 3 alunos e uma prova de 6 questões de 4 alternativas."""
    turma = Turma(nome="1º A")
    sessao.add(turma)
    sessao.commit()
    for i, nome in enumerate(["Ana Souza", "Bruno Lima", "Carla Dias"], start=1):
        sessao.add(Aluno(turma_id=turma.id, nome=nome, numero=i))
    questoes = [criar_questao(sessao, f"Questão {k}", correta=k % 4) for k in range(6)]
    prova = nova_prova(titulo="Avaliação 1", turma_id=turma.id, alternativas=4)
    sessao.add(prova)
    sessao.commit()
    for ordem, q in enumerate(questoes):
        sessao.add(ProvaQuestao(prova_id=prova.id, questao_id=q.id, ordem=ordem))
    sessao.commit()
    return prova
