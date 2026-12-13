# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Cópia do banco de questões num repositório privado do GitHub.

O repositório guarda uma questão por arquivo JSON (``questoes/00012.json``) e as imagens
(``imagens/``). Cada backup é um commit só, feito pela API REST do GitHub (sem precisar do
git instalado). Turmas e alunos não vão: são dados pessoais e ficam só no PC.

- ``fazer_backup``: espelha o banco deste PC no repositório (o que foi apagado aqui sai de
  lá também; o histórico do git guarda as versões antigas).
- ``restaurar``: traz do repositório as questões que ainda não existem neste PC,
  reconhecidas pela ``impressao`` (resumo do conteúdo), sem duplicar.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from sqlmodel import Session, select

from .config import pasta_imagens
from .db import Alternativa, Questao, alternativas_de

API = "https://api.github.com"
FORMATO = "hamming-questao/1"
PASTA_QUESTOES = "questoes/"
PASTA_IMAGENS = "imagens/"
REPO_VALIDO = re.compile(r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")

README = """# Banco de questões do Hamming

Cópia de segurança feita pelo Hamming. Cada arquivo em `questoes/` é uma questão (JSON) e
`imagens/` guarda as imagens usadas por elas. Para trazer de volta, use **Backup no GitHub →
Trazer do GitHub** no Hamming.

Mantenha este repositório **privado**: ele tem as respostas certas das questões.
"""

#: (método, url, corpo JSON ou None, cabeçalhos) → (status HTTP, resposta JSON)
Transporte = Callable[[str, str, dict | None, dict], tuple[int, object]]


class ErroGitHub(RuntimeError):
    """Problema ao falar com o GitHub, com mensagem para o professor."""


def _http(metodo: str, url: str, corpo: dict | None, cabecalhos: dict) -> tuple[int, object]:
    dados = json.dumps(corpo).encode() if corpo is not None else None
    pedido = urllib.request.Request(url, data=dados, method=metodo, headers=cabecalhos)
    try:
        with urllib.request.urlopen(pedido, timeout=30) as r:
            texto = r.read()
            return r.status, json.loads(texto) if texto else {}
    except urllib.error.HTTPError as erro:
        texto = erro.read()
        try:
            return erro.code, json.loads(texto) if texto else {}
        except ValueError:
            return erro.code, {"message": texto.decode(errors="replace")}
    except (urllib.error.URLError, TimeoutError) as erro:
        raise ErroGitHub("Não consegui falar com o GitHub. Confira a conexão com a internet.") from erro


def _sha_git(conteudo: bytes) -> str:
    """O mesmo identificador que o git dá a um arquivo (para não reenviar o que não mudou)."""
    return hashlib.sha1(b"blob %d\0" % len(conteudo) + conteudo).hexdigest()


class ClienteGitHub:
    def __init__(self, token: str, repo: str, transporte: Transporte | None = None):
        if not REPO_VALIDO.match(repo or ""):
            raise ErroGitHub("Escreva o repositório como dono/nome, por exemplo hugoleal/questoes.")
        if not (token or "").strip():
            raise ErroGitHub("Cole o token de acesso do GitHub.")
        self.token = token.strip()
        self.repo = repo
        self._enviar = transporte or _http

    def _api(self, metodo: str, caminho: str, corpo: dict | None = None, aceitar: tuple[int, ...] = ()) -> tuple[int, dict]:
        cabecalhos = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Hamming",
        }
        if corpo is not None:
            cabecalhos["Content-Type"] = "application/json"
        status, resposta = self._enviar(metodo, f"{API}{caminho}", corpo, cabecalhos)
        if status < 300 or status in aceitar:
            return status, resposta if isinstance(resposta, dict) else {"itens": resposta}
        if status == 401:
            raise ErroGitHub("O GitHub recusou o token. Ele pode ter expirado: gere outro e cole aqui.")
        if status == 404:
            raise ErroGitHub(f"Não encontrei o repositório {self.repo}, ou o token não tem acesso a ele.")
        if status == 403:
            raise ErroGitHub("O token não tem permissão para gravar neste repositório "
                             "(precisa de “Contents: Read and write”).")
        mensagem = resposta.get("message", "") if isinstance(resposta, dict) else ""
        raise ErroGitHub(f"O GitHub respondeu com erro {status}. {mensagem}".strip())

    # ------------------------------------------------------------------ leitura
    def conferir(self) -> dict:
        """Dados do repositório; recusa repositório público."""
        _, info = self._api("GET", f"/repos/{self.repo}")
        if not info.get("private"):
            raise ErroGitHub(f"O repositório {self.repo} é público. Use um repositório privado: "
                             "as questões têm as respostas certas.")
        return info

    def _ramo(self) -> str:
        return self.conferir().get("default_branch") or "main"

    def _cabeca(self, ramo: str) -> str | None:
        status, ref = self._api("GET", f"/repos/{self.repo}/git/ref/heads/{ramo}", aceitar=(404, 409))
        return None if status in (404, 409) else ref["object"]["sha"]

    def _arvore(self, commit: str) -> dict[str, str]:
        _, c = self._api("GET", f"/repos/{self.repo}/git/commits/{commit}")
        _, arv = self._api("GET", f"/repos/{self.repo}/git/trees/{c['tree']['sha']}?recursive=1")
        return {i["path"]: i["sha"] for i in arv.get("tree", []) if i.get("type") == "blob"}

    def ler(self, filtro: Callable[[str], bool] = lambda p: True) -> dict[str, bytes]:
        cabeca = self._cabeca(self._ramo())
        if cabeca is None:
            return {}
        arquivos = {}
        for caminho, sha in self._arvore(cabeca).items():
            if filtro(caminho):
                _, blob = self._api("GET", f"/repos/{self.repo}/git/blobs/{sha}")
                arquivos[caminho] = base64.b64decode(blob["content"])
        return arquivos

    # ------------------------------------------------------------------ escrita
    def espelhar(self, arquivos: dict[str, bytes], pastas: tuple[str, ...], mensagem: str) -> int:
        """Grava ``arquivos`` num commit; apaga o que sobrar em ``pastas``. Devolve quantos mudaram."""
        ramo = self._ramo()
        cabeca = self._cabeca(ramo)
        if cabeca is None:  # repositório vazio: a API de árvores precisa de um primeiro commit
            self._api("PUT", f"/repos/{self.repo}/contents/README.md", {
                "message": "Início do backup do Hamming",
                "content": base64.b64encode(README.encode()).decode(),
                "branch": ramo,
            })
            cabeca = self._cabeca(ramo)
        existentes = self._arvore(cabeca)
        entradas = []
        for caminho, conteudo in sorted(arquivos.items()):
            if existentes.get(caminho) == _sha_git(conteudo):
                continue
            _, blob = self._api("POST", f"/repos/{self.repo}/git/blobs",
                                {"content": base64.b64encode(conteudo).decode(), "encoding": "base64"})
            entradas.append({"path": caminho, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        for caminho in sorted(existentes):
            if caminho.startswith(pastas) and caminho not in arquivos:
                entradas.append({"path": caminho, "mode": "100644", "type": "blob", "sha": None})
        if not entradas:
            return 0
        _, c = self._api("GET", f"/repos/{self.repo}/git/commits/{cabeca}")
        _, arvore = self._api("POST", f"/repos/{self.repo}/git/trees", {"base_tree": c["tree"]["sha"], "tree": entradas})
        _, novo = self._api("POST", f"/repos/{self.repo}/git/commits",
                            {"message": mensagem, "tree": arvore["sha"], "parents": [cabeca]})
        self._api("PATCH", f"/repos/{self.repo}/git/refs/heads/{ramo}", {"sha": novo["sha"]})
        return len(entradas)


# ---------------------------------------------------------------------- questões ↔ arquivos
def impressao(q: Questao, alts: list[Alternativa]) -> str:
    """Resumo do conteúdo da questão, para reconhecer a mesma questão em outro PC."""
    base = json.dumps(
        [q.tipo, q.enunciado.strip(), sorted((a.coluna, a.ordem, a.texto.strip(), a.correta, a.par) for a in alts)],
        ensure_ascii=False, default=str,
    )
    return hashlib.sha256(base.encode()).hexdigest()[:16]


def questao_para_json(q: Questao, alts: list[Alternativa]) -> dict:
    return {
        "formato": FORMATO,
        "id": q.id,
        "impressao": impressao(q, alts),
        "tipo": q.tipo,
        "enunciado": q.enunciado,
        "markup": q.markup,
        "tags": q.tags,
        "embaralhar_alternativas": q.embaralhar_alternativas,
        "linhas_resposta": q.linhas_resposta,
        "imagem": f"{PASTA_IMAGENS}{q.imagem}" if q.imagem else None,
        "criada_em": q.criada_em.isoformat() if q.criada_em else None,
        "alternativas": [
            {"ordem": a.ordem, "texto": a.texto, "correta": a.correta, "fixa": a.fixa, "coluna": a.coluna, "par": a.par}
            for a in alts
        ],
    }


def arquivos_do_banco(sessao: Session) -> dict[str, bytes]:
    arquivos = {"README.md": README.encode()}
    for q in sessao.exec(select(Questao).order_by(Questao.id)).all():
        dados = questao_para_json(q, alternativas_de(sessao, q.id))
        arquivos[f"{PASTA_QUESTOES}{q.id:05d}.json"] = (json.dumps(dados, ensure_ascii=False, indent=2) + "\n").encode()
        if q.imagem and (pasta_imagens() / q.imagem).is_file():
            arquivos[f"{PASTA_IMAGENS}{q.imagem}"] = (pasta_imagens() / q.imagem).read_bytes()
    return arquivos


@dataclass
class Resultado:
    questoes: int
    mudancas: int = 0
    novas: int = 0
    repetidas: int = 0


def fazer_backup(sessao: Session, cliente: ClienteGitHub) -> Resultado:
    arquivos = arquivos_do_banco(sessao)
    n = sum(1 for c in arquivos if c.startswith(PASTA_QUESTOES))
    mudancas = cliente.espelhar(arquivos, (PASTA_QUESTOES, PASTA_IMAGENS), f"Backup do Hamming: {n} questões")
    return Resultado(questoes=n, mudancas=mudancas)


def restaurar(sessao: Session, cliente: ClienteGitHub) -> Resultado:
    arquivos = cliente.ler(lambda p: p.startswith((PASTA_QUESTOES, PASTA_IMAGENS)))
    conhecidas = {impressao(q, alternativas_de(sessao, q.id)) for q in sessao.exec(select(Questao)).all()}
    res = Resultado(questoes=0)
    for caminho in sorted(c for c in arquivos if c.startswith(PASTA_QUESTOES) and c.endswith(".json")):
        try:
            d = json.loads(arquivos[caminho])
        except ValueError:
            continue
        if d.get("formato") != FORMATO:
            continue
        res.questoes += 1
        if d.get("impressao") in conhecidas:
            res.repetidas += 1
            continue
        imagem = None
        if d.get("imagem") and d["imagem"] in arquivos:
            imagem = Path(d["imagem"]).name
            destino = pasta_imagens() / imagem
            if not destino.exists():
                destino.write_bytes(arquivos[d["imagem"]])
        q = Questao(
            enunciado=d["enunciado"], tipo=d.get("tipo", "multipla"), markup=bool(d.get("markup")),
            tags=d.get("tags", ""), embaralhar_alternativas=d.get("embaralhar_alternativas", True),
            linhas_resposta=d.get("linhas_resposta", 8), imagem=imagem,
        )
        sessao.add(q)
        sessao.commit()
        for a in d.get("alternativas", []):
            sessao.add(Alternativa(questao_id=q.id, ordem=a["ordem"], texto=a["texto"], correta=a.get("correta", False),
                                   fixa=a.get("fixa", False), coluna=a.get("coluna", 0), par=a.get("par")))
        sessao.commit()
        conhecidas.add(d.get("impressao"))
        res.novas += 1
    return res
