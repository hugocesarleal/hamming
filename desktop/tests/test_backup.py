# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Backup das questões no GitHub, contra um GitHub falso em memória (a mesma API REST)."""

import base64
import hashlib
import json
import re

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from conftest import criar_questao
from hamming.backup import ClienteGitHub, ErroArquivo, ErroGitHub, backup_zip, fazer_backup, ler_zip, restaurar, restaurar_arquivos
from hamming.db import EtiquetaCor, Prova, ProvaQuestao, Questao, Turma, criar_engine
from hamming.servicos import montar_folhas
from hamming.web.app import criar_app


class GitHubFalso:
    """Só o que o Hamming usa: repositório, refs, commits, árvores, blobs e contents."""

    def __init__(self, privado=True, token="tok"):
        self.privado, self.token = privado, token
        self.objetos: dict[str, dict] = {}
        self.ramo: str | None = None  # sha do commit do main (None = repositório vazio)
        self.commits = 0

    def _guardar(self, obj) -> str:
        sha = hashlib.sha1(json.dumps(obj, sort_keys=True).encode()).hexdigest()
        self.objetos[sha] = obj
        return sha

    def _blob(self, conteudo: bytes) -> str:
        sha = hashlib.sha1(b"blob %d\0" % len(conteudo) + conteudo).hexdigest()
        self.objetos[sha] = {"blob": base64.b64encode(conteudo).decode()}
        return sha

    def _commit(self, arvore: dict, mensagem: str, pais: list) -> str:
        tree = self._guardar({"tree": arvore})
        self.commits += 1
        return self._guardar({"commit": {"tree": tree, "pais": pais, "msg": mensagem, "n": self.commits}})

    def arquivos(self) -> dict[str, bytes]:
        if not self.ramo:
            return {}
        arv = self.objetos[self.objetos[self.ramo]["commit"]["tree"]]["tree"]
        return {p: base64.b64decode(self.objetos[s]["blob"]) for p, s in arv.items()}

    def __call__(self, metodo, url, corpo, cab):
        if cab.get("Authorization") != f"Bearer {self.token}":
            return 401, {"message": "Bad credentials"}
        m = re.match(r"https://api\.github\.com/repos/eu/q(/.*)?$", url.split("?")[0])
        if not m:
            return 404, {"message": "Not Found"}
        rota = m.group(1) or ""
        if rota == "" and metodo == "GET":
            return 200, {"private": self.privado, "default_branch": "main"}
        if rota == "/git/ref/heads/main":
            return (409, {"message": "Git Repository is empty."}) if not self.ramo else (200, {"object": {"sha": self.ramo}})
        if rota == "/contents/README.md" and metodo == "PUT":
            self.ramo = self._commit({"README.md": self._blob(base64.b64decode(corpo["content"]))}, corpo["message"], [])
            return 201, {}
        if rota.startswith("/git/commits/"):
            c = self.objetos[rota.rsplit("/", 1)[1]]["commit"]
            return 200, {"sha": rota.rsplit("/", 1)[1], "tree": {"sha": c["tree"]}}
        if rota.startswith("/git/trees/") and metodo == "GET":
            arv = self.objetos[rota.rsplit("/", 1)[1]]["tree"]
            return 200, {"tree": [{"path": p, "type": "blob", "sha": s} for p, s in arv.items()]}
        if rota.startswith("/git/blobs/") and metodo == "GET":
            return 200, {"content": self.objetos[rota.rsplit("/", 1)[1]]["blob"], "encoding": "base64"}
        if rota == "/git/blobs" and metodo == "POST":
            return 201, {"sha": self._blob(base64.b64decode(corpo["content"]))}
        if rota == "/git/trees" and metodo == "POST":
            arv = dict(self.objetos[corpo["base_tree"]]["tree"])
            for e in corpo["tree"]:
                if e["sha"] is None:
                    arv.pop(e["path"], None)
                else:
                    arv[e["path"]] = e["sha"]
            return 201, {"sha": self._guardar({"tree": arv})}
        if rota == "/git/commits" and metodo == "POST":
            self.commits += 1
            return 201, {"sha": self._guardar({"commit": {"tree": corpo["tree"], "pais": corpo["parents"],
                                                           "msg": corpo["message"], "n": self.commits}})}
        if rota == "/git/refs/heads/main" and metodo == "PATCH":
            self.ramo = corpo["sha"]
            return 200, {}
        return 404, {"message": f"rota não simulada: {metodo} {rota}"}


