# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Testes do PDF: a folha impressa precisa bater ao milímetro com o contrato."""

import pytest

pdfium = pytest.importorskip("pypdfium2")
zxingcpp = pytest.importorskip("zxingcpp")

from PIL import Image  # noqa: E402

from conftest import criar_questao  # noqa: E402
from hamming.core import layout as L  # noqa: E402
from hamming.core.qr import decodificar, derivar_chave, ler_prova_id  # noqa: E402
from hamming.db import Aluno, ProvaQuestao, Questao, Turma  # noqa: E402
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
    folha = renderizar(pdf, 0)  # 1ª página do caderno: bloco de respostas
    meio = L.MARCADOR_LADO / 2
    for x, y in L.layout(6, 4).marcadores:
        cx, cy = L.para_pagina(x, y)
        esq, topo, dir_, base = caixa_preta(folha, cx, cy)
        assert esq == pytest.approx(cx - meio, abs=0.25)
        assert dir_ == pytest.approx(cx + meio, abs=0.25)
        assert topo == pytest.approx(cy - meio, abs=0.25)
        assert base == pytest.approx(cy + meio, abs=0.25)


def test_bolhas_vazias_no_centro_e_contorno_no_raio(sessao, prova_pronta):
    pdf = gerar_pdf_alunos(sessao, prova_pronta)
    folha = renderizar(pdf, 0)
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
    img = renderizar(pdf, 0)
    lido = _qr_lido(img)
    assert lido.startswith("Gerado por Hamming © Hugo Leal\nGP3.")
    assert _conteudo(lido, prova_pronta) == folhas[0].dados


def test_pior_caso_75_questoes_nome_longo_lido_em_100_dpi(sessao):
    """QR mais denso possível, com a logo no centro. No GP1 (sem logo) precisava de 150 dpi."""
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
    img = renderizar(pdf, 0, dpi=100)
    assert _conteudo(_qr_lido(img), prova) == esperado


def test_frente_e_verso_cada_versao_comeca_em_pagina_impar(sessao, prova_pronta):
    simples = len(pdfium.PdfDocument(gerar_pdf_alunos(sessao, prova_pronta)))
    pdf = gerar_pdf_alunos(sessao, prova_pronta, frente_verso=True)
    doc = pdfium.PdfDocument(pdf)
    assert len(doc) >= simples
    # o bloco de respostas (com QR) fica sempre numa frente: páginas 1, 3, 5…
    com_qr = [i for i in range(len(doc)) if _qr_lido(renderizar(pdf, i, dpi=100))]
    assert len(com_qr) == len(montar_folhas(sessao, prova_pronta))
    assert all(i % 2 == 0 for i in com_qr)


def test_pdf_do_professor_tem_a_chave(sessao, prova_pronta):
    pdf = gerar_pdf_professor(sessao, prova_pronta)
    texto = pdfium.PdfDocument(pdf)[0].get_textpage().get_text_range()
    assert prova_pronta.chave in texto
    assert "não distribua" in texto


def test_rodape_de_autoria_na_folha(sessao, prova_pronta):
    pdf = gerar_pdf_alunos(sessao, prova_pronta)
    doc = pdfium.PdfDocument(pdf)
    texto = doc[0].get_textpage().get_text_range()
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


def test_formulas_latex_no_caderno(sessao):
    """Fórmula em LaTeX vira fórmula no PDF (o texto "\frac" não aparece) e o resto fica igual."""
    q = criar_questao(sessao, r"Quanto vale \(\frac{1}{2} + \sqrt{9}\) reais? Custa R$ 10.")
    q2 = criar_questao(sessao, r"Resolva: \[\sum_{k=1}^{n} k = \frac{n(n+1)}{2}\]")
    prova = nova_prova(titulo="Fórmulas", versoes=1, alternativas=4)
    sessao.add(prova)
    sessao.commit()
    for ordem, x in enumerate([q, q2]):
        sessao.add(ProvaQuestao(prova_id=prova.id, questao_id=x.id, ordem=ordem))
    sessao.commit()
    pdf = gerar_pdf_alunos(sessao, prova)
    texto = "".join(pdfium.PdfDocument(pdf)[i].get_textpage().get_text_range() for i in range(len(pdfium.PdfDocument(pdf))))
    assert "Quanto vale" in texto and "R$ 10" in texto
    assert "\\frac" not in texto and "\\(" not in texto and "\\sum" not in texto


