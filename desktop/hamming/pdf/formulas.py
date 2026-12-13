# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Fórmulas em LaTeX no texto das questões: ``\\( … \\)`` na linha, ``\\[ … \\]`` destacada.

A conversão para o PDF é feita pelo pacote Typst ``mitex``, que vai junto com o Hamming em
``pdf/pacotes`` (funciona sem internet). ``texto.typ`` é o mesmo código usado no caderno.
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
from functools import lru_cache
from importlib.resources import as_file, files
from pathlib import Path

import typst

FORMULA = re.compile(r"\\\((.*?)\\\)|\\\[(.*?)\\\]", re.S)


class ErroFormula(ValueError):
    """Fórmula que não pôde ser convertida, com mensagem legível."""


def pasta_pacotes() -> str:
    with as_file(files("hamming.pdf").joinpath("pacotes")) as p:
        return str(p)


def modelo_texto() -> str:
    return files("hamming.pdf").joinpath("texto.typ").read_text(encoding="utf-8")


def formulas_de(texto: str) -> list[str]:
    """O LaTeX de cada fórmula do texto, na ordem."""
    return [a if a is not None else b for a, b in FORMULA.findall(texto or "")]


#: Marcas dos botões de formatação do editor: <b>, <i>, <u> e <cor=#RRGGBB> (ver texto.typ).
FORMATACAO = re.compile(r"</?(?:b|i|u)>|<cor=#[0-9A-Fa-f]{6}>|</cor>")


def sem_formatacao(texto: str | None) -> str:
    """O texto sem as marcas de negrito, itálico, sublinhado e cor (para listas e buscas)."""
    return FORMATACAO.sub("", texto or "")


def tem_formula(texto: str) -> bool:
    return bool(FORMULA.search(texto or ""))


def _mensagem(erro: Exception) -> str:
    linhas = [l.strip() for l in str(erro).splitlines() if l.strip()]
    msg = next((l for l in linhas if "error" in l.lower() or "erro" in l.lower()), linhas[0] if linhas else "")
    msg = re.sub(r"^.*?error:\s*", "", msg)
    return msg or "não foi possível ler a fórmula"


def _compilar(fonte: str, dados: dict, formato: str) -> bytes:
    pasta = Path(tempfile.mkdtemp(prefix="hamming-f-"))
    try:
        (pasta / "texto.typ").write_text(modelo_texto(), encoding="utf-8")
        (pasta / "dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        (pasta / "main.typ").write_text(fonte, encoding="utf-8")
        return typst.compile(str(pasta / "main.typ"), root=str(pasta), format=formato, package_path=pasta_pacotes())
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


_PREVIA = """#import "texto.typ": com-formulas
#set page(width: auto, height: auto, margin: 1pt, fill: none)
#set text(size: 13pt, fill: rgb("#1f2a24"))
#let d = json("dados.json")
#com-formulas(d.t)
"""


@lru_cache(maxsize=512)
def formula_svg(latex: str, destacada: bool = False) -> bytes:
    """Desenha uma fórmula em SVG (prévia no editor). Levanta ErroFormula se não der."""
    latex = latex.strip()
    if not latex:
        raise ErroFormula("a fórmula está vazia")
    texto = f"\\[{latex}\\]" if destacada else f"\\({latex}\\)"
    try:
        return _compilar(_PREVIA, {"t": texto}, "svg")
    except Exception as erro:
        raise ErroFormula(_mensagem(erro)) from erro


def _chaves_desbalanceadas(latex: str) -> bool:
    nivel = 0
    escapado = False
    for c in latex:
        if escapado:
            escapado = False
        elif c == "\\":
            escapado = True
        elif c == "{":
            nivel += 1
        elif c == "}":
            nivel -= 1
            if nivel < 0:
                return True
    return nivel != 0


def validar_formulas(textos: list[str]) -> str | None:
    """Confere todas as fórmulas dos textos; devolve a mensagem do primeiro problema ou None."""
    todas = [f for t in textos for f in formulas_de(t)]
    for t in textos:
        # delimitador aberto e não fechado: avisa em vez de imprimir "\(" solto
        sobra = FORMULA.sub("", t or "")
        if "\\(" in sobra or "\\[" in sobra:
            return "Há uma fórmula aberta com \\( ou \\[ sem o fechamento \\) ou \\]."
    for f in todas:
        if _chaves_desbalanceadas(f):
            return f"A fórmula “{f[:40]}” tem uma chave {{ sem par }}."
        try:
            formula_svg(f)
        except ErroFormula as erro:
            return f"Não consegui ler a fórmula “{f[:40]}”: {erro}"
    return None