@pytest.fixture(autouse=True)
def dados_temporarios(tmp_path, monkeypatch):
    monkeypatch.setenv("HAMMING_DADOS", str(tmp_path / "dados"))


def test_backup_espelha_e_restaurar_traz_so_o_que_falta(sessao, tmp_path):
    gh = GitHubFalso()
    cliente = ClienteGitHub("tok", "eu/q", gh)
    q1 = criar_questao(sessao, r"Quanto vale \(\frac{1}{2}\)?", tags="frações")
    criar_questao(sessao, "Capital do Brasil?")

    r = fazer_backup(sessao, cliente)
    assert r.questoes == 2 and r.mudancas == 3  # o README já veio no primeiro commit
    arquivos = gh.arquivos()
    assert sorted(arquivos) == ["README.md", "etiquetas.json", "questoes/00001.json", "questoes/00002.json"]
    d = json.loads(arquivos["questoes/00001.json"])
    assert d["enunciado"] == r"Quanto vale \(\frac{1}{2}\)?" and d["tags"] == "frações" and len(d["alternativas"]) == 4

    commits = gh.commits
    assert fazer_backup(sessao, cliente).mudancas == 0  # nada mudou: nenhum commit novo
    assert gh.commits == commits

    sessao.delete(q1)
    sessao.commit()
    assert fazer_backup(sessao, cliente).mudancas == 1  # apagada aqui, apagada lá
    assert "questoes/00001.json" not in gh.arquivos()

    # outro computador: banco vazio, traz tudo; trazer de novo não duplica
    outro = Session(criar_engine(":memory:"))
    criar_questao(outro, "Capital do Brasil?")  # já existia lá
    criar_questao(outro, "Questão só do outro PC")
    r = restaurar(outro, cliente)
    assert (r.questoes, r.novas, r.repetidas) == (1, 0, 1)
    gh2 = GitHubFalso()
    fazer_backup(outro, ClienteGitHub("tok", "eu/q", gh2))
    terceiro = Session(criar_engine(":memory:"))
    r = restaurar(terceiro, ClienteGitHub("tok", "eu/q", gh2))
    assert r.novas == 2
    assert restaurar(terceiro, ClienteGitHub("tok", "eu/q", gh2)).novas == 0
    textos = sorted(q.enunciado for q in terceiro.exec(select(Questao)).all())
    assert textos == ["Capital do Brasil?", "Questão só do outro PC"]


def test_erros_com_mensagem_clara(sessao):
    with pytest.raises(ErroGitHub, match="privado"):
        ClienteGitHub("tok", "eu/q", GitHubFalso(privado=False)).conferir()
    with pytest.raises(ErroGitHub, match="[Tt]oken"):
        ClienteGitHub("errado", "eu/q", GitHubFalso()).conferir()
    with pytest.raises(ErroGitHub, match="não encontrado"):
        ClienteGitHub("tok", "eu/outro", GitHubFalso()).conferir()
    with pytest.raises(ErroGitHub, match="usuario/nome"):
        ClienteGitHub("tok", "só-um-nome", GitHubFalso())


def test_telas_do_backup(engine):
    gh = GitHubFalso()
    app = criar_app(engine)
    app.state.transporte_github = gh
    cliente = TestClient(app)
    assert "Conectar ao GitHub" in cliente.get("/backup").text

    r = cliente.post("/backup/conectar", data={"repo": "https://github.com/eu/q.git", "token": "tok"})
    assert "Conectado ao repositório privado eu/q" in r.text
    cliente.post("/questoes/nova", data={"enunciado": "Pergunta 1", "alt_0": "a", "alt_1": "b", "correta": "0"})
    r = cliente.post("/backup/enviar")
    assert "Backup concluído: 1 questão" in r.text and "último backup" in r.text
    assert "já está atualizado" in cliente.post("/backup/enviar").text
    assert "Nenhum item novo" in cliente.post("/backup/restaurar").text

    gh.token = "outro"  # token expirou
    assert "Token recusado" in cliente.post("/backup/enviar").text
    r = cliente.post("/backup/desconectar")
    assert "Conectar ao GitHub" in r.text


