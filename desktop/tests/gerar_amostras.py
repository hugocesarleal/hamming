# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Gera fotos sintéticas de gabaritos preenchidos, para testar o leitor do celular.

Parte da 1ª página de verdade do caderno (o mesmo PDF que o professor imprime), preenche as
bolhas do bloco de respostas como um aluno faria e simula a foto: perspectiva, inclinação, luz desigual, desfoque, ruído e JPEG.

    python tests/gerar_amostras.py      →  spec/amostras/*.jpg + spec/amostras/amostras.json

As fotos são dados de teste, não contrato: o leitor Kotlin precisa acertar todas.
"""

from __future__ import annotations

import io
import json
import math
import random
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

import pypdfium2 as pdfium  # noqa: E402
import zxingcpp  # noqa: E402
from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: E402
from sqlmodel import Session  # noqa: E402

from hamming.core import layout as L  # noqa: E402
from hamming.core.correcao import corrigir  # noqa: E402
from hamming.db import Alternativa, Aluno, ProvaQuestao, Questao, Turma, criar_engine  # noqa: E402
from hamming.pdf import gerar_pdf_alunos  # noqa: E402
from hamming.servicos import montar_folhas, nova_prova  # noqa: E402

PASTA = RAIZ.parent / "spec" / "amostras"
DPI = 200  # resolução da folha "real" antes de virar foto


# --- provas de exemplo ------------------------------------------------------------------------


def _prova(sessao, titulo, n, alternativas=5, chave="K7QM-2XPA-9TRD", aluno="Maria Souza", tipos=None):
    turma = Turma(nome="1º A")
    sessao.add(turma)
    sessao.commit()
    sessao.add(Aluno(turma_id=turma.id, nome=aluno, numero=1))
    questoes = []
    for k in range(n):
        tipo = tipos[k] if tipos else "multipla"
        q = Questao(enunciado=f"Questão {k + 1}", tipo=tipo)
        sessao.add(q)
        sessao.commit()
        if tipo == "multipla":
            for j in range(alternativas):
                sessao.add(Alternativa(questao_id=q.id, ordem=j, texto=f"alt {j}", correta=j == k % alternativas))
        elif tipo == "vf":
            sessao.add(Alternativa(questao_id=q.id, ordem=0, texto="Verdadeiro", correta=k % 2 == 0))
            sessao.add(Alternativa(questao_id=q.id, ordem=1, texto="Falso", correta=k % 2 == 1))
        elif tipo == "associacao":
            for j, par in enumerate([2, 0, 1]):
                sessao.add(Alternativa(questao_id=q.id, ordem=j, texto=f"item {j}", coluna=0, par=par))
            for j in range(4):
                sessao.add(Alternativa(questao_id=q.id, ordem=j, texto=f"opção {j}", coluna=1))
        elif tipo == "ordenacao":
            for j in range(4):
                sessao.add(Alternativa(questao_id=q.id, ordem=j, texto=f"passo {j}"))
        questoes.append(q)
    sessao.commit()
    prova = nova_prova(titulo=titulo, turma_id=turma.id, alternativas=alternativas, chave=chave)
    sessao.add(prova)
    sessao.commit()
    for ordem, q in enumerate(questoes):
        sessao.add(ProvaQuestao(prova_id=prova.id, questao_id=q.id, ordem=ordem))
    sessao.commit()
    return prova


def _folha_renderizada(sessao, prova, dpi=200):
    folha = montar_folhas(sessao, prova)[0]
    pdf = pdfium.PdfDocument(gerar_pdf_alunos(sessao, prova, modo="pb"))
    pagina = pdf[0]  # o bloco de respostas fica na 1ª página do caderno
    img = pagina.render(scale=dpi / 72).to_pil().convert("L")
    pdf.close()
    # Cada geração sorteia um nonce novo: o texto que vale é o impresso nesta folha.
    lidos = zxingcpp.read_barcodes(img)
    assert len(lidos) == 1, "QR da folha não lido"
    return folha, img, lidos[0].text


# --- preenchimento ----------------------------------------------------------------------------


def _mm_px(v: float, dpi: int = DPI) -> float:
    return v * dpi / 25.4


def _marcar(draw, cx, cy, rng, cor, dpi):
    """Bolinha preenchida à mão: um pouco menor, deslocada e irregular."""
    r = _mm_px(L.DIAMETRO / 2, dpi) * rng.uniform(0.78, 0.98)
    dx, dy = rng.uniform(-0.12, 0.12) * r, rng.uniform(-0.12, 0.12) * r
    pontos = []
    for k in range(28):
        ang = 2 * math.pi * k / 28
        rr = r * rng.uniform(0.86, 1.04)
        pontos.append((cx + dx + rr * math.cos(ang), cy + dy + rr * math.sin(ang)))
    draw.polygon(pontos, fill=cor)


def _preencher(img, folha, respostas, rng, cor=(25, 55), dpi=DPI):
    lay = L.layout(folha.dados.questoes, folha.dados.alternativas)
    draw = ImageDraw.Draw(img)
    for i, r in enumerate(respostas):
        if r == "-":
            marcadas = []
        elif r == "*":
            marcadas = ["A", "B"]  # duas bolhas marcadas na mesma linha
        else:
            marcadas = [r]
        for letra in marcadas:
            j = "ABCDEF".index(letra)
            b = lay.bolha(i + 1, j)
            x, y = L.para_pagina(b.x, b.y)
            _marcar(draw, _mm_px(x, dpi), _mm_px(y, dpi), rng, rng.randint(*cor), dpi)


def _respostas(folha, rng, branco=0.0, dupla=0.0, acerto=0.7):
    saida = []
    for i, g in enumerate(folha.dados.gabarito):
        sorteio = rng.random()
        if sorteio < branco:
            saida.append("-")
        elif sorteio < branco + dupla:
            saida.append("*")
        elif rng.random() < acerto:
            saida.append(g)
        else:
            saida.append(rng.choice("ABCDEF"[: folha.dados.bolhas_na_linha(i)]))
    return "".join(saida)


# --- "fotografar" -----------------------------------------------------------------------------


def _resolver(a, b):
    n = len(b)
    m = [linha[:] + [b[i]] for i, linha in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def _coeficientes(destino, origem):
    """Coeficientes do Image.PERSPECTIVE: para cada ponto da foto, onde buscar na folha."""
    a, b = [], []
    for (x, y), (u, v) in zip(destino, origem):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    return _resolver(a, b)


def _so_o_bloco(img, folha, dpi):
    """Recorta a página em volta do bloco, como quem fotografa só o gabarito."""
    lay = L.layout(folha.dados.questoes, folha.dados.alternativas)
    x0, y0 = L.para_pagina(-15, -18)
    x1, y1 = L.para_pagina(L.QUADRO_LARGURA + 15, lay.altura + 15)
    return img.crop(tuple(round(_mm_px(v, dpi)) for v in (x0, y0, x1, y1)))


def fotografar(folha_img, rng, *, largura=1500, altura=2000, inclinacao=4.0, perspectiva=0.04,
               ocupacao=0.86, girar=0, luz=(0.7, 1.0), desfoque=1.0, ruido=6.0, fundo=70, qualidade=80):
    w, h = folha_img.size
    escala = min(largura * ocupacao / w, altura * ocupacao / h)
    cx, cy = largura / 2 + rng.uniform(-0.03, 0.03) * largura, altura / 2 + rng.uniform(-0.03, 0.03) * altura
    ang = math.radians(rng.uniform(-inclinacao, inclinacao))
    cantos = []
    for px, py in [(0, 0), (w, 0), (w, h), (0, h)]:
        x, y = (px - w / 2) * escala, (py - h / 2) * escala
        x, y = x * math.cos(ang) - y * math.sin(ang), x * math.sin(ang) + y * math.cos(ang)
        cantos.append((cx + x + rng.uniform(-perspectiva, perspectiva) * largura,
                       cy + y + rng.uniform(-perspectiva, perspectiva) * altura))
    coef = _coeficientes(cantos, [(0, 0), (w, 0), (w, h), (0, h)])
    pagina = folha_img.transform((largura, altura), Image.PERSPECTIVE, coef, Image.BICUBIC, fillcolor=0)
    mascara = Image.new("L", folha_img.size, 255).transform((largura, altura), Image.PERSPECTIVE, coef, Image.BILINEAR, fillcolor=0)
    foto = Image.effect_noise((largura, altura), 18).point(lambda v: fundo + (v - 128) * 0.25)
    foto.paste(pagina, (0, 0), mascara)
    # luz desigual: gradiente diagonal
    grad = Image.linear_gradient("L").rotate(rng.uniform(0, 360)).resize((largura, altura))
    lo, hi = luz
    grad = grad.point(lambda v: int(255 * (lo + (hi - lo) * v / 255)))
    foto = ImageChops.multiply(foto, grad)
    if desfoque:
        foto = foto.filter(ImageFilter.GaussianBlur(desfoque))
    if ruido:
        foto = Image.blend(foto, Image.effect_noise(foto.size, 64).point(lambda v: max(0, min(255, v))), ruido / 100)
    if girar:
        foto = foto.rotate(girar, expand=True)
    saida = io.BytesIO()
    foto.save(saida, "JPEG", quality=qualidade)
    return saida.getvalue()


# --- casos ------------------------------------------------------------------------------------


def casos():
    return [
        # nome, prova, opções de preenchimento, opções da foto
        ("reta", dict(n=20), dict(), dict(inclinacao=1.5, perspectiva=0.015)),
        ("inclinada", dict(n=30), dict(), dict(inclinacao=9, perspectiva=0.06, luz=(0.55, 1.0))),
        ("de_cabeca", dict(n=25, alternativas=4), dict(), dict(girar=180)),
        ("paisagem", dict(n=15), dict(), dict(girar=90, largura=1600, altura=2100)),
        # 12 MP, como a foto de um celular comum: QRs densos precisam dessa resolução
        ("branco_e_dupla", dict(n=40), dict(branco=0.15, dupla=0.1), dict(largura=3000, altura=4000, desfoque=1.6, dpi=300)),
        ("cheia_90", dict(n=90), dict(), dict(largura=3000, altura=4000, desfoque=1.4, luz=(0.5, 0.95), dpi=300)),
        # só o bloco no quadro, de perto (foto deitada, como o celular na horizontal)
        ("so_o_bloco", dict(n=16), dict(), dict(bloco=True, largura=2000, altura=1500, inclinacao=5, perspectiva=0.05)),
        ("so_o_bloco_girado", dict(n=40, alternativas=4), dict(), dict(bloco=True, largura=2000, altura=1500, girar=270)),
        ("lapis", dict(n=30, alternativas=4), dict(cor=(95, 125)), dict(luz=(0.65, 0.95))),
        ("mista", dict(n=6, alternativas=4, tipos=["aberta", "multipla", "vf", "associacao", "ordenacao", "vf"]),
         dict(branco=0.1), dict(inclinacao=6, perspectiva=0.04)),
        ("pequena_longe", dict(n=12, alternativas=3), dict(), dict(ocupacao=0.5, largura=3000, altura=4000, dpi=300)),
    ]


def main() -> None:
    PASTA.mkdir(parents=True, exist_ok=True)
    for antiga in PASTA.glob("*.jpg"):
        antiga.unlink()
    indice = []
    for k, (nome, op_prova, op_marca, op_foto) in enumerate(casos()):
        rng = random.Random(1000 + k)
        engine = criar_engine(":memory:")
        with Session(engine) as s:
            prova = _prova(s, f"Amostra {nome}", **op_prova)
            dpi = op_foto.pop("dpi", DPI)
            folha, img, texto_qr = _folha_renderizada(s, prova, dpi)
            cor = op_marca.pop("cor", (25, 55))
            respostas = _respostas(folha, rng, **op_marca)
            _preencher(img, folha, respostas, rng, cor, dpi)
            if op_foto.pop("bloco", False):
                img = _so_o_bloco(img, folha, dpi)
            jpg = fotografar(img, rng, **op_foto)
            arquivo = f"{nome}.jpg"
            (PASTA / arquivo).write_bytes(jpg)
            r = corrigir(folha.dados, respostas)
            indice.append({
                "caso": nome,
                "arquivo": arquivo,
                "senha": prova.chave,
                "texto_qr": texto_qr,
                "dados": folha.dados.para_json(),
                "respostas": respostas,
                "nota": r.nota,
            })
            print(f"{arquivo}: {len(jpg) // 1024} KB, {folha.dados.questoes} linhas")
    (PASTA / "amostras.json").write_text(json.dumps(indice, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