def test_rodape_em_toda_pagina_com_conteudo_e_nas_brancas_nao(sessao):
    """A última página do caderno também tem rodapé; as em branco do frente e verso, não."""
    questoes = [criar_questao(sessao, f"Questão {k} com um enunciado um pouco mais longo para ocupar espaço. " * 3)
                for k in range(14)]
    prova = nova_prova(titulo="Rodapé", versoes=2, alternativas=4)
    sessao.add(prova)
    sessao.commit()
    for ordem, q in enumerate(questoes):
        sessao.add(ProvaQuestao(prova_id=prova.id, questao_id=q.id, ordem=ordem))
    sessao.commit()
    doc = pdfium.PdfDocument(gerar_pdf_alunos(sessao, prova, frente_verso=True))
    textos = [doc[i].get_textpage().get_text_range() for i in range(len(doc))]
    com_conteudo = [t for t in textos if "Questão" in t]
    brancas = [t for t in textos if "Questão" not in t]
    assert len(com_conteudo) >= 4 and brancas, "o teste precisa de páginas cheias e de páginas em branco"
    assert all("página" in t for t in com_conteudo)
    assert all(t.strip() in ("", "Página deixada em branco") for t in brancas)


def _tem_divisoria(pagina) -> bool:
    """Há uma linha vertical no meio da página (x = 105 mm), na metade de baixo?"""
    img = pagina.render(scale=2).to_pil().convert("L")
    x = round(105 / 25.4 * 72 * 2)
    linhas = range(int(img.height * 0.6), int(img.height * 0.8))
    escuras = sum(1 for y in linhas if min(img.getpixel((x + d, y)) for d in range(-2, 3)) < 180)
    return escuras > 0.95 * len(linhas)


def test_divisoria_das_colunas_em_toda_pagina_de_todo_caderno(sessao):
    """Inclusive na 1ª página do 2º caderno em diante (o fundo é desenhado antes do conteúdo)."""
    questoes = [criar_questao(sessao, f"Questão {k} com um enunciado um pouco mais longo para ocupar espaço. " * 3)
                for k in range(14)]
    prova = nova_prova(titulo="Divisória", versoes=3, alternativas=4)
    sessao.add(prova)
    sessao.commit()
    for ordem, q in enumerate(questoes):
        sessao.add(ProvaQuestao(prova_id=prova.id, questao_id=q.id, ordem=ordem))
    sessao.commit()
    doc = pdfium.PdfDocument(gerar_pdf_alunos(sessao, prova, frente_verso=True))
    paginas = [doc[i] for i in range(len(doc))]
    com_conteudo = [p for p in paginas if "Questão" in p.get_textpage().get_text_range()]
    brancas = [p for p in paginas if "Questão" not in p.get_textpage().get_text_range()]
    assert len(com_conteudo) >= 6 and brancas
    assert all(_tem_divisoria(p) for p in com_conteudo)
    assert not any(_tem_divisoria(p) for p in brancas)
    # na 1ª página de cada caderno a linha começa abaixo do gabarito, sem cortar o QR
    for p in paginas:
        if "Nota" in p.get_textpage().get_text_range():
            img = p.render(scale=2).to_pil().convert("L")
            x = round(105 / 25.4 * 72 * 2)
            topo = range(int(img.height * 41.5 / 297), int(img.height * 42.7 / 297))  # entre o cabeçalho e o gabarito
            assert all(img.getpixel((x, y)) > 200 for y in topo), "divisória cortando o cabeçalho"


