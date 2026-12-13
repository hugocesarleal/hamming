# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Preparo das imagens das questões para o PDF.

No modo preto e branco, a conversão é feita aqui, e não pela impressora: impressoras
costumam deixar fotos escuras e transformar cores diferentes no mesmo cinza.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

#: Até quantas cores distintas uma imagem é tratada como diagrama/gráfico/print.
MAX_CORES_DIAGRAMA = 48
#: Cinza a partir do qual o fundo vira branco puro.
LIMIAR_FUNDO = 242


def _rgb_sobre_branco(img: Image.Image) -> Image.Image:
    """Achata transparência sobre fundo branco e garante RGB."""
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        img = img.convert("RGBA")
        fundo = Image.new("RGBA", img.size, (255, 255, 255, 255))
        img = Image.alpha_composite(fundo, img)
    return img.convert("RGB")


def luminancia(rgb: tuple[int, int, int]) -> float:
    r, g, b = rgb
    return 0.2126 * r + 0.7152 * g + 0.0722 * b  # Rec. 709


def eh_diagrama(img: Image.Image) -> bool:
    """Poucas cores distintas → diagrama, gráfico ou print de tela (não é foto)."""
    amostra = img.copy()
    amostra.thumbnail((256, 256), Image.Resampling.NEAREST)
    cores = amostra.getcolors(maxcolors=MAX_CORES_DIAGRAMA * 4)
    if cores is None:
        return False
    total = sum(n for n, _ in cores)
    relevantes = [c for n, c in cores if n / total >= 0.002]
    return len(relevantes) <= MAX_CORES_DIAGRAMA


def _clarear_fundo(cinza: Image.Image) -> Image.Image:
    return cinza.point(lambda v: 255 if v >= LIMIAR_FUNDO else v)


def foto_pb(img: Image.Image) -> Image.Image:
    """Escala de cinza Rec. 709 + níveis automáticos + contraste e nitidez leves."""
    cinza = img.convert("L", matrix=(0.2126, 0.7152, 0.0722, 0))
    cinza = ImageOps.autocontrast(cinza, cutoff=1)
    cinza = ImageEnhance.Contrast(cinza).enhance(1.12)
    cinza = cinza.filter(ImageFilter.UnsharpMask(radius=1.6, percent=70, threshold=3))
    return _clarear_fundo(cinza)


def diagrama_pb(img: Image.Image) -> Image.Image:
    """Cores distintas viram cinzas bem separados, preservando a ordem de claridade.

    Assim vermelho e verde (que têm luminância parecida) não viram o mesmo cinza.
    Branco continua branco; cores escuras ficam escuras.
    """
    paleta = img.quantize(colors=MAX_CORES_DIAGRAMA, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    cores_paleta = paleta.getpalette()[: MAX_CORES_DIAGRAMA * 3]
    usadas = sorted({i for _, i in paleta.getcolors()})
    lum = {i: luminancia(tuple(cores_paleta[3 * i: 3 * i + 3])) for i in usadas}
    fundo = [i for i in usadas if lum[i] >= LIMIAR_FUNDO]
    tintas = sorted((i for i in usadas if lum[i] < LIMIAR_FUNDO), key=lambda i: lum[i])
    mapa = {i: 255 for i in fundo}
    if tintas:
        # espalha as tintas entre 0 (mais escura) e 200 (mais clara), mantendo a ordem
        passo = 200 / max(len(tintas) - 1, 1)
        for k, i in enumerate(tintas):
            original = lum[i]
            espalhado = k * passo if len(tintas) > 1 else min(original, 120)
            mapa[i] = round(0.35 * original + 0.65 * espalhado)
    tabela = [mapa.get(i, 255) for i in range(256)]
    return paleta.point(tabela, mode="L") if hasattr(paleta, "point") else paleta.convert("L")


def converter_pb(img: Image.Image) -> Image.Image:
    img = _rgb_sobre_branco(img)
    return diagrama_pb(img) if eh_diagrama(img) else foto_pb(img)


def preparar(origem: Path, destino: Path, modo: str) -> tuple[int, int]:
    """Grava a imagem pronta para o PDF (PNG) e devolve (largura, altura) em pixels."""
    with Image.open(origem) as img:
        img.load()
        pronta = converter_pb(img) if modo == "pb" else _rgb_sobre_branco(img)
        pronta.save(destino, format="PNG", optimize=True)
        return pronta.size
