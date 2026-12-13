# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Monta os dados de cada folha e compila os modelos Typst em PDF."""

from __future__ import annotations

import io
import json
import re
import shutil
import tempfile
from importlib.resources import files
from pathlib import Path
from typing import Literal

import segno
import segno.consts
import typst
from sqlmodel import Session

from ..config import pasta_imagens
from ..core import layout as L
from ..core.marca import ATRIBUICAO, COR_TINTA
from ..core.qr import letras, rotulos_do_tipo
from ..db import Prova
from ..servicos import TIPO_NOME, Folha, gabarito_legivel, montar_folhas
from . import imagens
from .formulas import modelo_texto, pasta_pacotes, sem_formatacao

Modo = Literal["cor", "pb"]

LARGURA_UTIL_MM = 82.0  # largura máxima de uma imagem no caderno (uma coluna)
LEGENDA_MM = 6.0  # faixa da instrução no alto da moldura do bloco
ALTURA_MAX_MM = 65.0


class ErroPDF(RuntimeError):
    """Falha ao compilar o PDF, com mensagem legível."""


def _modelo(nome: str) -> str:
    return files("hamming.pdf").joinpath(nome).read_text(encoding="utf-8")


def _ret(r: L.Retangulo) -> dict:
    x, y = L.para_pagina(r.x, r.y)
    return {"x": x, "y": y, "l": r.largura, "a": r.altura}


def dados_layout(questoes: int, alternativas: int) -> dict:
    """Posições do bloco em mm na página A4, a partir do contrato (core/layout.py)."""
    lay = L.layout(questoes, alternativas)
    # Moldura fina em volta do bloco, a 3 mm dos marcadores, com uma faixa no alto para a instrução.
    folga = L.MARCADOR_LADO / 2 + 3
    x0, y0 = L.para_pagina(-folga, -folga - LEGENDA_MM)
    x1, y1 = L.para_pagina(L.QUADRO_LARGURA + folga, lay.altura + folga)
    return {
        "marcador": L.MARCADOR_LADO,
        "marcadores": [list(L.para_pagina(x, y)) for x, y in lay.marcadores],
        "qr": _ret(lay.qr),
        # divisória fina entre o QR e a grade, na altura da faixa de conteúdo
        "divisoria": {
            "x": L.para_pagina(lay.divisoria_x, 0)[0],
            "y": L.para_pagina(0, L.MARGEM)[1],
            "a": lay.altura - L.BASE - L.MARGEM,
        },
        "rodape": _ret(lay.rodape),
        "moldura": {"x": x0, "y": y0, "l": x1 - x0, "a": y1 - y0},
        "legenda": LEGENDA_MM,
        "raio": L.DIAMETRO / 2,
        "rotulo": L.ROTULO,
        # bolhas[i][j] = centro da bolha j da linha i; rotulos[i] = onde vai o rótulo da linha i
        "bolhas": [
            [list(L.para_pagina(b.x, b.y)) for b in lay.bolhas if b.questao == i]
            for i in range(1, questoes + 1)
        ],
        "rotulos": [list(L.para_pagina(r.x, r.y)) for r in lay.rotulos],
    }


LOGO_NO_QR = 0.22  # lado da logo / lado do QR (spec/formato-qr.md, "Impressão")
BORDA_QR = 4

# Símbolo do Hamming (o mesmo de web/static/icone.svg), em 64×64.
_ICONE = (
    '<rect width="64" height="64" rx="12" fill="{fundo}"/><g transform="translate(12 19.5)">'
    '<circle cx="5" cy="6" r="4.3" fill="{claro}"/>'
    '<circle cx="15" cy="6" r="3.6" fill="none" stroke="{claro}" stroke-width="1.5"/>'
    '<circle cx="25" cy="6" r="4.3" fill="{claro}"/><circle cx="35" cy="6" r="4.3" fill="{claro}"/>'
    '<circle cx="5" cy="19" r="4.3" fill="{claro}"/><circle cx="15" cy="19" r="4.3" fill="{realce}"/>'
    '<circle cx="25" cy="19" r="4.3" fill="{claro}"/>'
    '<circle cx="35" cy="19" r="3.6" fill="none" stroke="{realce}" stroke-width="1.5"/></g>'
)


