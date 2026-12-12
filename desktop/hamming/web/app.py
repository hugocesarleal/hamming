# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Interface web local do Hamming (aberta no navegador do próprio PC)."""

from __future__ import annotations

import re
import uuid
from datetime import date
from pathlib import Path
from urllib.parse import quote

from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, func, select

from .. import __version__
from ..config import caminho_banco, pasta_imagens
from ..core import layout as L
from ..core.marca import ATRIBUICAO
from ..core.qr import letras, sugerir_senha
from ..db import (
    Aluno,
    Alternativa,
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
from ..servicos import ErroProva, alternativas_necessarias, montar_folhas, nova_prova

AQUI = Path(__file__).parent
EXTENSOES_IMAGEM = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
MAX_ALTERNATIVAS = 6


def _ir(url: str, msg: str | None = None, erro: bool = False) -> RedirectResponse:
    if msg:
        url += ("&" if "?" in url else "?") + ("erro=" if erro else "msg=") + quote(msg)
    return RedirectResponse(url, status_code=303)


def _nome_arquivo(texto: str) -> str:
    limpo = re.sub(r"[^\w\- ]+", "", texto, flags=re.UNICODE).strip().replace(" ", "-")
    return limpo[:60] or "prova"


def criar_app(engine=None) -> FastAPI:
    engine = engine or criar_engine(caminho_banco())
    app = FastAPI(title="Hamming", docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=AQUI / "static"), name="static")
    modelos = Jinja2Templates(directory=AQUI / "templates")
    modelos.env.globals.update(versao=__version__, autoria=ATRIBUICAO, letras=letras)

    def sessao():
        with Session(engine) as s:
            yield s

    def pagina(request: Request, nome: str, **ctx) -> HTMLResponse:
        ctx.setdefault("msg", request.query_params.get("msg"))
        ctx.setdefault("erro", request.query_params.get("erro"))
        return modelos.TemplateResponse(request, nome, ctx)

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
            return _ir("/turmas", "Dê um nome para a turma.", erro=True)
        t = Turma(nome=nome)
        s.add(t)
        s.commit()
        return _ir(f"/turmas/{t.id}", "Turma criada. Agora cadastre os alunos.")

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

    # ---------------------------------------------------------------- questões
    @app.get("/questoes", response_class=HTMLResponse)
    def questoes(request: Request, busca: str = "", tag: str = "", s: Session = Depends(sessao)):
        consulta = select(Questao).order_by(Questao.id.desc())
        if busca:
            consulta = consulta.where(Questao.enunciado.contains(busca))
        if tag:
            consulta = consulta.where(Questao.tags.contains(tag))
        lista = s.exec(consulta).all()
        todas_tags = sorted({t.strip() for q in s.exec(select(Questao)).all() for t in q.tags.split(",") if t.strip()})
        alts = {q.id: alternativas_de(s, q.id) for q in lista}
        return pagina(request, "questoes.html", questoes=lista, alts=alts, busca=busca, tag=tag, tags=todas_tags)

    def _form_questao(request: Request, q: Questao | None, alts: list[Alternativa], erro: str | None = None, **extra):
        linhas = [{"texto": a.texto, "correta": a.correta, "fixa": a.fixa} for a in alts]
        while len(linhas) < 5:
            linhas.append({"texto": "", "correta": False, "fixa": False})
        while len(linhas) < MAX_ALTERNATIVAS and extra.get("seis"):
            linhas.append({"texto": "", "correta": False, "fixa": False})
        return pagina(request, "questao.html", q=q, linhas=linhas, erro=erro, max_alt=MAX_ALTERNATIVAS)

    @app.get("/questoes/nova", response_class=HTMLResponse)
    def nova_questao(request: Request):
        return _form_questao(request, None, [], seis=True)

    @app.get("/questoes/{qid}", response_class=HTMLResponse)
    def editar_questao(qid: int, request: Request, s: Session = Depends(sessao)):
        q = obter(s, Questao, qid)
        return _form_questao(request, q, alternativas_de(s, qid), seis=True)

    async def _salvar_questao(request: Request, s: Session, q: Questao | None):
        form = await request.form()
        enunciado = str(form.get("enunciado", "")).strip()
        markup = form.get("markup") == "on"
        correta = form.get("correta")
        linhas = []
        for i in range(MAX_ALTERNATIVAS):
            texto = str(form.get(f"alt_{i}", "")).strip()
            if texto:
                linhas.append(
                    Alternativa(questao_id=0, ordem=len(linhas), texto=texto, correta=correta == str(i), fixa=form.get(f"fixa_{i}") == "on")
                )
        rascunho = q or Questao(enunciado=enunciado)
        rascunho.enunciado = enunciado
        rascunho.markup = markup
        rascunho.embaralhar_alternativas = form.get("embaralhar") == "on"
        rascunho.tags = ", ".join(t.strip() for t in str(form.get("tags", "")).split(",") if t.strip())

        problema = None
        if not enunciado:
            problema = "Escreva o enunciado."
        elif len(linhas) < 2:
            problema = "A questão precisa de pelo menos 2 alternativas."
        elif sum(a.correta for a in linhas) != 1:
            problema = "Marque qual alternativa é a correta (a correta precisa ter texto)."
        elif markup:
            for trecho in [enunciado, *(a.texto for a in linhas)]:
                falha = validar_markup(trecho)
                if falha:
                    problema = f"Erro na formatação Typst em “{trecho[:40]}…”: {falha}"
                    break
        if problema:
            return _form_questao(request, rascunho if q else rascunho, linhas, erro=problema, seis=True)

        arquivo: UploadFile | None = form.get("imagem")  # type: ignore[assignment]
        if form.get("remover_imagem") == "on":
            rascunho.imagem = None
        if arquivo is not None and getattr(arquivo, "filename", ""):
            ext = Path(arquivo.filename).suffix.lower()
            if ext not in EXTENSOES_IMAGEM:
                return _form_questao(request, rascunho, linhas, erro="Use uma imagem PNG, JPG, GIF, WEBP ou BMP.", seis=True)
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
            return _ir(f"/questoes/{qid}", "Esta questão está em uma prova. Tire-a da prova antes de excluir.", erro=True)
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
    def provas(request: Request, s: Session = Depends(sessao)):
        lista = s.exec(select(Prova).order_by(Prova.id.desc())).all()
        turmas_ = {t.id: t for t in s.exec(select(Turma)).all()}
        qtd = {p.id: len(questoes_da_prova(s, p.id)) for p in lista}
        return pagina(request, "provas.html", provas=lista, turmas=turmas_, qtd=qtd)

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
            alts={q.id: alternativas_de(s, q.id) for q in todas},
            tags=sorted({t.strip() for q in todas for t in q.tags.split(",") if t.strip()}),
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
            return _form_prova(request, s, p, selecao, "Confira a nota máxima, a data e o número de versões.", campos)
        turma_id = int(form["turma_id"]) if form.get("turma_id") else None
        if form.get("destino") == "avulsas":
            turma_id = None
        chave = str(form.get("chave", "")).strip()

        problema = None
        if not titulo:
            problema = "Dê um título para a prova."
        elif not escolhidas:
            problema = "Escolha pelo menos uma questão."
        elif not chave:
            problema = "A prova precisa de uma chave."
        elif nota_maxima <= 0 or versoes < 1 or versoes > 500:
            problema = "Nota máxima deve ser maior que zero e versões entre 1 e 500."
        elif form.get("destino") == "turma" and turma_id is None:
            problema = "Escolha a turma, ou marque “Folhas sem nome”."
        elif any(not (sel.peso > 0) for sel in selecao.values()):
            problema = "Os pesos devem ser maiores que zero."
        else:
            alternativas = alternativas_necessarias(s, escolhidas)
            if len(escolhidas) > L.capacidade(alternativas):
                problema = f"Com {alternativas} alternativas cabem no máximo {L.capacidade(alternativas)} questões na folha."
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
        if dados["professor"]:
            salvar_preferencia(s, "professor", dados["professor"])
        return _ir(f"/provas/{p.id}", "Prova salva.")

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
            problema=problema,
            modo_padrao=preferencia(s, "modo_impressao", "pb"),
            frente_verso_padrao=preferencia(s, "frente_verso", "0") == "1",
        )

    @app.post("/provas/{pid}/excluir")
    def excluir_prova(pid: int, s: Session = Depends(sessao)):
        p = obter(s, Prova, pid)
        for pq in s.exec(select(ProvaQuestao).where(ProvaQuestao.prova_id == pid)).all():
            s.delete(pq)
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

    return app
