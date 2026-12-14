# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Backup completo do Hamming: num repositório privado do GitHub ou num arquivo .zip.

Os dois usam os mesmos arquivos: uma questão por JSON (``questoes/00012.json``), as imagens
(``imagens/``), as provas (``provas/``, com seed e código: reimprimem iguais), as turmas com os
alunos (``turmas/``, opcional: são dados pessoais) e as cores das etiquetas
(``etiquetas.json``). No GitHub, cada backup é um commit só, feito pela API REST (sem precisar
do git instalado).

- ``fazer_backup``: espelha o banco deste PC no repositório (o que foi apagado aqui sai de
  lá também; o histórico do git guarda as versões antigas).
- ``restaurar`` / ``restaurar_arquivos``: traz o que ainda não existe neste PC, sem duplicar.
  Questões são reconhecidas pela ``impressao`` (resumo do conteúdo), provas pelo código
  interno (``prova_id``) e turmas pelo nome.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import zipfile
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from sqlmodel import Session, select

from .config import pasta_imagens
from . import etiquetas as E_tags
from .busca import normalizar
from .db import Aluno, Alternativa, EtiquetaCor, Prova, ProvaQuestao, Questao, Turma, alternativas_de, alunos_de

API = "https://api.github.com"
FORMATO = "hamming-questao/1"
PASTA_QUESTOES = "questoes/"
PASTA_IMAGENS = "imagens/"
PASTA_PROVAS = "provas/"
PASTA_TURMAS = "turmas/"
ARQ_ETIQUETAS = "etiquetas.json"
FORMATO_PROVA = "hamming-prova/1"
FORMATO_TURMA = "hamming-turma/1"
PASTAS = (PASTA_QUESTOES, PASTA_IMAGENS, PASTA_PROVAS, PASTA_TURMAS)
REPO_VALIDO = re.compile(r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")

README = """# Backup do Hamming

Cópia de segurança feita pelo Hamming: `questoes/` (uma questão por arquivo JSON),
`imagens/`, `provas/`, `turmas/` (se você escolheu incluir) e `etiquetas.json`. Para trazer de
volta, use **Backup → Trazer** no Hamming.

Mantenha este repositório **privado**: ele tem as respostas certas das questões e os códigos
das provas.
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
        raise ErroGitHub("Não foi possível conectar ao GitHub. Verifique a conexão com a internet.") from erro


def _sha_git(conteudo: bytes) -> str:
    """O mesmo identificador que o git dá a um arquivo (para não reenviar o que não mudou)."""
    return hashlib.sha1(b"blob %d\0" % len(conteudo) + conteudo).hexdigest()


class ClienteGitHub:
    def __init__(self, token: str, repo: str, transporte: Transporte | None = None):
        if not REPO_VALIDO.match(repo or ""):
            raise ErroGitHub("Informe o repositório no formato usuario/nome.")
        if not (token or "").strip():
            raise ErroGitHub("Informe o token de acesso do GitHub.")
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
            raise ErroGitHub("Token recusado pelo GitHub. Ele pode ter expirado.")
        if status == 404:
            raise ErroGitHub(f"Repositório {self.repo} não encontrado ou sem acesso pelo token.")
        if status == 403:
            raise ErroGitHub("O token não tem permissão de escrita neste repositório "
                             "(precisa de “Contents: Read and write”).")
        mensagem = resposta.get("message", "") if isinstance(resposta, dict) else ""
        raise ErroGitHub(f"O GitHub respondeu com erro {status}. {mensagem}".strip())

    # ------------------------------------------------------------------ leitura
    def conferir(self) -> dict:
        """Dados do repositório; recusa repositório público."""
        _, info = self._api("GET", f"/repos/{self.repo}")
        if not info.get("private"):
            raise ErroGitHub(f"O repositório {self.repo} é público. Use um repositório privado, "
                             "pois o backup contém os gabaritos.")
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


def _json(dados) -> bytes:
    return (json.dumps(dados, ensure_ascii=False, indent=2) + "\n").encode()


def arquivos_do_banco(sessao: Session, turmas: bool = True) -> dict[str, bytes]:
    """Todos os arquivos do backup. Sem ``turmas``, provas de turma vão sem a turma."""
    arquivos = {"README.md": README.encode()}
    impressoes: dict[int, str] = {}
    for q in sessao.exec(select(Questao).order_by(Questao.id)).all():
        dados = questao_para_json(q, alternativas_de(sessao, q.id))
        impressoes[q.id] = dados["impressao"]
        arquivos[f"{PASTA_QUESTOES}{q.id:05d}.json"] = _json(dados)
        if q.imagem and (pasta_imagens() / q.imagem).is_file():
            arquivos[f"{PASTA_IMAGENS}{q.imagem}"] = (pasta_imagens() / q.imagem).read_bytes()
    if turmas:
        for t in sessao.exec(select(Turma).order_by(Turma.id)).all():
            arquivos[f"{PASTA_TURMAS}{t.id:05d}.json"] = _json({
                "formato": FORMATO_TURMA, "id": t.id, "nome": t.nome,
                "alunos": [{"nome": a.nome, "numero": a.numero} for a in alunos_de(sessao, t.id)],
            })
    for p in sessao.exec(select(Prova).order_by(Prova.id)).all():
        itens = sessao.exec(select(ProvaQuestao).where(ProvaQuestao.prova_id == p.id).order_by(ProvaQuestao.ordem)).all()
        arquivos[f"{PASTA_PROVAS}{p.id:05d}.json"] = _json({
            "formato": FORMATO_PROVA, "id": p.id, "prova_id": p.prova_id, "titulo": p.titulo,
            "disciplina": p.disciplina, "professor": p.professor,
            "data": p.data.isoformat() if p.data else None, "instrucoes": p.instrucoes,
            "turma": p.turma_id if turmas else None, "versoes": p.versoes, "seed": p.seed, "chave": p.chave,
            "alternativas": p.alternativas, "nota_maxima": p.nota_maxima,
            "embaralhar_questoes": p.embaralhar_questoes, "tags": p.tags,
            "criada_em": p.criada_em.isoformat() if p.criada_em else None,
            "questoes": [{"impressao": impressoes[pq.questao_id], "ordem": pq.ordem, "peso": pq.peso, "fixa": pq.fixa}
                         for pq in itens if pq.questao_id in impressoes],
        })
    cores = E_tags.garantir_cores(sessao)
    if cores:
        arquivos[ARQ_ETIQUETAS] = _json(dict(sorted(cores.items())))
    return arquivos


@dataclass
class Resultado:
    questoes: int
    mudancas: int = 0
    novas: int = 0
    repetidas: int = 0
    provas: int = 0  # provas novas
    turmas: int = 0  # turmas novas
    provas_incompletas: int = 0  # provas que não vieram por faltar alguma questão

    def resumo(self) -> str:
        partes = []
        if self.novas:
            partes.append(f"{self.novas} {'questão' if self.novas == 1 else 'questões'}")
        if self.provas:
            partes.append(f"{self.provas} {'prova' if self.provas == 1 else 'provas'}")
        if self.turmas:
            partes.append(f"{self.turmas} {'turma' if self.turmas == 1 else 'turmas'}")
        if not partes:
            return ""
        return (", ".join(partes[:-1]) + " e " + partes[-1]) if len(partes) > 1 else partes[0]


def fazer_backup(sessao: Session, cliente: ClienteGitHub, turmas: bool = True) -> Resultado:
    arquivos = arquivos_do_banco(sessao, turmas)
    n = sum(1 for c in arquivos if c.startswith(PASTA_QUESTOES))
    np_ = sum(1 for c in arquivos if c.startswith(PASTA_PROVAS))
    mudancas = cliente.espelhar(arquivos, PASTAS + (ARQ_ETIQUETAS,), f"Backup do Hamming: {n} {'questão' if n == 1 else 'questões'} e {np_} {'prova' if np_ == 1 else 'provas'}")
    return Resultado(questoes=n, mudancas=mudancas)


def restaurar(sessao: Session, cliente: ClienteGitHub) -> Resultado:
    return restaurar_arquivos(sessao, cliente.ler(lambda p: p.startswith(PASTAS) or p == ARQ_ETIQUETAS))


# ---------------------------------------------------------------------- arquivo .zip
LIMITE_ZIP = 512 * 1024 * 1024  # descompactado


def backup_zip(sessao: Session, turmas: bool = True) -> bytes:
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        for caminho, conteudo in sorted(arquivos_do_banco(sessao, turmas).items()):
            z.writestr(caminho, conteudo)
    return saida.getvalue()


class ErroArquivo(ValueError):
    """Arquivo de backup que o Hamming não reconhece."""


def ler_zip(dados: bytes) -> dict[str, bytes]:
    try:
        z = zipfile.ZipFile(io.BytesIO(dados))
    except zipfile.BadZipFile as erro:
        raise ErroArquivo("O arquivo não é um backup do Hamming.") from erro
    infos = [i for i in z.infolist() if not i.is_dir() and (i.filename.startswith(PASTAS) or i.filename == ARQ_ETIQUETAS)]
    if sum(i.file_size for i in infos) > LIMITE_ZIP:
        raise ErroArquivo("O arquivo excede o tamanho máximo de backup.")
    arquivos = {i.filename: z.read(i) for i in infos}
    if not any(c.startswith(PASTA_QUESTOES) for c in arquivos):
        raise ErroArquivo("O arquivo não contém questões do Hamming.")
    return arquivos


# ---------------------------------------------------------------------- restaurar
def _jsons(arquivos: dict[str, bytes], pasta: str, formato: str) -> list[dict]:
    lista = []
    for caminho in sorted(c for c in arquivos if c.startswith(pasta) and c.endswith(".json")):
        try:
            d = json.loads(arquivos[caminho])
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("formato") == formato:
            lista.append(d)
    return lista


def _data(texto):
    from datetime import date, datetime

    if not texto:
        return None
    try:
        return date.fromisoformat(texto) if len(texto) == 10 else datetime.fromisoformat(texto)
    except ValueError:
        return None


def restaurar_arquivos(sessao: Session, arquivos: dict[str, bytes]) -> Resultado:
    """Acrescenta ao banco o que o backup tem e este PC não (nada é apagado nem duplicado)."""
    por_impressao: dict[str, int] = {}
    for q in sessao.exec(select(Questao)).all():
        por_impressao.setdefault(impressao(q, alternativas_de(sessao, q.id)), q.id)
    res = Resultado(questoes=0)
    for d in _jsons(arquivos, PASTA_QUESTOES, FORMATO):
        res.questoes += 1
        if d.get("impressao") in por_impressao:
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
        criada = _data(d.get("criada_em"))
        if criada:
            q.criada_em = criada
        sessao.add(q)
        sessao.commit()
        for a in d.get("alternativas", []):
            sessao.add(Alternativa(questao_id=q.id, ordem=a["ordem"], texto=a["texto"], correta=a.get("correta", False),
                                   fixa=a.get("fixa", False), coluna=a.get("coluna", 0), par=a.get("par")))
        sessao.commit()
        por_impressao[d.get("impressao")] = q.id
        res.novas += 1

    # turmas: a de mesmo nome é a mesma turma
    turmas_locais = {normalizar(t.nome): t.id for t in sessao.exec(select(Turma)).all()}
    turma_de: dict[int, int] = {}
    for d in _jsons(arquivos, PASTA_TURMAS, FORMATO_TURMA):
        chave = normalizar(d.get("nome", ""))
        if not chave:
            continue
        if chave not in turmas_locais:
            t = Turma(nome=d["nome"])
            sessao.add(t)
            sessao.commit()
            for a in d.get("alunos", []):
                if str(a.get("nome", "")).strip():
                    sessao.add(Aluno(turma_id=t.id, nome=a["nome"], numero=a.get("numero")))
            sessao.commit()
            turmas_locais[chave] = t.id
            res.turmas += 1
        turma_de[d.get("id")] = turmas_locais[chave]

    # provas: reconhecidas pelo código interno, que vai no QR
    existentes = set(sessao.exec(select(Prova.prova_id)).all())
    for d in _jsons(arquivos, PASTA_PROVAS, FORMATO_PROVA):
        if d.get("prova_id") in existentes:
            continue
        itens = d.get("questoes", [])
        if not itens or any(i.get("impressao") not in por_impressao for i in itens):
            res.provas_incompletas += 1
            continue
        p = Prova(
            prova_id=d["prova_id"], titulo=d.get("titulo", "Prova"), disciplina=d.get("disciplina", ""),
            professor=d.get("professor", ""), data=_data(d.get("data")), instrucoes=d.get("instrucoes", ""),
            turma_id=turma_de.get(d.get("turma")), versoes=d.get("versoes", 1), seed=d["seed"], chave=d["chave"],
            alternativas=d.get("alternativas", 5), nota_maxima=d.get("nota_maxima", 10.0),
            embaralhar_questoes=d.get("embaralhar_questoes", True), tags=d.get("tags", ""),
        )
        criada = _data(d.get("criada_em"))
        if criada:
            p.criada_em = criada
        sessao.add(p)
        sessao.commit()
        for i in itens:
            sessao.add(ProvaQuestao(prova_id=p.id, questao_id=por_impressao[i["impressao"]], ordem=i.get("ordem", 0),
                                    peso=i.get("peso", 1.0), fixa=i.get("fixa", False)))
        sessao.commit()
        existentes.add(p.prova_id)
        res.provas += 1

    # cores das etiquetas: só as que este PC ainda não tem
    if ARQ_ETIQUETAS in arquivos:
        try:
            cores = json.loads(arquivos[ARQ_ETIQUETAS])
        except ValueError:
            cores = {}
        if isinstance(cores, dict):
            for chave, cor in cores.items():
                cor = E_tags.cor_valida(str(cor))
                if cor and sessao.get(EtiquetaCor, str(chave)) is None:
                    sessao.add(EtiquetaCor(chave=str(chave), cor=cor))
            sessao.commit()
    return res
