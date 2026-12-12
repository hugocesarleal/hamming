# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Testes do PDF: a folha impressa precisa bater ao milímetro com o contrato."""

import pytest

pdfium = pytest.importorskip("pypdfium2")
zxingcpp = pytest.importorskip("zxingcpp")

from PIL import Image  # noqa: E402

from conftest import criar_questao  # noqa: E402
from hamming.core import layout as L  # noqa: E402
from hamming.core.qr import decodificar, derivar_chave, ler_prova_id  # noqa: E402
from hamming.db import Aluno, ProvaQuestao, Turma  # noqa: E402
from hamming.pdf import gerar_pdf_alunos, gerar_pdf_professor, validar_markup  # noqa: E402
from hamming.pdf.imagens import converter_pb, luminancia  # noqa: E402
from hamming.servicos import montar_folhas, nova_prova  # noqa: E402

DPI = 300
PX_MM = DPI / 25.4


@pytest.fixture(autouse=True)
def dados_temporarios(tmp_path, monkeypatch):
    monkeypatch.setenv("HAMMING_DADOS", str(tmp_path / "dados"))


def renderizar(pdf: bytes, pagina: int, dpi: int = DPI) -> Image.Image:
    doc = pdfium.PdfDocument(pdf)
    return doc[pagina].render(scale=dpi / 72).to_pil().convert("L")


def caixa_preta(img: Image.Image, cx_mm: float, cy_mm: float) -> tuple[float, float, float, float]:
    """Bordas (em mm) do quadrado preto em volta do ponto esperado."""
    px = img.load()
    cx, cy = round(cx_mm * PX_MM), round(cy_mm * PX_MM)
    assert px[cx, cy] < 60, "não há marcador onde deveria"

    def andar(dx, dy):
        x, y = cx, cy
        while px[x + dx, y + dy] < 128:
            x, y = x + dx, y + dy
        return x, y

    esq, dir_ = andar(-1, 0)[0], andar(1, 0)[0]
    topo, base = andar(0, -1)[1], andar(0, 1)[1]
    return esq / PX_MM, topo / PX_MM, (dir_ + 1) / PX_MM, (base + 1) / PX_MM


def test_marcadores_na_posicao_do_contrato(sessao, prova_pronta):
    pdf = gerar_pdf_alunos(sessao, prova_pronta)
    paginas = len(pdfium.PdfDocument(pdf))
    folha = renderizar(pdf, paginas - 1)  # última página: folha do último aluno
    meio = L.MARCADOR_LADO / 2
    for x, y in L.MARCADORES:
        cx, cy = L.para_pagina(x, y)
        esq, topo, dir_, base = caixa_preta(folha, cx, cy)
        assert esq == pytest.approx(cx - meio, abs=0.25)
        assert dir_ == pytest.approx(cx + meio, abs=0.25)
        assert topo == pytest.approx(cy - meio, abs=0.25)
        assert base == pytest.approx(cy + meio, abs=0.25)


def test_bolhas_vazias_no_centro_e_contorno_no_raio(sessao, prova_pronta):
    pdf = gerar_pdf_alunos(sessao, prova_pronta)
    folha = renderizar(pdf, len(pdfium.PdfDocument(pdf)) - 1)
    px = folha.load()
    lay = L.layout(6, 4)
    r = L.DIAMETRO / 2
    for b in lay.bolhas:
        cx, cy = L.para_pagina(b.x, b.y)
        # anel: em algum ponto perto do raio há traço escuro
        anel = [px[round((cx + dx) * PX_MM), round(cy * PX_MM)] for dx in (r - 0.15, r, r + 0.1)]
        assert min(anel) < 170
        # fora do anel (1 mm além) é papel em branco
        assert px[round((cx + r + 1.0) * PX_MM), round(cy * PX_MM)] > 230


def _qr_lido(img: Image.Image) -> str | None:
    lidos = zxingcpp.read_barcodes(img, formats=zxingcpp.BarcodeFormat.QRCode)
    return lidos[0].text if lidos else None