@pytest.mark.parametrize("titulo", ["Prova", "Avaliação bimestral de matemática e suas tecnologias aplicadas ao cotidiano"])
def test_campo_do_aluno_fica_na_regiao_que_o_celular_recorta(sessao, titulo):
    """O app recorta L.CAMPO_NOME para mostrar o nome escrito à mão; o "Aluno:" tem de estar lá."""
    prova = nova_prova(titulo=titulo, versoes=1, alternativas=4)
    sessao.add(prova)
    sessao.commit()
    sessao.add(ProvaQuestao(prova_id=prova.id, questao_id=criar_questao(sessao, "Q").id, ordem=0))
    sessao.commit()
    pagina = pdfium.PdfDocument(gerar_pdf_alunos(sessao, prova))[0]
    tp = pagina.get_textpage()
    texto = tp.get_text_range()
    i = texto.find("Aluno:")
    caixas = [tp.get_charbox(k) for k in range(i, i + len("Aluno:"))]
    mm = 25.4 / 72
    altura = pagina.get_height()
    esquerda = min(c[0] for c in caixas) * mm
    topo = (altura - max(c[3] for c in caixas)) * mm
    base = (altura - min(c[1] for c in caixas)) * mm
    x0, y0 = L.para_pagina(L.CAMPO_NOME.x, L.CAMPO_NOME.y)
    assert x0 <= esquerda and y0 <= topo and base <= y0 + L.CAMPO_NOME.altura, (esquerda, topo, base, x0, y0)


def test_igualar_cadernos():
    from hamming.pdf.gerador import igualar_cadernos

    assert igualar_cadernos([2, 3, 2], False) == (3, [1, 0, 1])
    assert igualar_cadernos([2, 3, 2], True) == (4, [2, 1, 2])
    assert igualar_cadernos([2, 2], True) == (2, [0, 0])
    assert igualar_cadernos([1], True) == (2, [1])


@pytest.mark.parametrize("frente_verso", [False, True])
def test_todos_os_alunos_com_o_mesmo_numero_de_paginas(sessao, frente_verso, monkeypatch):
    """Embaralhar pode deixar um caderno maior; todos saem com o tamanho do maior."""
    import tempfile

    import hamming.pdf.paginacao as paginacao

    # sem o ajuste de ordem da paginação, que aqui igualaria os cadernos
    monkeypatch.setattr(paginacao, "ordens_sem_vazios", lambda *a: {})
    from pathlib import Path

    import typst

    from hamming.pdf.formulas import pasta_pacotes
    from hamming.pdf.gerador import _dados_documento, _paginas_por_caderno, _preparar

    curta, longa = "Quanto é 2 + 2?", "Leia o texto com atenção antes de responder. " * 45
    prova = nova_prova(titulo="Tamanhos", versoes=6, alternativas=4)
    prova.seed = "0123456789abcdef0123456789abcdef"  # embaralhamento fixo: cadernos de 2 e 3 páginas
    sessao.add(prova)
    sessao.commit()
    for k in range(9):
        # a longa com 2 alternativas não se divide entre colunas
        q = criar_questao(sessao, longa, n=2) if k in (0, 4) else criar_questao(sessao, curta)
        sessao.add(ProvaQuestao(prova_id=prova.id, questao_id=q.id, ordem=k))
    sessao.commit()
    with tempfile.TemporaryDirectory() as pasta:
        folhas = montar_folhas(sessao, prova)
        _preparar("prova.typ", _dados_documento(prova, folhas, Path(pasta), "cor", frente_verso), Path(pasta))
        compilador = typst.Compiler(str(Path(pasta) / "main.typ"), root=pasta, package_path=pasta_pacotes())
        tamanhos = _paginas_por_caderno(compilador)
    assert len(set(tamanhos)) > 1, f"o teste precisa de cadernos de tamanhos diferentes: {tamanhos}"
    alvo = max(tamanhos) + (max(tamanhos) % 2 if frente_verso else 0)
    doc = pdfium.PdfDocument(gerar_pdf_alunos(sessao, prova, frente_verso=frente_verso))
    assert len(doc) == alvo * 6
    inicios = [i for i in range(len(doc)) if "Nota" in doc[i].get_textpage().get_text_range()]
    assert inicios == [alvo * k for k in range(6)]


def test_resumo_do_enunciado_nao_corta_formula():
    from hamming.pdf.gerador import _resumo

    texto = "a" * 80 + r" \(\frac{x^2+1}{x-1}\) depois vem mais texto " + "b" * 40
    r = _resumo(texto)
    assert r.endswith("…") and r.count(r"\(") == r.count(r"\)")
    assert _resumo("curto") == "curto"
    longa = "a" * 80 + r" \(" + "x+" * 200 + r"1\) fim"
    assert r"\(" not in _resumo(longa)  # fórmula enorme: corta antes dela


