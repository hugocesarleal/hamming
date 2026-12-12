# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Monta os dados de cada folha e compila os modelos Typst em PDF."""

from __future__ import annotations

import json
import shutil
import tempfile
from importlib.resources import files
from pathlib import Path
from typing import Literal

import segno
import typst
from sqlmodel import Session

from ..config import pasta_imagens
from ..core import layout as L
from ..core.marca import ATRIBUICAO, COR_TINTA
from ..core.qr import letras
from ..db import Prova
from ..servicos import Folha, montar_folhas
from . import imagens

Modo = Literal["cor", "pb"]

LARGURA_UTIL_MM = 150.0  # largura máxima de uma imagem no caderno
ALTURA_MAX_MM = 65.0


class ErroPDF(RuntimeError):
    """Falha ao compilar o PDF, com mensagem legível."""


def _modelo(nome: str) -> str:
    return files("hamming.pdf").joinpath(nome).read_text(encoding="utf-8")


def _ret(r: L.Retangulo) -> dict:
    x, y = L.para_pagina(r.x, r.y)
    return {"x": x, "y": y, "l": r.largura, "a": r.altura}


def dados_layout(questoes: int, alternativas: int) -> dict:
    """Posições da folha em mm na página A4, a partir do contrato (core/layout.py)."""
    lay = L.layout(questoes, alternativas)
    ab = letras(alternativas)
    x_instr, y_instr = L.para_pagina(L.REGIAO_GRADE.x, 47.0)
    return {
        "marcador": L.MARCADOR_LADO,
        "marcadores": [list(L.para_pagina(x, y)) for x, y in L.MARCADORES],
        "qr": _ret(L.REGIAO_QR),
        "nome": _ret(L.REGIAO_NOME),
        "info": _ret(L.REGIAO_INFO),
        "rodape": _ret(L.REGIAO_RODAPE),
        "instrucoes": {"x": x_instr, "y": y_instr, "l": L.REGIAO_GRADE.largura},
        "raio": L.DIAMETRO / 2,
        "rotulo": L.ROTULO,
        "bolhas": [[*L.para_pagina(b.x, b.y), ab[b.alternativa]] for b in lay.bolhas],
        "rotulos": [[*L.para_pagina(r.x, r.y), r.questao] for r in lay.rotulos],
    }


def _salvar_qr(texto: str, destino: Path) -> None:
    qr = segno.make(texto, error="m", encoding="utf-8", eci=True, micro=False, boost_error=False)
    qr.save(destino, kind="svg", border=4, dark="#000000", light="#FFFFFF", xmldecl=False)


def _imagem(nome: str | None, pasta: Path, modo: Modo, cache: dict) -> dict | None:
    if not nome:
        return None
    if nome not in cache:
        origem = pasta_imagens() / nome
        if not origem.exists():
            raise ErroPDF(f"Imagem não encontrada: {nome}")
        destino = pasta / f"img-{len(cache)}.png"
        largura_px, altura_px = imagens.preparar(origem, destino, modo)
        largura_natural = largura_px / 150 * 25.4  # tamanho a 150 dpi
        largura = min(LARGURA_UTIL_MM, largura_natural, ALTURA_MAX_MM * largura_px / altura_px)
        cache[nome] = {"arquivo": destino.name, "largura": round(largura, 2)}
    return cache[nome]


def _dados_documento(prova: Prova, folhas: list[Folha], pasta: Path, modo: Modo, frente_verso: bool) -> dict:
    cache: dict = {}
    lista = []
    for f in folhas:
        qr = f"qr-{f.versao}.svg"
        _salvar_qr(f.texto_qr, pasta / qr)
        ab = letras(prova.alternativas)
        lista.append(
            {
                "versao": f.versao,
                "aluno": f.aluno.nome if f.aluno else None,
                "turma": f.turma.nome if f.turma else None,
                "qr": qr,
                "questoes": [
                    {
                        "numero": qi.numero,
                        "enunciado": qi.questao.enunciado,
                        "markup": qi.questao.markup,
                        "imagem": _imagem(qi.questao.imagem, pasta, modo, cache),
                        "alternativas": [
                            {"letra": ab[j], "texto": a.texto} for j, a in enumerate(qi.alternativas)
                        ],
                    }
                    for qi in f.questoes
                ],
            }
        )
    return {
        "titulo": prova.titulo,
        "disciplina": prova.disciplina,
        "professor": prova.professor,
        "data": prova.data.strftime("%d/%m/%Y") if prova.data else "",
        "instrucoes": prova.instrucoes,
        "autoria": ATRIBUICAO,
        "frente_verso": frente_verso,
        "cores": {"destaque": COR_TINTA if modo == "cor" else "#000000", "suave": "#555555"},
        "layout": dados_layout(len(folhas[0].questoes), prova.alternativas),
        "folhas": lista,
    }


def _compilar(modelo: str, dados: dict, pasta: Path) -> bytes:
    (pasta / "main.typ").write_text(_modelo(modelo), encoding="utf-8")
    (pasta / "dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    try:
        return typst.compile(str(pasta / "main.typ"), root=str(pasta), format="pdf")
    except Exception as erro:  # typst.TypstError e afins
        raise ErroPDF(f"Não foi possível gerar o PDF: {erro}") from erro


def gerar_pdf_alunos(sessao: Session, prova: Prova, modo: Modo = "cor", frente_verso: bool = False) -> bytes:
    """Um PDF com, para cada aluno/versão, o caderno seguido da folha de respostas."""
    folhas = montar_folhas(sessao, prova)
    pasta = Path(tempfile.mkdtemp(prefix="hamming-"))
    try:
        return _compilar("prova.typ", _dados_documento(prova, folhas, pasta, modo, frente_verso), pasta)
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


def gerar_pdf_professor(sessao: Session, prova: Prova) -> bytes:
    """Página só do professor: chave da prova e gabarito de cada versão."""
    folhas = montar_folhas(sessao, prova)
    dados = {
        "titulo": prova.titulo,
        "disciplina": prova.disciplina,
        "data": prova.data.strftime("%d/%m/%Y") if prova.data else "",
        "chave": prova.chave,
        "prova_id": prova.prova_id,
        "autoria": ATRIBUICAO,
        "destaque": COR_TINTA,
        "nota_maxima": f"{prova.nota_maxima:g}",
        "versoes": [
            {
                "versao": f.versao,
                "aluno": f.aluno.nome if f.aluno else "",
                "gabarito": f.gabarito,
                "ordem": [str(o) for o in f.dados.ordem_original],
            }
            for f in folhas
        ],
    }
    pasta = Path(tempfile.mkdtemp(prefix="hamming-"))
    try:
        return _compilar("professor.typ", dados, pasta)
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


def validar_markup(texto: str) -> str | None:
    """Compila um trecho em marcação Typst; devolve a mensagem de erro ou ``None``."""
    pasta = Path(tempfile.mkdtemp(prefix="hamming-"))
    try:
        (pasta / "dados.json").write_text(json.dumps({"t": texto}, ensure_ascii=False), encoding="utf-8")
        (pasta / "main.typ").write_text('#eval(json("dados.json").t, mode: "markup")', encoding="utf-8")
        typst.compile(str(pasta / "main.typ"), root=str(pasta), format="pdf")
        return None
    except Exception as erro:
        return str(erro).strip().splitlines()[0] if str(erro).strip() else "erro de formatação"
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