def _conteudo(texto: str, prova):
    """O nonce muda a cada geração; compara o conteúdo decifrado."""
    return decodificar(texto, derivar_chave(prova.chave, ler_prova_id(texto)))


def test_qr_impresso_e_legivel_e_igual_ao_gerado(sessao, prova_pronta):
    pdf = gerar_pdf_alunos(sessao, prova_pronta)
    folhas = montar_folhas(sessao, prova_pronta)
    img = renderizar(pdf, len(pdfium.PdfDocument(pdf)) - 1)
    lido = _qr_lido(img)
    assert lido.startswith("Gerado por Hamming © Hugo Leal\nGP1.")
    assert _conteudo(lido, prova_pronta) == folhas[-1].dados


def test_pior_caso_75_questoes_nome_longo_lido_em_150_dpi(sessao):
    """QR mais denso possível; 150 dpi ≈ foto de celular a ~30 cm."""
    turma = Turma(nome="3º Ano B — Noturno")
    sessao.add(turma)
    sessao.commit()
    sessao.add(Aluno(turma_id=turma.id, nome="Maria Eduarda de Albuquerque Cavalcanti Sant'Anna", numero=1))
    prova = nova_prova(titulo="Simulado", turma_id=turma.id, alternativas=5, nota_maxima=8.5)
    sessao.add(prova)
    sessao.commit()
    for k in range(75):
        q = criar_questao(sessao, f"Q{k}", n=5, correta=k % 5)
        sessao.add(ProvaQuestao(prova_id=prova.id, questao_id=q.id, ordem=k, peso=1 + (k % 3) * 0.5))
    sessao.commit()
    pdf = gerar_pdf_alunos(sessao, prova)
    esperado = montar_folhas(sessao, prova)[0].dados
    img = renderizar(pdf, len(pdfium.PdfDocument(pdf)) - 1, dpi=150)
    assert _conteudo(_qr_lido(img), prova) == esperado


def test_frente_e_verso_cada_versao_comeca_em_pagina_impar(sessao, prova_pronta):
    simples = len(pdfium.PdfDocument(gerar_pdf_alunos(sessao, prova_pronta)))
    duplex = len(pdfium.PdfDocument(gerar_pdf_alunos(sessao, prova_pronta, frente_verso=True)))
    assert duplex >= simples
    assert duplex % 2 == 1  # a última folha termina numa página ímpar (frente)


def test_pdf_do_professor_tem_a_chave(sessao, prova_pronta):
    pdf = gerar_pdf_professor(sessao, prova_pronta)
    texto = pdfium.PdfDocument(pdf)[0].get_textpage().get_text_range()
    assert prova_pronta.chave in texto
    assert "não distribua" in texto


def test_rodape_de_autoria_na_folha(sessao, prova_pronta):
    pdf = gerar_pdf_alunos(sessao, prova_pronta)
    doc = pdfium.PdfDocument(pdf)
    texto = doc[len(doc) - 1].get_textpage().get_text_range()
    assert "Gerado por Hamming © Hugo Leal" in texto


def test_validar_markup():
    assert validar_markup("Fórmula $x^2 + 1$ e *negrito*") is None
    assert validar_markup("Fórmula quebrada $x^2") is not None


def test_pb_separa_cores_de_luminancia_parecida():
    img = Image.new("RGB", (300, 100), "white")
    vermelho, verde = (200, 30, 30), (30, 110, 30)  # luminâncias próximas
    assert abs(luminancia(vermelho) - luminancia(verde)) < 40
    img.paste(vermelho, (20, 20, 120, 80))
    img.paste(verde, (180, 20, 280, 80))
    pb = converter_pb(img)
    assert pb.mode == "L"
    a, b = pb.getpixel((70, 50)), pb.getpixel((230, 50))
    assert abs(a - b) >= 60
    assert pb.getpixel((5, 5)) == 255  # fundo branco puro


def test_pb_de_foto_vira_cinza_com_fundo_branco():
    img = Image.radial_gradient("L").convert("RGB").resize((200, 200))
    pb = converter_pb(img)
    assert pb.mode == "L"
    assert pb.getextrema()[0] < 20 and pb.getextrema()[1] == 255