def test_backup_completo_traz_provas_que_reimprimem_iguais(sessao, prova_pronta):
    prova_pronta.tags = "bimestre 1"
    prova_pronta.disciplina = "Física"
    sessao.add(prova_pronta)
    pq = sessao.exec(select(ProvaQuestao).where(ProvaQuestao.prova_id == prova_pronta.id, ProvaQuestao.ordem == 2)).one()
    pq.peso, pq.fixa = 2.0, True
    sessao.add(pq)
    sessao.add(EtiquetaCor(chave="bimestre 1", cor="#123456"))
    sessao.commit()
    antes = [(f.dados, f.aluno.nome) for f in montar_folhas(sessao, prova_pronta)]

    dados = backup_zip(sessao)
    outro = Session(criar_engine(":memory:"))
    criar_questao(outro, "Questão 3", correta=3)  # já existia lá: não duplica
    r = restaurar_arquivos(outro, ler_zip(dados))
    assert (r.novas, r.repetidas, r.provas, r.turmas) == (5, 1, 1, 1)
    assert r.resumo() == "5 questões, 1 prova e 1 turma"
    p = outro.exec(select(Prova)).one()
    assert (p.prova_id, p.chave, p.seed, p.tags, p.disciplina) == (
        prova_pronta.prova_id, prova_pronta.chave, prova_pronta.seed, "bimestre 1", "Física")
    assert [(f.dados, f.aluno.nome) for f in montar_folhas(outro, p)] == antes  # mesmas versões e gabaritos
    assert outro.get(EtiquetaCor, "bimestre 1").cor == "#123456"
    # trazer de novo não duplica nada
    r = restaurar_arquivos(outro, ler_zip(dados))
    assert (r.novas, r.provas, r.turmas) == (0, 0, 0) and r.resumo() == ""

    # sem as turmas: a prova vem como folhas sem nome
    terceiro = Session(criar_engine(":memory:"))
    r = restaurar_arquivos(terceiro, ler_zip(backup_zip(sessao, turmas=False)))
    assert (r.provas, r.turmas) == (1, 0)
    assert terceiro.exec(select(Prova)).one().turma_id is None and not terceiro.exec(select(Turma)).all()

    with pytest.raises(ErroArquivo):
        ler_zip(b"isto nao e zip")


def test_backup_completo_pelo_github(sessao, prova_pronta):
    gh = GitHubFalso()
    cliente = ClienteGitHub("tok", "eu/q", gh)
    fazer_backup(sessao, cliente)
    assert "provas/00001.json" in gh.arquivos() and "turmas/00001.json" in gh.arquivos()
    fazer_backup(sessao, cliente, turmas=False)  # desmarcou as turmas: saem do GitHub
    assert "turmas/00001.json" not in gh.arquivos()
    outro = Session(criar_engine(":memory:"))
    r = restaurar(outro, cliente)
    assert (r.novas, r.provas) == (6, 1)


def test_backup_em_arquivo_pela_tela(engine):
    cliente = TestClient(criar_app(engine))
    cliente.post("/questoes/nova", data={"enunciado": "Pergunta 1", "alt_0": "a", "alt_1": "b", "correta": "0"})
    r = cliente.get("/backup/arquivo")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    assert "hamming-backup-" in r.headers["content-disposition"]
    r2 = cliente.post("/backup/arquivo", files={"arquivo": ("b.zip", r.content, "application/zip")})
    assert "Nenhum item novo" in r2.text
    r3 = cliente.post("/backup/arquivo", files={"arquivo": ("b.zip", b"lixo", "application/zip")})
    assert "não é um backup" in r3.text
    cliente.post("/backup/opcoes", data={})
    assert "fora do backup" in cliente.get("/backup").text