def test_pdf_do_professor_lista_questoes_com_markup_cortada(sessao):
    from hamming.pdf import gerar_pdf_professor

    prova = nova_prova(titulo="Markup", versoes=1, alternativas=4)
    sessao.add(prova)
    sessao.commit()
    # o corte em 90 caracteres cai dentro de #strong[…]: o resumo não pode quebrar o PDF
    q1 = criar_questao(sessao, "*Leia* " + "com calma " * 8 + "#strong[a parte importante do enunciado]", markup=True)
    q2 = criar_questao(sessao, "Quanto vale $x^2$ quando *x = 3*?", markup=True)
    for k, q in enumerate([q1, q2]):
        sessao.add(ProvaQuestao(prova_id=prova.id, questao_id=q.id, ordem=k))
    sessao.commit()
    texto = pdfium.PdfDocument(gerar_pdf_professor(sessao, prova))[0].get_textpage().get_text_range()
    assert "Quanto vale" in texto and "*x = 3*" not in texto  # marcação interpretada
    assert "Leia" in texto


def test_negrito_italico_sublinhado_e_cor(sessao):
    from hamming.pdf.formulas import sem_formatacao

    texto = r"<b>Negrito</b>, <i>itálico</i>, <u>sublinhado</u> e <cor=#C0392B>VERMELHO \(x^2\)</cor> <cor=errada>fim</cor>"
    assert sem_formatacao(texto) == r"Negrito, itálico, sublinhado e VERMELHO \(x^2\) <cor=errada>fim"
    prova = nova_prova(titulo="Formatação", versoes=1, alternativas=4)
    sessao.add(prova)
    sessao.commit()
    q = criar_questao(sessao, texto)
    q2 = criar_questao(sessao, "Fechada </b> sem abrir <b>sem fechar")  # marcas soltas não quebram
    for k, qq in enumerate([q, q2]):
        sessao.add(ProvaQuestao(prova_id=prova.id, questao_id=qq.id, ordem=k))
    sessao.commit()

    def vermelhos(modo):
        pdf = pdfium.PdfDocument(gerar_pdf_alunos(sessao, prova, modo=modo))
        pagina = pdf[0]
        conteudo = pagina.get_textpage().get_text_range()
        assert "<b>" not in conteudo and "</cor>" not in conteudo and "<cor=errada>" in conteudo
        assert "Negrito" in conteudo and "VERMELHO" in conteudo
        img = pagina.render(scale=2).to_pil().convert("RGB")
        return sum(1 for r, g, b in img.getdata() if r > 150 and g < 90 and b < 90)

    assert vermelhos("cor") > 50
    assert vermelhos("pb") == 0  # no preto e branco a cor vira cinza


def test_aberta_longa_continua_na_outra_coluna_sem_vazar_da_pagina(sessao):
    """Uma aberta maior que o espaço da coluna na 1ª página começa na coluna da esquerda e as
    linhas seguem na da direita (antes, o bloco inteiro pulava de coluna e passava do rodapé)."""
    aberta = Questao(tipo="aberta", linhas_resposta=12,
                     enunciado="Explique, com detalhes e exemplos, como funciona o algoritmo pedido. " * 4)
    sessao.add(aberta)
    sessao.commit()
    objetiva = criar_questao(sessao, "Quanto é 2 + 2?")
    prova = nova_prova(titulo="Aberta longa", versoes=1, alternativas=4)
    sessao.add(prova)
    sessao.commit()
    for ordem, q in enumerate([aberta, objetiva]):
        sessao.add(ProvaQuestao(prova_id=prova.id, questao_id=q.id, ordem=ordem))
    sessao.commit()
    pdf = gerar_pdf_alunos(sessao, prova)
    img = renderizar(pdf, 0, dpi=100)
    w, h = img.size
    px = img.load()
    # nenhuma linha de resposta (cinza, longa) abaixo do fim do corpo da página
    for y in range(int(h * 0.94), h):
        cinzas = sum(1 for x in range(w) if 110 < px[x, y] < 200)
        assert cinzas < 0.2 * w, f"linha de resposta vazando da página em y={y / h:.1%}"
    # o enunciado começa na coluna da esquerda
    texto = pdfium.PdfDocument(pdf)[0].get_textpage()
    caixa = texto.get_charbox(texto.get_text_range().index("Explique"))
    assert caixa[0] < pdfium.PdfDocument(pdf)[0].get_width() / 2