def _gerar_qr(texto: str) -> segno.QRCode:
    """GP3/GP2: autoria em modo byte (UTF-8 com ECI) + carga em modo alfanumérico, nível H."""
    autoria, carga = texto.split("\n")
    segmentos = [(autoria + "\n", segno.consts.MODE_BYTE)]
    if carga.startswith("GP1."):  # base64 tem minúsculas: não cabe no alfanumérico
        segmentos.append((carga, segno.consts.MODE_BYTE))
    else:
        segmentos.append((carga, segno.consts.MODE_ALPHANUMERIC))
    return segno.make(segmentos, error="h", encoding="utf-8", eci=True, micro=False, boost_error=False)


def _salvar_qr(texto: str, destino: Path, modo: Modo = "cor") -> None:
    """QR em SVG (1 unidade = 1 módulo) com a logo no centro, sobre um quadrado branco."""
    qr = _gerar_qr(texto)
    n = qr.symbol_size(border=0)[0]
    lado = int(n * LOGO_NO_QR) | 1  # ímpar: fica centrado na grade de módulos
    inicio = BORDA_QR + (n - lado) // 2
    cores = (
        {"fundo": COR_TINTA, "claro": "#FFF3C4", "realce": "#F2B49B"}
        if modo == "cor"
        else {"fundo": "#000000", "claro": "#FFFFFF", "realce": "#BBBBBB"}
    )
    saida = io.BytesIO()
    qr.save(saida, kind="svg", border=BORDA_QR, dark="#000000", light="#FFFFFF", xmldecl=False)
    svg = saida.getvalue().decode("utf-8").rstrip()
    if not svg.endswith("</svg>"):
        raise RuntimeError("SVG do QR inesperado")
    logo = (
        f'<rect x="{inicio - 1}" y="{inicio - 1}" width="{lado + 2}" height="{lado + 2}" fill="#FFFFFF"/>'
        f'<svg x="{inicio}" y="{inicio}" width="{lado}" height="{lado}" viewBox="0 0 64 64">'
        + _ICONE.format(**cores)
        + "</svg>"
    )
    destino.write_text(svg[: -len("</svg>")] + logo + "</svg>", encoding="utf-8")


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
        _salvar_qr(f.texto_qr, pasta / qr, modo)
        ab = letras(6)
        rotulos_linhas = [r for qi in f.fechadas for r in qi.linhas]
        lista.append(
            {
                "versao": f.versao,
                "aluno": f.aluno.nome if f.aluno else None,
                "turma": f.turma.nome if f.turma else None,
                "qr": qr,
                "abertas": len(f.abertas),
                "questoes": [
                    {
                        "numero": qi.numero,
                        "id": qi.questao.id,
                        "tipo": qi.tipo,
                        "enunciado": qi.questao.enunciado,
                        "markup": qi.questao.markup,
                        "imagem": _imagem(qi.questao.imagem, pasta, modo, cache),
                        "linhas_resposta": qi.questao.linhas_resposta,
                        "alternativas": [
                            {"letra": ab[j], "texto": a.texto} for j, a in enumerate(qi.alternativas)
                        ],
                        "itens": [
                            {"letra": ab[j].lower(), "texto": a.texto} for j, a in enumerate(qi.itens)
                        ],
                        "opcoes": [
                            {"numero": j + 1, "texto": a.texto} for j, a in enumerate(qi.opcoes)
                        ],
                    }
                    for qi in f.questoes
                ],
                "linhas": [
                    {
                        "rotulo": rotulos_linhas[i],
                        "bolhas": list(rotulos_do_tipo(f.dados.tipo_da_linha(i), f.dados.alternativas)),
                    }
                    for i in range(f.dados.questoes)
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
        "modo": modo,
        "layout": dados_layout(folhas[0].dados.questoes, prova.alternativas),
        "folhas": lista,
    }


def _preparar(modelo: str, dados: dict, pasta: Path) -> None:
    (pasta / "main.typ").write_text(_modelo(modelo), encoding="utf-8")
    (pasta / "texto.typ").write_text(modelo_texto(), encoding="utf-8")
    (pasta / "dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")


def _compilar(modelo: str, dados: dict, pasta: Path) -> bytes:
    _preparar(modelo, dados, pasta)
    try:
        return typst.compile(str(pasta / "main.typ"), root=str(pasta), format="pdf", package_path=pasta_pacotes())
    except Exception as erro:  # typst.TypstError e afins
        raise ErroPDF(f"Não foi possível gerar o PDF: {erro}") from erro


def _paginas_por_caderno(compilador) -> list[int]:
    """Quantas páginas cada caderno ocupa (sem as páginas em branco de separação)."""
    def paginas(rotulo: str) -> list[int]:
        return [int(v) for v in json.loads(compilador.query(rotulo, field="value"))]

    return [f - i + 1 for i, f in zip(paginas("<pagina-inicio>"), paginas("<pagina-fim>"))]


def igualar_cadernos(tamanhos: list[int], frente_verso: bool) -> tuple[int, list[int]]:
    """Páginas de cada caderno no PDF final e quantas em branco cada um ganha no fim.

    Todos os alunos recebem o mesmo número de páginas (o do maior caderno). Em frente e
    verso o número fica par, para cada aluno começar numa folha nova.
    """
    alvo = max(tamanhos)
    if frente_verso and alvo % 2:
        alvo += 1
    return alvo, [alvo - t for t in tamanhos]


def gerar_pdf_alunos(sessao: Session, prova: Prova, modo: Modo = "cor", frente_verso: bool = False) -> bytes:
    """Um PDF com, para cada aluno/versão, o caderno seguido da folha de respostas."""
    folhas = montar_folhas(sessao, prova)
    pasta = Path(tempfile.mkdtemp(prefix="hamming-"))
    try:
        dados = _dados_documento(prova, folhas, pasta, modo, frente_verso)
        _preparar("prova.typ", dados, pasta)
        try:
            # O mesmo compilador nas duas passadas: a segunda reaproveita quase tudo da primeira.
            compilador = typst.Compiler(str(pasta / "main.typ"), root=str(pasta), package_path=pasta_pacotes())
            _, brancas = igualar_cadernos(_paginas_por_caderno(compilador), frente_verso)
            return compilador.compile(format="pdf", sys_inputs={"brancas": ",".join(map(str, brancas))})
        except Exception as erro:  # typst.TypstError e afins
            raise ErroPDF(f"Não foi possível gerar o PDF: {erro}") from erro
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


def _resumo(texto: str, tamanho: int = 90) -> str:
    """Começo do enunciado, sem cortar uma fórmula \\( … \\) ou \\[ … \\] no meio."""
    texto = " ".join(texto.split())
    if len(texto) <= tamanho:
        return texto
    corte = tamanho - 1
    for m in re.finditer(r"\\\((.*?)\\\)|\\\[(.*?)\\\]", texto):
        if m.start() < corte < m.end():
            corte = m.end() if m.end() <= tamanho + 60 else m.start()
            break
    return texto[:corte].rstrip() + "…"


def questoes_originais(folha: Folha) -> list[dict]:
    """Todas as questões pela numeração original (abertas primeiro), com tipo e peso."""
    abertas = list(folha.abertas)
    fechadas = list(folha.fechadas)
    por_numero = {qi.numero: qi for qi in abertas}
    for k, qi in enumerate(fechadas):
        por_numero[folha.dados.ordem_original[k]] = qi
    def markup_valido(qi) -> bool:
        # cortar a marcação no meio pode quebrá-la: aí o resumo sai como texto simples
        return qi.questao.markup and validar_markup(_resumo(sem_formatacao(qi.questao.enunciado))) is None

    return [
        {
            "numero": n,
            "enunciado": _resumo(sem_formatacao(qi.questao.enunciado)),
            "markup": markup_valido(qi),
            "tipo": TIPO_NOME.get(qi.tipo, qi.tipo),
            "peso": f"{qi.peso:g}".replace(".", ","),
        }
        for n, qi in sorted(por_numero.items())
    ]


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
        "abertas": [qi.numero for qi in folhas[0].abertas],
        "questoes": questoes_originais(folhas[0]),
        "versoes": [
            {
                "versao": f.versao,
                "aluno": f.aluno.nome if f.aluno else "",
                "gabarito": [[str(n), r] for n, r in gabarito_legivel(f)],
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
        typst.compile(str(pasta / "main.typ"), root=str(pasta), format="pdf", package_path=pasta_pacotes())
        return None
    except Exception as erro:
        return str(erro).strip().splitlines()[0] if str(erro).strip() else "erro de formatação"
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
