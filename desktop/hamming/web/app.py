# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Interface web local do Hamming (aberta no navegador do próprio PC)."""

from __future__ import annotations

import json
import re
import uuid
from contextvars import ContextVar
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote, urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, func, select

from .. import __version__
from ..config import caminho_banco, pasta_imagens
from ..core import layout as L
from ..core.marca import ATRIBUICAO, COPYRIGHT, LICENCA, LICENCA_URL, NOME
from ..core.qr import formatar_chave, letras, sugerir_senha
from .. import correcoes as C
from ..db import (
    Aluno,
    Alternativa,
    Correcao,
    Prova,
    ProvaQuestao,
    Questao,
    Turma,
    alternativas_de,
    alunos_de,
    criar_engine,
    preferencia,
    questoes_da_prova,
    salvar_preferencia,
)
from ..pdf import ErroPDF, gerar_pdf_alunos, gerar_pdf_professor, validar_markup
from ..pdf.formulas import ErroFormula, formula_svg, sem_formatacao, tem_formula, validar_formulas
from .. import atualizacao
from ..atualizacao import Atualizador, appimage, instalado, notas_html
from ..backup import ClienteGitHub, ErroArquivo, ErroGitHub, backup_zip, fazer_backup, ler_zip, restaurar, restaurar_arquivos
from .. import etiquetas as E_tags
from ..busca import combina, juntar_etiquetas, normalizar, tem_etiqueta, termos, todas_as_etiquetas
from ..busca import etiquetas as etiquetas_de
from ..servicos import TIPO_NOME, ErroProva, gabarito_legivel, info_questao, montar_folhas, necessidades_folha, nova_prova

AQUI = Path(__file__).parent
EXTENSOES_IMAGEM = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
MAX_ALTERNATIVAS = 6


def _ir(url: str, msg: str | None = None, erro: bool = False) -> RedirectResponse:
    if msg:
        url += ("&" if "?" in url else "?") + ("erro=" if erro else "msg=") + quote(msg)
    return RedirectResponse(url, status_code=303)


def _plural(n: int, singular: str, plural: str | None = None) -> str:
    """Palavra que acompanha uma contagem: 1 prova, 0 provas, 2 provas."""
    return singular if n == 1 else (plural or singular + "s")


def _nota(valor: float) -> str:
    """Nota com uma casa decimal e vírgula: 7,5."""
    return f"{valor:.1f}".replace(".", ",")


def _nome_arquivo(texto: str) -> str:
    limpo = re.sub(r"[^\w\- ]+", "", texto, flags=re.UNICODE).strip().replace(" ", "-")
    return limpo[:60] or "prova"


#: Nomes pelos quais o próprio PC chama o Hamming ("testserver" é o dos testes).
HOSTS_LOCAIS = {"127.0.0.1", "localhost", "[::1]", "::1", "testserver"}
METODOS_SEGUROS = {"GET", "HEAD", "OPTIONS"}


def _host_local(endereco: str | None) -> bool:
    if not endereco:
        return False
    host = urlsplit(endereco if "//" in endereco else f"//{endereco}").hostname or ""
    return host in HOSTS_LOCAIS or f"[{host}]" in HOSTS_LOCAIS


def pedido_confiavel(metodo: str, cabecalhos) -> bool:
    """O pedido veio do próprio Hamming, no navegador deste PC?

    O Hamming é um servidor local sem senha. Sem esta checagem, qualquer site aberto no
    navegador poderia mandar o Hamming apagar questões ou trocar o repositório do backup
    (CSRF), ou ler as páginas por "DNS rebinding". Por isso: o endereço pedido tem de ser
    local, e um envio de formulário tem de vir de uma página local.
    """
    if not _host_local(cabecalhos.get("host")):
        return False
    if metodo in METODOS_SEGUROS:
        return True
    if cabecalhos.get("sec-fetch-site") == "cross-site":
        return False
    origem = cabecalhos.get("origin")
    if origem is not None:
        return origem != "null" and _host_local(origem)
    referer = cabecalhos.get("referer")
    return referer is None or _host_local(referer)


def criar_app(engine=None, procurar_atualizacao: bool = False, atualizador: Atualizador | None = None) -> FastAPI:
    """``procurar_atualizacao``: ao abrir, pergunta ao GitHub se há versão nova (só no app de
    verdade, pelo ``python -m hamming``; os testes não usam a internet)."""
    engine = engine or criar_engine(caminho_banco())
    app = FastAPI(title="Hamming", docs_url=None, redoc_url=None, openapi_url=None)
    atualizador = atualizador or Atualizador()
    app.state.atualizador = atualizador
    if procurar_atualizacao:
        with Session(engine) as s:
            if preferencia(s, "atualizacao_auto", "1") == "1":
                atualizador.procurar_em_segundo_plano()
    app.mount("/static", StaticFiles(directory=AQUI / "static"), name="static")

    @app.middleware("http")
    async def so_deste_pc(request: Request, seguir):
        if not pedido_confiavel(request.method, request.headers):
            return PlainTextResponse("Pedido recusado: o Hamming só aceita pedidos das próprias páginas, neste computador.",
                                     status_code=403)
        return await seguir(request)
    modelos = Jinja2Templates(directory=AQUI / "templates")
    modelos.env.filters['sem_formatacao'] = sem_formatacao
    modelos.env.filters['notas_html'] = notas_html
    modelos.env.filters['nota'] = _nota
    modelos.env.filters['plural'] = _plural
    cores_da_pagina: ContextVar[dict[str, str]] = ContextVar("cores_da_pagina", default={})
    modelos.env.globals.update(
        cor_etiqueta=lambda nome: cores_da_pagina.get().get(normalizar(nome), E_tags.COR_PADRAO),
        lista_etiquetas=etiquetas_de,
        paleta_etiquetas=E_tags.PALETA,
    )
    modelos.env.globals.update(versao=__version__, autoria=ATRIBUICAO, copyright=COPYRIGHT, licenca=LICENCA, licenca_url=LICENCA_URL, nome=NOME, letras=letras, tem_formula=tem_formula, normalizar=normalizar)
    # Carrega todas as páginas já na abertura e não as relê do disco: um Hamming aberto antes de
    # uma atualização continua inteiro na versão dele (antes, misturava páginas novas com o
    # código antigo e dava "Internal Server Error").
    modelos.env.auto_reload = False
    for nome_modelo in modelos.env.list_templates():
        modelos.env.get_template(nome_modelo)

    def sessao():
        with Session(engine) as s:
            yield s

    def pagina(request: Request, nome: str, **ctx) -> HTMLResponse:
        ctx.setdefault("msg", request.query_params.get("msg"))
        ctx.setdefault("erro", request.query_params.get("erro"))
        ctx.setdefault("embutida", request.query_params.get("embutida") == "1")
        with Session(engine) as s:
            cores_da_pagina.set(E_tags.garantir_cores(s))
            n = atualizador.novidade
            if atualizador.estado == "disponivel" and n and preferencia(s, "atualizacao_pular", "") != n.versao:
                ctx.setdefault("novidade", n)
        return modelos.TemplateResponse(request, nome, ctx)

    def _cores_escolhidas(s: Session, form) -> None:
        """Cores sorteadas no formulário para as etiquetas novas (o professor já as viu)."""
        try:
            escolhidas = json.loads(str(form.get("tags_cores") or "{}"))
        except ValueError:
            escolhidas = {}
        if isinstance(escolhidas, dict):
            E_tags.garantir_cores(s, {str(k): str(v) for k, v in escolhidas.items()})

    def etiquetas_usadas(s: Session) -> list[str]:
        """Etiquetas de todas as questões e provas, para sugerir nos formulários."""
        return E_tags.todas(s)

    def obter(s: Session, modelo, id_: int):
        obj = s.get(modelo, id_)
        if obj is None:
            raise HTTPException(404, "Não encontrado")
        return obj

    # ------------------------------------------------------------------ painel
    @app.get("/", response_class=HTMLResponse)
    def inicio(request: Request, s: Session = Depends(sessao)):
        contagem = {
            "turmas": s.exec(select(func.count()).select_from(Turma)).one(),
            "alunos": s.exec(select(func.count()).select_from(Aluno)).one(),
            "questoes": s.exec(select(func.count()).select_from(Questao)).one(),
            "provas": s.exec(select(func.count()).select_from(Prova)).one(),
        }
        recentes = s.exec(select(Prova).order_by(Prova.id.desc()).limit(5)).all()
        return pagina(request, "inicio.html", contagem=contagem, recentes=recentes)

    # ------------------------------------------------------------------ turmas
    @app.get("/turmas", response_class=HTMLResponse)
    def turmas(request: Request, s: Session = Depends(sessao)):
        lista = s.exec(select(Turma).order_by(Turma.nome)).all()
        qtd = {t.id: len(alunos_de(s, t.id)) for t in lista}
        return pagina(request, "turmas.html", turmas=lista, qtd=qtd)

    @app.post("/turmas")
    async def criar_turma(request: Request, s: Session = Depends(sessao)):
        nome = str((await request.form()).get("nome", "")).strip()
        if not nome:
            return _ir("/turmas", "Informe o nome da turma.", erro=True)
        t = Turma(nome=nome)
        s.add(t)
        s.commit()
        return _ir(f"/turmas/{t.id}", "Turma criada.")

    @app.get("/turmas/{tid}", response_class=HTMLResponse)
    def turma(tid: int, request: Request, s: Session = Depends(sessao)):
        t = obter(s, Turma, tid)
        return pagina(request, "turma.html", turma=t, alunos=alunos_de(s, tid))

    @app.post("/turmas/{tid}/renomear")
    async def renomear_turma(tid: int, request: Request, s: Session = Depends(sessao)):
        t = obter(s, Turma, tid)
        nome = str((await request.form()).get("nome", "")).strip()
        if nome:
            t.nome = nome
            s.add(t)
            s.commit()
        return _ir(f"/turmas/{tid}", "Nome atualizado.")

    @app.post("/turmas/{tid}/alunos")
    async def adicionar_alunos(tid: int, request: Request, s: Session = Depends(sessao)):
        obter(s, Turma, tid)
        texto = str((await request.form()).get("alunos", ""))
        existentes = alunos_de(s, tid)
        proximo = max((a.numero or 0 for a in existentes), default=0) + 1
        novos = 0
        for linha in texto.splitlines():
            linha = linha.strip()
            if not linha:
                continue
            m = re.match(r"^(\d+)\s*[-.;:)\t ]\s*(.+)$", linha)
            numero, nome = (int(m.group(1)), m.group(2).strip()) if m else (proximo, linha)
            proximo = max(proximo, numero) + 1
            s.add(Aluno(turma_id=tid, nome=nome, numero=numero))
            novos += 1
        s.commit()
        return _ir(f"/turmas/{tid}", f"{novos} aluno(s) adicionado(s).")

    @app.post("/turmas/{tid}/alunos/{aid}/excluir")
    def excluir_aluno(tid: int, aid: int, s: Session = Depends(sessao)):
        a = obter(s, Aluno, aid)
        s.delete(a)
        s.commit()
        return _ir(f"/turmas/{tid}", f"{a.nome} removido(a).")

    @app.post("/turmas/{tid}/excluir")
    def excluir_turma(tid: int, s: Session = Depends(sessao)):
        t = obter(s, Turma, tid)
        for a in alunos_de(s, tid):
            s.delete(a)
        s.delete(t)
        s.commit()
        return _ir("/turmas", f"Turma {t.nome} excluída.")

    # ---------------------------------------------------------------- backup no GitHub
    app.state.transporte_github = None  # os testes trocam por um GitHub falso

    def _cliente_github(s: Session) -> ClienteGitHub:
        return ClienteGitHub(preferencia(s, "github_token", ""), preferencia(s, "github_repo", ""),
                             app.state.transporte_github)

    @app.get("/backup", response_class=HTMLResponse)
    def backup(request: Request, s: Session = Depends(sessao)):
        return pagina(
            request, "backup.html",
            repo=preferencia(s, "github_repo", ""),
            conectado=bool(preferencia(s, "github_token", "")),
            ultimo=preferencia(s, "github_ultimo", ""),
            questoes=s.exec(select(func.count()).select_from(Questao)).one(),
            provas=s.exec(select(func.count()).select_from(Prova)).one(),
            turmas=s.exec(select(func.count()).select_from(Turma)).one(),
            com_turmas=preferencia(s, "backup_turmas", "1") == "1",
        )

    def _com_turmas(s: Session) -> bool:
        return preferencia(s, "backup_turmas", "1") == "1"

    @app.post("/backup/opcoes")
    async def opcoes_backup(request: Request, s: Session = Depends(sessao)):
        form = await request.form()
        salvar_preferencia(s, "backup_turmas", "1" if form.get("turmas") == "on" else "0")
        return _ir("/backup", "Preferência salva.")

    def _msg_restaurado(r, origem: str):
        """origem: "arquivo" ou "GitHub"."""
        if not r.questoes:
            return _ir("/backup", f"Nenhuma questão do Hamming encontrada no {origem}.", erro=True)
        aviso = (f" {r.provas_incompletas} {'prova ignorada' if r.provas_incompletas == 1 else 'provas ignoradas'}"
                 " por questões ausentes no backup.") if r.provas_incompletas else ""
        if not r.resumo():
            return _ir("/backup", f"Nenhum item novo no {origem}.{aviso}")
        return _ir("/backup", f"Restaurado do {origem}: {r.resumo()}"
                              + (f" ({r.repetidas} {'questão já existente' if r.repetidas == 1 else 'questões já existentes'})." if r.repetidas else ".")
                              + aviso)

    @app.get("/backup/arquivo")
    def baixar_backup(s: Session = Depends(sessao)):
        nome = f"hamming-backup-{datetime.now():%Y-%m-%d}.zip"
        return Response(backup_zip(s, _com_turmas(s)), media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="{nome}"'})

    @app.post("/backup/arquivo")
    async def restaurar_de_arquivo(request: Request, s: Session = Depends(sessao)):
        form = await request.form()
        arquivo = form.get("arquivo")
        if arquivo is None or not getattr(arquivo, "filename", ""):
            return _ir("/backup", "Escolha o arquivo .zip do backup.", erro=True)
        try:
            r = restaurar_arquivos(s, ler_zip(await arquivo.read()))
        except ErroArquivo as erro:
            return _ir("/backup", str(erro), erro=True)
        return _msg_restaurado(r, "arquivo")

    @app.post("/backup/conectar")
    async def conectar_github(request: Request, s: Session = Depends(sessao)):
        form = await request.form()
        repo = str(form.get("repo", "")).strip().removeprefix("https://github.com/").strip("/").removesuffix(".git")
        token = str(form.get("token", "")).strip() or preferencia(s, "github_token", "")
        try:
            ClienteGitHub(token, repo, app.state.transporte_github).conferir()
        except ErroGitHub as erro:
            return _ir("/backup", str(erro), erro=True)
        salvar_preferencia(s, "github_repo", repo)
        salvar_preferencia(s, "github_token", token)
        return _ir("/backup", f"Conectado ao repositório privado {repo}.")

    @app.post("/backup/desconectar")
    def desconectar_github(s: Session = Depends(sessao)):
        salvar_preferencia(s, "github_token", "")
        return _ir("/backup", "Token removido deste computador. O repositório no GitHub não foi alterado.")

    @app.post("/backup/enviar")
    def enviar_backup(s: Session = Depends(sessao)):
        try:
            r = fazer_backup(s, _cliente_github(s), _com_turmas(s))
        except ErroGitHub as erro:
            return _ir("/backup", str(erro), erro=True)
        quando = datetime.now().strftime("%d/%m/%Y às %H:%M")
        salvar_preferencia(s, "github_ultimo", quando)
        if not r.mudancas:
            return _ir("/backup", "O backup no GitHub já está atualizado.")
        return _ir("/backup", f"Backup concluído: {r.questoes} {'questão' if r.questoes == 1 else 'questões'} e provas "
                              f"({r.mudancas} {'arquivo atualizado' if r.mudancas == 1 else 'arquivos atualizados'}).")

    @app.post("/backup/restaurar")
    def restaurar_backup(s: Session = Depends(sessao)):
        try:
            r = restaurar(s, _cliente_github(s))
        except ErroGitHub as erro:
            return _ir("/backup", str(erro), erro=True)
        return _msg_restaurado(r, "GitHub")

    # ---------------------------------------------------------------- questões
    @app.get("/questoes", response_class=HTMLResponse)
    def questoes(request: Request, busca: str = "", tag: str = "", tipo: str = "", s: Session = Depends(sessao)):
        todas = s.exec(select(Questao).order_by(Questao.id.desc())).all()
        todas_tags = todas_as_etiquetas(*(q.tags for q in todas))
        alts = {q.id: alternativas_de(s, q.id) for q in todas}
        palavras = termos(busca)
        lista = [
            q for q in todas
            if tem_etiqueta(q.tags, tag)
            and (not tipo or q.tipo == tipo)
            and combina(palavras, sem_formatacao(q.enunciado), q.tags, f"#{q.id}", *(sem_formatacao(a.texto) for a in alts[q.id]))
        ]
        info = {q.id: info_questao(q, alts[q.id]) for q in lista}
        return pagina(request, "questoes.html", questoes=lista, alts=alts, info=info, busca=busca, tag=tag,
                      tipo=tipo, tags=todas_tags, tipos=TIPO_NOME, total=len(todas))

    TIPOS_QUESTAO = ["multipla", "vf", "associacao", "ordenacao", "aberta"]

    def _dados_da_questao(q: Questao | None, alts: list[Alternativa]) -> dict:
        """Conteúdo do editor (todos os tipos), a partir do banco."""
        tipo = q.tipo if q else "multipla"
        d = _dados_vazios(tipo)
        d["linhas_resposta"] = q.linhas_resposta if q else 8
        if tipo == "multipla":
            for k, a in enumerate(alts[:MAX_ALTERNATIVAS]):
                d["alts"][k] = {"texto": a.texto, "correta": a.correta, "fixa": a.fixa}
        elif tipo == "vf":
            d["vf"] = "V" if alts and alts[0].correta else "F" if alts else ""
        elif tipo == "associacao":
            col_b = [a for a in alts if a.coluna == 1]
            ordens = [a.ordem for a in col_b]
            for k, a in enumerate(col_b[:MAX_ALTERNATIVAS]):
                d["opcoes"][k] = a.texto
            for k, a in enumerate([a for a in alts if a.coluna == 0][:MAX_ALTERNATIVAS]):
                d["itens"][k] = {"texto": a.texto, "par": ordens.index(a.par) + 1 if a.par in ordens else 0}
        elif tipo == "ordenacao":
            for k, a in enumerate(alts[:MAX_ALTERNATIVAS]):
                d["passos"][k] = a.texto
        return d

    def _dados_vazios(tipo: str) -> dict:
        n = MAX_ALTERNATIVAS
        return {
            "tipo": tipo,
            "alts": [{"texto": "", "correta": False, "fixa": False} for _ in range(n)],
            "vf": "",
            "itens": [{"texto": "", "par": 0} for _ in range(n)],
            "opcoes": [""] * n,
            "passos": [""] * n,
            "linhas_resposta": 8,
        }

    def _dados_do_form(form) -> dict:
        tipo = str(form.get("tipo", "multipla"))
        d = _dados_vazios(tipo if tipo in TIPOS_QUESTAO else "multipla")
        correta = form.get("correta")
        for k in range(MAX_ALTERNATIVAS):
            d["alts"][k] = {
                "texto": str(form.get(f"alt_{k}", "")).strip(),
                "correta": correta == str(k),
                "fixa": form.get(f"fixa_{k}") == "on",
            }
            try:
                par = int(str(form.get(f"par_{k}", "0")))
            except ValueError:
                par = 0
            d["itens"][k] = {"texto": str(form.get(f"item_{k}", "")).strip(), "par": par}
            d["opcoes"][k] = str(form.get(f"opcao_{k}", "")).strip()
            d["passos"][k] = str(form.get(f"passo_{k}", "")).strip()
        d["vf"] = str(form.get("vf", ""))
        try:
            d["linhas_resposta"] = max(0, min(40, int(str(form.get("linhas_resposta", "8")))))
        except ValueError:
            pass
        return d

    def _alternativas_do_form(d: dict) -> tuple[list[Alternativa], str | None]:
        """Converte o editor em linhas da tabela Alternativa; devolve (linhas, problema)."""
        tipo = d["tipo"]
        if tipo == "multipla":
            linhas = [
                Alternativa(questao_id=0, ordem=n, texto=a["texto"], correta=a["correta"], fixa=a["fixa"])
                for n, a in enumerate(a for a in d["alts"] if a["texto"])
            ]
            if len(linhas) < 2:
                return linhas, "Informe ao menos 2 alternativas."
            if sum(a.correta for a in linhas) != 1:
                return linhas, "Marque a alternativa correta (ela precisa ter texto)."
            return linhas, None
        if tipo == "vf":
            if d["vf"] not in ("V", "F"):
                return [], "Indique se a afirmação é verdadeira ou falsa."
            return [
                Alternativa(questao_id=0, ordem=0, texto="Verdadeiro", correta=d["vf"] == "V"),
                Alternativa(questao_id=0, ordem=1, texto="Falso", correta=d["vf"] == "F"),
            ], None
        if tipo == "associacao":
            numeros = [k + 1 for k, t in enumerate(d["opcoes"]) if t]  # número na tela → ordem salva
            linhas = [Alternativa(questao_id=0, ordem=n, texto=d["opcoes"][k - 1], coluna=1) for n, k in enumerate(numeros)]
            itens = [i for i in d["itens"] if i["texto"]]
            if len(itens) < 2:
                return linhas, "Informe ao menos 2 itens na coluna A."
            if len(numeros) < len(itens):
                return linhas, "A coluna B precisa ter ao menos tantas opções quanto a coluna A."
            for n, i in enumerate(itens):
                if i["par"] not in numeros:
                    return linhas, f"Selecione o par de “{i['texto'][:40]}” entre as opções da coluna B."
                linhas.append(Alternativa(questao_id=0, ordem=n, texto=i["texto"], coluna=0, par=numeros.index(i["par"])))
            return linhas, None
        if tipo == "ordenacao":
            linhas = [Alternativa(questao_id=0, ordem=n, texto=t) for n, t in enumerate(t for t in d["passos"] if t)]
            if len(linhas) < 2:
                return linhas, "Informe ao menos 2 itens."
            return linhas, None
        return [], None

    def _form_questao(request: Request, s: Session, q: Questao | None, d: dict, erro: str | None = None):
        return pagina(request, "questao.html", q=q, d=d, erro=erro, max_alt=MAX_ALTERNATIVAS, tipos=TIPO_NOME,
                      sugestoes=etiquetas_usadas(s), tags_iniciais=juntar_etiquetas(request.query_params.get("tags")))

    @app.post("/formula")
    async def previa_formula(request: Request):
        """SVG de uma fórmula LaTeX, para a prévia do editor de questões."""
        corpo = await request.json()
        try:
            svg = formula_svg(str(corpo.get("latex", ""))[:2000], bool(corpo.get("destacada")))
        except ErroFormula as erro:
            return Response(str(erro), status_code=422, media_type="text/plain; charset=utf-8")
        return Response(svg, media_type="image/svg+xml", headers={"Cache-Control": "max-age=3600"})

    @app.get("/questoes/nova", response_class=HTMLResponse)
    def nova_questao(request: Request, s: Session = Depends(sessao)):
        tipo = request.query_params.get("tipo", "multipla")
        return _form_questao(request, s, None, _dados_vazios(tipo if tipo in TIPOS_QUESTAO else "multipla"))

    @app.get("/questoes/{qid}", response_class=HTMLResponse)
    def editar_questao(qid: int, request: Request, s: Session = Depends(sessao)):
        q = obter(s, Questao, qid)
        return _form_questao(request, s, q, _dados_da_questao(q, alternativas_de(s, qid)))

    async def _salvar_questao(request: Request, s: Session, q: Questao | None):
        form = await request.form()
        enunciado = str(form.get("enunciado", "")).strip()
        markup = form.get("markup") == "on"
        d = _dados_do_form(form)
        linhas, problema = _alternativas_do_form(d)
        rascunho = q or Questao(enunciado=enunciado)
        rascunho.enunciado = enunciado
        rascunho.markup = markup
        rascunho.tipo = d["tipo"]
        rascunho.linhas_resposta = d["linhas_resposta"]
        rascunho.embaralhar_alternativas = form.get("embaralhar") == "on"
        rascunho.tags = juntar_etiquetas(str(form.get("tags", "")))

        if not enunciado:
            problema = "Informe o enunciado."
        if not problema and markup:
            for trecho in [enunciado, *(a.texto for a in linhas if d["tipo"] != "vf")]:
                falha = validar_markup(trecho)
                if falha:
                    problema = f"Erro na formatação Typst em “{trecho[:40]}…”: {falha}"
                    break
        elif not problema:
            problema = validar_formulas([enunciado, *(a.texto for a in linhas if d["tipo"] != "vf")])
        if problema:
            return _form_questao(request, s, rascunho, d, erro=problema)

        arquivo: UploadFile | None = form.get("imagem")  # type: ignore[assignment]
        if form.get("remover_imagem") == "on":
            rascunho.imagem = None
        if arquivo is not None and getattr(arquivo, "filename", ""):
            ext = Path(arquivo.filename).suffix.lower()
            if ext not in EXTENSOES_IMAGEM:
                return _form_questao(request, s, rascunho, d, erro="Formato de imagem não suportado. Use PNG, JPG, GIF, WEBP ou BMP.")
            nome = f"{uuid.uuid4().hex}{ext}"
            (pasta_imagens() / nome).write_bytes(await arquivo.read())
            rascunho.imagem = nome

        s.add(rascunho)
        s.commit()
        for antiga in alternativas_de(s, rascunho.id):
            s.delete(antiga)
        for a in linhas:
            a.questao_id = rascunho.id
            s.add(a)
        s.commit()
        _cores_escolhidas(s, form)
        if request.query_params.get("embutida") == "1":
            # Aberta dentro da página da prova: avisa a página, que põe a questão na prova.
            return pagina(request, "questao_salva.html", questao_id=rascunho.id)
        return _ir("/questoes", "Questão salva.")

    @app.post("/questoes/nova")
    async def criar_questao(request: Request, s: Session = Depends(sessao)):
        return await _salvar_questao(request, s, None)

    @app.post("/questoes/{qid}")
    async def atualizar_questao(qid: int, request: Request, s: Session = Depends(sessao)):
        return await _salvar_questao(request, s, obter(s, Questao, qid))

    @app.post("/questoes/{qid}/excluir")
    def excluir_questao(qid: int, s: Session = Depends(sessao)):
        q = obter(s, Questao, qid)
        usos = s.exec(select(ProvaQuestao).where(ProvaQuestao.questao_id == qid)).all()
        if usos:
            return _ir(f"/questoes/{qid}", "Esta questão está em uma prova e não pode ser excluída.", erro=True)
        for a in alternativas_de(s, qid):
            s.delete(a)
        s.delete(q)
        s.commit()
        return _ir("/questoes", "Questão excluída.")

    @app.get("/imagens/{nome}")
    def imagem(nome: str):
        caminho = (pasta_imagens() / nome).resolve()
        if caminho.parent != pasta_imagens().resolve() or not caminho.exists():
            raise HTTPException(404)
        return FileResponse(caminho)

    # ------------------------------------------------------------------ provas
    @app.get("/provas", response_class=HTMLResponse)
    def provas(request: Request, busca: str = "", turma: str = "", tag: str = "", s: Session = Depends(sessao)):
        todas = s.exec(select(Prova).order_by(Prova.data.desc(), Prova.id.desc())).all()
        turmas_ = {t.id: t for t in s.exec(select(Turma).order_by(Turma.nome)).all()}
        palavras = termos(busca)

        def nome_turma(p: Prova) -> str:
            return turmas_[p.turma_id].nome if p.turma_id in turmas_ else ""

        lista = [
            p for p in todas
            if (not turma or (turma == "sem" and p.turma_id not in turmas_) or str(p.turma_id) == turma)
            and tem_etiqueta(p.tags, tag)
            and combina(palavras, p.titulo, p.disciplina, p.professor, nome_turma(p), p.tags,
                        p.data.strftime("%d/%m/%Y") if p.data else "")
        ]
        qtd = {p.id: len(questoes_da_prova(s, p.id)) for p in lista}
        return pagina(request, "provas.html", provas=lista, turmas=turmas_, qtd=qtd, busca=busca, turma=turma,
                      tag=tag, tags=todas_as_etiquetas(*(p.tags for p in todas)), total=len(todas))

    # ------------------------------------------------------------------ busca geral
    @app.get("/busca", response_class=HTMLResponse)
    def busca_geral(request: Request, q: str = "", s: Session = Depends(sessao)):
        palavras = termos(q)
        achados: dict = {"provas": [], "questoes": [], "turmas": [], "alunos": []}
        if palavras:
            turmas_ = {t.id: t for t in s.exec(select(Turma)).all()}
            for p in s.exec(select(Prova).order_by(Prova.id.desc())).all():
                if combina(palavras, p.titulo, p.disciplina, p.professor, p.tags, turmas_[p.turma_id].nome if p.turma_id in turmas_ else ""):
                    achados["provas"].append(p)
            for qq in s.exec(select(Questao).order_by(Questao.id.desc())).all():
                if combina(palavras, sem_formatacao(qq.enunciado), qq.tags, *(sem_formatacao(a.texto) for a in alternativas_de(s, qq.id))):
                    achados["questoes"].append(qq)
            achados["turmas"] = [t for t in turmas_.values() if combina(palavras, t.nome)]
            achados["alunos"] = [
                (a, turmas_.get(a.turma_id)) for a in s.exec(select(Aluno).order_by(Aluno.nome)).all() if combina(palavras, a.nome)
            ]
        return pagina(request, "busca.html", q=q, achados=achados, total=sum(len(v) for v in achados.values()))

    def _form_prova(request: Request, s: Session, p: Prova | None, selecao: dict, erro: str | None = None, campos=None):
        todas = s.exec(select(Questao).order_by(Questao.id.desc())).all()
        por_id = {q.id: q for q in todas}
        ordenadas = sorted(selecao.values(), key=lambda pq: pq.ordem)
        turmas_ = s.exec(select(Turma).order_by(Turma.nome)).all()
        return pagina(
            request,
            "prova_form.html",
            p=p,
            campos=campos or {},
            turmas=turmas_,
            qtd_alunos={t.id: len(alunos_de(s, t.id)) for t in turmas_},
            questoes=todas,
            info={q.id: info_questao(q, alternativas_de(s, q.id)) for q in todas},
            tags=todas_as_etiquetas(*(q.tags for q in todas)),
            sugestoes=etiquetas_usadas(s),
            selecionadas=[(pq, por_id[pq.questao_id]) for pq in ordenadas if pq.questao_id in por_id],
            capacidades={a: L.capacidade(a) for a in range(2, MAX_ALTERNATIVAS + 1)},
            erro=erro,
            chave_sugerida=sugerir_senha(),
            professor_padrao=preferencia(s, "professor", ""),
        )

    @app.get("/provas/nova", response_class=HTMLResponse)
    def nova_prova_form(request: Request, s: Session = Depends(sessao)):
        return _form_prova(request, s, None, {})

    @app.get("/provas/{pid}/editar", response_class=HTMLResponse)
    def editar_prova(pid: int, request: Request, s: Session = Depends(sessao)):
        p = obter(s, Prova, pid)
        selecao = {pq.questao_id: pq for pq, _ in questoes_da_prova(s, pid)}
        return _form_prova(request, s, p, selecao)

    async def _salvar_prova(request: Request, s: Session, p: Prova | None):
        form = await request.form()
        titulo = str(form.get("titulo", "")).strip()
        escolhidas = [int(k[2:]) for k in form.keys() if re.fullmatch(r"q_\d+", k)]

        def numero(campo: str, padrao: float) -> float:
            try:
                return float(str(form.get(campo) or padrao).replace(",", "."))
            except ValueError:
                return float("nan")

        def posicao(qid: int) -> float:
            valor = numero(f"pos_{qid}", float("inf"))
            return float("inf") if valor != valor else valor

        chegada = {q: i for i, q in enumerate(escolhidas)}
        escolhidas.sort(key=lambda q: (posicao(q), chegada[q]))
        selecao = {
            qid: ProvaQuestao(
                prova_id=0,
                questao_id=qid,
                ordem=ordem,
                peso=numero(f"peso_{qid}", 1),
                fixa=form.get(f"fixa_{qid}") == "on",
            )
            for ordem, qid in enumerate(escolhidas)
        }
        campos = dict(form)
        try:
            nota_maxima = float(str(form.get("nota_maxima") or "10").replace(",", "."))
            versoes = int(form.get("versoes") or 1)
            data_prova = date.fromisoformat(str(form["data"])) if form.get("data") else None
        except ValueError:
            return _form_prova(request, s, p, selecao, "Verifique a nota máxima, a data e o número de versões.", campos)
        turma_id = int(form["turma_id"]) if form.get("turma_id") else None
        if form.get("destino") == "avulsas":
            turma_id = None
        try:
            chave = formatar_chave(str(form.get("chave", "")))
        except ValueError:
            chave = ""

        problema = None
        if not titulo:
            problema = "Informe o título da prova."
        elif not escolhidas:
            problema = "Selecione ao menos uma questão."
        elif not chave:
            problema = ("O código da prova deve ter 12 letras e números (sem 0, O, 1, I e L), "
                        "como K7QM-2XPA-9TRD.")
        elif nota_maxima <= 0 or versoes < 1 or versoes > 500:
            problema = "Nota máxima deve ser maior que zero e versões entre 1 e 500."
        elif form.get("destino") == "turma" and turma_id is None:
            problema = "Selecione uma turma ou a opção “Folhas sem nome”."
        elif any(not (sel.peso > 0) for sel in selecao.values()):
            problema = "Os pesos devem ser maiores que zero."
        elif all(s.get(Questao, qid).tipo == "aberta" for qid in escolhidas):
            problema = "A prova precisa de ao menos uma questão objetiva."
        else:
            linhas_folha, alternativas = necessidades_folha(s, escolhidas)
            if linhas_folha > L.capacidade(alternativas):
                problema = (f"Com {alternativas} bolhas por linha cabem no máximo {L.capacidade(alternativas)} "
                            f"linhas na folha; esta prova precisa de {linhas_folha}.")
        if problema:
            return _form_prova(request, s, p, selecao, problema, campos)

        dados = dict(
            titulo=titulo,
            disciplina=str(form.get("disciplina", "")).strip(),
            professor=str(form.get("professor", "")).strip(),
            data=data_prova,
            instrucoes=str(form.get("instrucoes", "")).strip(),
            turma_id=turma_id,
            versoes=versoes,
            nota_maxima=nota_maxima,
            embaralhar_questoes=form.get("embaralhar_questoes") == "on",
            tags=juntar_etiquetas(str(form.get("tags", ""))),
            alternativas=alternativas,
            chave=chave,
        )
        if p is None:
            p = nova_prova(**dados)
        else:
            for k, v in dados.items():
                setattr(p, k, v)
        s.add(p)
        s.commit()
        for antiga in s.exec(select(ProvaQuestao).where(ProvaQuestao.prova_id == p.id)).all():
            s.delete(antiga)
        for qid in escolhidas:
            sel = selecao[qid]
            sel.prova_id = p.id
            s.add(sel)
        s.commit()
        _cores_escolhidas(s, form)
        if dados["professor"]:
            salvar_preferencia(s, "professor", dados["professor"])
        return _ir(f"/provas/{p.id}", "Prova salva.")

    @app.get("/provas/item-banco/{qid}", response_class=HTMLResponse)
    def item_banco(qid: int, request: Request, s: Session = Depends(sessao)):
        """Uma questão como item da lista "Adicionar do banco" (para a questão criada na página da prova)."""
        q = obter(s, Questao, qid)
        return pagina(request, "_item_banco.html", q=q, info={q.id: info_questao(q, alternativas_de(s, q.id))}, ids_sel=[])

    @app.post("/provas/nova")
    async def criar_prova(request: Request, s: Session = Depends(sessao)):
        return await _salvar_prova(request, s, None)

    @app.post("/provas/{pid}/editar")
    async def atualizar_prova(pid: int, request: Request, s: Session = Depends(sessao)):
        return await _salvar_prova(request, s, obter(s, Prova, pid))

    @app.get("/provas/{pid}", response_class=HTMLResponse)
    def prova(pid: int, request: Request, s: Session = Depends(sessao)):
        p = obter(s, Prova, pid)
        itens = questoes_da_prova(s, pid)
        itens = [x for x in itens if x[1].tipo == "aberta"] + [x for x in itens if x[1].tipo != "aberta"]
        info = {q.id: info_questao(q, alternativas_de(s, q.id)) for _, q in itens}
        turma_ = s.get(Turma, p.turma_id) if p.turma_id else None
        alunos = alunos_de(s, turma_.id) if turma_ else []
        problema = None
        try:
            montar = montar_folhas(s, p)
        except ErroProva as e:
            montar, problema = [], str(e)
        return pagina(
            request,
            "prova.html",
            p=p,
            itens=itens,
            turma=turma_,
            alunos=alunos,
            folhas=montar,
            info=info,
            gabaritos={f.versao: gabarito_legivel(f) for f in montar},
            problema=problema,
            modo_padrao=preferencia(s, "modo_impressao", "pb"),
            frente_verso_padrao=preferencia(s, "frente_verso", "0") == "1",
        )

    # --------------------------------------------------------------- etiquetas
    @app.get("/etiquetas", response_class=HTMLResponse)
    def pagina_etiquetas(request: Request, s: Session = Depends(sessao)):
        uso = E_tags.uso(s)
        lista = [(t, *uso.get(normalizar(t), (0, 0))) for t in E_tags.todas(s)]
        return pagina(request, "etiquetas.html", lista=lista)

    @app.post("/etiquetas/cor")
    async def cor_da_etiqueta(request: Request, s: Session = Depends(sessao)):
        form = await request.form()
        try:
            E_tags.definir_cor(s, str(form.get("nome", "")), str(form.get("cor", "")))
        except ValueError as erro:
            return _ir("/etiquetas", str(erro), erro=True)
        return _ir("/etiquetas")

    @app.post("/etiquetas/renomear")
    async def renomear_etiqueta(request: Request, s: Session = Depends(sessao)):
        form = await request.form()
        de, para = str(form.get("nome", "")), " ".join(str(form.get("novo", "")).split())
        juntou = normalizar(para) != normalizar(de) and any(normalizar(t) == normalizar(para) for t in E_tags.todas(s))
        try:
            E_tags.renomear(s, de, para)
        except ValueError as erro:
            return _ir("/etiquetas", str(erro), erro=True)
        return _ir("/etiquetas", f"“{de}” unida a “{para}”." if juntou else f"Etiqueta renomeada para “{para}”.")

    @app.post("/etiquetas/apagar")
    async def apagar_etiqueta(request: Request, s: Session = Depends(sessao)):
        form = await request.form()
        nome = str(form.get("nome", ""))
        n = E_tags.apagar(s, nome)
        return _ir("/etiquetas", f"Etiqueta “{nome}” removida de {n} {'item' if n == 1 else 'itens'}.")

    @app.post("/provas/{pid}/duplicar")
    def duplicar_prova(pid: int, s: Session = Depends(sessao)):
        """Cópia da prova com as mesmas questões, mas código, embaralhamento e QR novos."""
        p = obter(s, Prova, pid)
        campos = p.model_dump(exclude={"id", "prova_id", "seed", "chave", "criada_em", "anuladas"})
        campos["titulo"] = f"{p.titulo} (cópia)"
        nova = nova_prova(**campos)
        s.add(nova)
        s.flush()
        for pq in s.exec(select(ProvaQuestao).where(ProvaQuestao.prova_id == pid).order_by(ProvaQuestao.ordem)).all():
            s.add(ProvaQuestao(prova_id=nova.id, questao_id=pq.questao_id, ordem=pq.ordem, peso=pq.peso, fixa=pq.fixa))
        s.commit()
        return _ir(f"/provas/{nova.id}/editar", "Prova duplicada com novo código e embaralhamento.")

    @app.post("/provas/{pid}/excluir")
    def excluir_prova(pid: int, s: Session = Depends(sessao)):
        p = obter(s, Prova, pid)
        for pq in s.exec(select(ProvaQuestao).where(ProvaQuestao.prova_id == pid)).all():
            s.delete(pq)
        for c in s.exec(select(Correcao).where(Correcao.prova_id == pid)).all():
            C.apagar_arquivos(c)
            s.delete(c)
        s.delete(p)
        s.commit()
        return _ir("/provas", f"Prova “{p.titulo}” excluída.")

    @app.get("/provas/{pid}/pdf")
    def pdf_alunos(pid: int, modo: str = "pb", frente_verso: int = 0, s: Session = Depends(sessao)):
        p = obter(s, Prova, pid)
        modo = "cor" if modo == "cor" else "pb"
        salvar_preferencia(s, "modo_impressao", modo)
        salvar_preferencia(s, "frente_verso", "1" if frente_verso else "0")
        try:
            conteudo = gerar_pdf_alunos(s, p, modo, bool(frente_verso))
        except (ErroProva, ErroPDF) as e:
            return _ir(f"/provas/{pid}", str(e), erro=True)
        sufixo = "pb" if modo == "pb" else "colorido"
        return Response(
            conteudo,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{_nome_arquivo(p.titulo)}-{sufixo}.pdf"'},
        )

    @app.get("/provas/{pid}/professor.pdf")
    def pdf_professor(pid: int, s: Session = Depends(sessao)):
        p = obter(s, Prova, pid)
        try:
            conteudo = gerar_pdf_professor(s, p)
        except (ErroProva, ErroPDF) as e:
            return _ir(f"/provas/{pid}", str(e), erro=True)
        return Response(
            conteudo,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{_nome_arquivo(p.titulo)}-PROFESSOR.pdf"'},
        )

    # ---- correção pelas fotos (celulares sem o app do Hamming, como o iPhone) ----

    def _itens_numerados(s: Session, pid: int) -> dict[int, Questao]:
        """Número original (abertas primeiro, como no QR) → questão."""
        itens = questoes_da_prova(s, pid)
        itens = [x for x in itens if x[1].tipo == "aberta"] + [x for x in itens if x[1].tipo != "aberta"]
        return {n: q for n, (_, q) in enumerate(itens, start=1)}

    @app.get("/provas/{pid}/correcao", response_class=HTMLResponse)
    def correcao_da_prova(pid: int, request: Request, s: Session = Depends(sessao)):
        p = obter(s, Prova, pid)
        notas = C.notas_da_prova(s, p)
        anuladas = C.anuladas_da_prova(p)
        numeradas = _itens_numerados(s, pid)
        return pagina(
            request,
            "correcao.html",
            p=p,
            notas=notas,
            estatisticas=C.estatisticas(notas, anuladas),
            questoes=numeradas,
            fechadas=[n for n, q in numeradas.items() if q.tipo != "aberta"],
            anuladas=anuladas,
            media=sum(n.resultado.nota for n in notas) / len(notas) if notas else None,
        )

    @app.post("/correcao/foto")
    async def enviar_foto(request: Request, s: Session = Depends(sessao)):
        conteudo = await request.body()
        if not conteudo:
            return JSONResponse({"ok": False, "erro": "Arquivo vazio."})
        if len(conteudo) > 60 * 1024 * 1024:
            return JSONResponse({"ok": False, "erro": "Arquivo grande demais (máximo 60 MB)."})
        try:
            r = await run_in_threadpool(C.corrigir_foto, s, conteudo)
        except C.ErroCorrecao as e:
            return JSONResponse({"ok": False, "erro": str(e)})
        return JSONResponse({
            "ok": True,
            "id": r.correcao.id,
            "prova": r.prova.id,
            "titulo": r.prova.titulo,
            "aluno": r.correcao.aluno,
            "nota": _nota(r.resultado.nota),
            "conferir": len(C.duvidosas(r.correcao)),
            "abertas": r.resultado.abertas_pendentes,
            "substituiu": r.substituiu,
        })

    @app.get("/correcoes/{cid}", response_class=HTMLResponse)
    def ver_correcao(cid: int, request: Request, s: Session = Depends(sessao)):
        c = obter(s, Correcao, cid)
        p = obter(s, Prova, c.prova_id)
        dados = C.dados_da_folha(p, c)
        resultado = C.avaliar(p, c, dados)
        ordem = [n.correcao.id for n in C.notas_da_prova(s, p)]
        i = ordem.index(cid)
        fracoes = C.notas_abertas(c)
        abertas = [
            (k + 1, peso, None if fracoes is None else round(fracoes[k] * peso, 2))
            for k, peso in enumerate(dados.abertas or ())
        ]
        return pagina(
            request,
            "correcao_folha.html",
            p=p,
            c=c,
            dados=dados,
            resultado=resultado,
            linhas=C.linhas_da_folha(c, dados, resultado),
            abertas=abertas,
            anterior=ordem[i - 1] if i > 0 else None,
            proxima=ordem[i + 1] if i + 1 < len(ordem) else None,
            posicao=(i + 1, len(ordem)),
        )

    @app.post("/correcoes/{cid}")
    async def salvar_correcao(cid: int, request: Request, s: Session = Depends(sessao)):
        c = obter(s, Correcao, cid)
        p = obter(s, Prova, c.prova_id)
        dados = C.dados_da_folha(p, c)
        form = await request.form()
        c.aluno = str(form.get("aluno", c.aluno)).strip()[:120]
        respostas = list(c.respostas)
        for i in range(dados.questoes):
            valor = str(form.get(f"r{i}", respostas[i]))
            if valor in set(letras(dados.bolhas_na_linha(i))) | {"-", "*"}:
                respostas[i] = valor
        c.respostas = "".join(respostas)
        pesos = dados.abertas or ()
        if pesos:
            valores = [str(form.get(f"a{k}", "")).strip().replace(",", ".") for k in range(len(pesos))]
            if all(v == "" for v in valores):
                c.notas_abertas = ""
            else:
                try:
                    pontos = [float(v) if v else 0.0 for v in valores]
                except ValueError:
                    return _ir(f"/correcoes/{cid}", "Digite as notas das questões abertas como números.", erro=True)
                if any(not 0 <= v <= peso for v, peso in zip(pontos, pesos)):
                    return _ir(f"/correcoes/{cid}", "A nota de cada questão aberta vai de 0 até o valor da questão.", erro=True)
                c.notas_abertas = json.dumps([v / peso if peso else 0.0 for v, peso in zip(pontos, pesos)])
        s.add(c)
        s.commit()
        destino = str(form.get("seguir", ""))
        if destino.isdigit():
            return _ir(f"/correcoes/{destino}", "Correção salva.")
        return _ir(f"/correcoes/{cid}", "Correção salva.")

    @app.post("/correcoes/{cid}/excluir")
    def excluir_correcao(cid: int, s: Session = Depends(sessao)):
        c = obter(s, Correcao, cid)
        C.apagar_arquivos(c)
        s.delete(c)
        s.commit()
        return _ir(f"/provas/{c.prova_id}/correcao", "Correção excluída.")

    @app.get("/correcoes/{cid}/foto.jpg")
    def foto_da_correcao(cid: int, inteira: int = 0, s: Session = Depends(sessao)):
        c = obter(s, Correcao, cid)
        p = obter(s, Prova, c.prova_id)
        dados = C.dados_da_folha(p, c)
        try:
            conteudo = C.foto_marcada(c, dados, C.avaliar(p, c, dados), inteira=bool(inteira))
        except FileNotFoundError:
            raise HTTPException(404, "Foto não encontrada") from None
        return Response(conteudo, media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/correcoes/{cid}/nome.png")
    def nome_da_correcao(cid: int, s: Session = Depends(sessao)):
        caminho = C.caminho_nome(obter(s, Correcao, cid))
        if not caminho.is_file():
            raise HTTPException(404, "Sem recorte do nome")
        return FileResponse(caminho, media_type="image/png")

    @app.get("/provas/{pid}/notas.csv")
    def notas_csv(pid: int, s: Session = Depends(sessao)):
        p = obter(s, Prova, pid)
        return Response(
            C.planilha(p, C.notas_da_prova(s, p)).encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{_nome_arquivo(p.titulo)}-notas.csv"'},
        )

    @app.post("/provas/{pid}/anuladas")
    async def salvar_anuladas(pid: int, request: Request, s: Session = Depends(sessao)):
        p = obter(s, Prova, pid)
        form = await request.form()
        validas = set(_itens_numerados(s, pid))
        p.anuladas = ",".join(str(n) for n in sorted({int(v) for v in form.getlist("anulada") if str(v).isdigit()} & validas))
        s.add(p)
        s.commit()
        return _ir(f"/provas/{pid}/correcao", "Questões anuladas atualizadas: as notas foram recalculadas.")

    # ---- versão nova ----

    @app.get("/atualizacao", response_class=HTMLResponse)
    def pagina_atualizacao(request: Request, s: Session = Depends(sessao)):
        return pagina(request, "atualizacao.html", at=atualizador, instalado=instalado(),
                      linux=atualizacao.LINUX, appimage=appimage() is not None,
                      auto=preferencia(s, "atualizacao_auto", "1") == "1",
                      pulada=preferencia(s, "atualizacao_pular", ""))

    @app.get("/atualizacao/situacao")
    def situacao_atualizacao():
        return atualizador.situacao()

    @app.post("/atualizacao/procurar")
    def procurar_atualizacao_agora():
        atualizador.procurar()
        if atualizador.estado == "erro":
            return _ir("/atualizacao", atualizador.erro or "Não foi possível verificar atualizações.", erro=True)
        return _ir("/atualizacao")

    @app.post("/atualizacao/baixar")
    def baixar_atualizacao():
        atualizador.baixar()
        return _ir("/atualizacao")

    @app.post("/atualizacao/instalar", response_class=HTMLResponse)
    def instalar_atualizacao():
        reabrir = atualizacao.LINUX and appimage() is not None
        if not atualizador.abrir_instalador():
            return _ir("/atualizacao", "Baixe o instalador primeiro.", erro=True)
        if atualizacao.LINUX and not reabrir:
            return _ir("/atualizacao", f"Versão nova salva em {atualizador.arquivo}. Abra esse arquivo para usá-la.")
        if reabrir:
            # o AppImage novo abre sozinho quando este fechar; a página espera por ele
            parar = getattr(app.state, "encerrar", None)
            if parar:
                parar()
            return HTMLResponse(PAGINA_REINICIANDO)
        if instalado():
            # fecha este Hamming para o instalador poder trocar os arquivos
            parar = getattr(app.state, "encerrar", None)
            if parar:
                parar()
            return HTMLResponse(PAGINA_INSTALANDO)
        return _ir("/atualizacao", "Instalador aberto.")

    @app.post("/atualizacao/opcoes")
    async def opcoes_atualizacao(request: Request, s: Session = Depends(sessao)):
        form = await request.form()
        if "pular" in form:
            salvar_preferencia(s, "atualizacao_pular", str(form.get("pular") or ""))
            return _ir("/", "Esta versão não será mais notificada. Ela continua disponível em Atualizações.")
        salvar_preferencia(s, "atualizacao_auto", "1" if form.get("auto") == "on" else "0")
        return _ir("/atualizacao", "Preferência salva.")

    # ---- ciclo de vida (para o iniciador de dois cliques) ----

    @app.get("/saude")
    def saude():
        """Usado pelo iniciador para saber se o Hamming já está aberto nesta porta."""
        return {"app": "hamming", "versao": __version__}

    @app.post("/encerrar", response_class=HTMLResponse)
    def encerrar():
        """Fecha o servidor (aberto sem janela pelo atalho). O próximo atalho abre de novo."""
        parar = getattr(app.state, "encerrar", None)
        if parar:
            parar()
        return HTMLResponse(PAGINA_ENCERRADO)

    return app


PAGINA_INSTALANDO = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Atualizando o Hamming</title>
<style>body{font-family:system-ui,sans-serif;background:#F6F2EA;color:#1D2420;display:grid;
place-items:center;min-height:90vh;margin:0}main{max-width:440px;text-align:center}
h1{font-family:Georgia,serif;color:#1E3A2F}p{color:#5C6660;line-height:1.5}</style></head>
<body><main><h1>Atualizando o Hamming</h1>
<p>Conclua a instalação na janela do instalador. Seus dados são preservados.</p>
<p>Esta aba pode ser fechada.</p></main></body></html>
"""


PAGINA_REINICIANDO = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Atualizando o Hamming</title>
<style>body{font-family:system-ui,sans-serif;background:#F6F2EA;color:#1D2420;display:grid;
place-items:center;min-height:90vh;margin:0}main{max-width:440px;text-align:center}
h1{font-family:Georgia,serif;color:#1E3A2F}p{color:#5C6660;line-height:1.5}</style></head>
<body><main><h1>Atualizando o Hamming</h1>
<p>O Hamming está sendo reaberto na versão nova. Seus dados são preservados.</p>
<p id="estado">Aguarde alguns segundos…</p></main>
<script>
const voltar = async () => {
  try { const r = await fetch("/saude", {cache: "no-store"}); if (r.ok) { location.href = "/atualizacao"; return; } }
  catch (e) {}
  setTimeout(voltar, 1000);
};
setTimeout(voltar, 4000);
</script></body></html>
"""


PAGINA_ENCERRADO = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Hamming encerrado</title>
<style>body{font-family:system-ui,sans-serif;background:#F6F2EA;color:#1D2420;display:grid;
place-items:center;min-height:90vh;margin:0}main{max-width:420px;text-align:center}
h1{font-family:Georgia,serif;color:#1E3A2F}p{color:#5C6660;line-height:1.5}</style></head>
<body><main><h1>O Hamming foi encerrado</h1>
<p>Esta aba pode ser fechada.</p></main></body></html>"""
