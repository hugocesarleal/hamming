# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Leitura da foto de uma folha de respostas (spec/layout-folha.md, seção Leitura).

Mesmo algoritmo do app Android (``android/nucleo/.../leitura``), para corrigir no PC as
fotos tiradas com qualquer celular (iPhone, por exemplo):

1. acha os 4 quadrados pretos dos cantos do bloco ([encontrar_marcadores]);
2. escolhe a orientação e lê o QR ([localizar]);
3. depois de decifrar o QR com a chave da prova, mede as bolhas ([ler_bolhas]).
"""

from __future__ import annotations

import io
import itertools
import math
from dataclasses import dataclass, field

import numpy as np
import zxingcpp
from PIL import Image, ImageOps

from . import layout as L
from .correcao import BRANCO, MULTIPLA
from .qr import DadosFolha, versao_layout

try:  # fotos HEIC do iPhone
    from pillow_heif import register_heif_opener

    register_heif_opener()
except ImportError:  # pragma: no cover - dependência opcional
    pass


class FolhaNaoEncontrada(Exception):
    """A foto não tem um bloco de respostas legível."""


class FotoInvalida(Exception):
    """O arquivo não é uma imagem que dê para abrir."""


MENSAGEM_SEM_MARCADORES = "Não achei os 4 quadrados pretos do gabarito."
MENSAGEM_SEM_QR = "Achei o gabarito, mas não consegui ler o QR Code. Tire a foto mais de perto ou com mais luz."


def abrir_foto(conteudo: bytes) -> tuple[np.ndarray, Image.Image]:
    """Abre JPEG, PNG ou HEIC já na orientação certa. Devolve o cinza (h × w) e a foto."""
    try:
        foto = Image.open(io.BytesIO(conteudo))
        foto = ImageOps.exif_transpose(foto)
        foto.load()
    except Exception as erro:  # noqa: BLE001 - o Pillow levanta vários tipos
        raise FotoInvalida("Não consegui abrir este arquivo como imagem.") from erro
    cinza = np.asarray(foto.convert("L"), dtype=np.uint8)
    return cinza, foto


# ---------------------------------------------------------------- imagem e geometria


def _bilinear(img: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Valor interpolado em cada ponto; fora da imagem devolve -1."""
    a, l = img.shape
    x = np.nan_to_num(np.asarray(x, dtype=np.float64), nan=-1.0, posinf=-1.0, neginf=-1.0)
    y = np.nan_to_num(np.asarray(y, dtype=np.float64), nan=-1.0, posinf=-1.0, neginf=-1.0)
    fora = (x < 0) | (y < 0) | (x > l - 1) | (y > a - 1)
    x0 = np.clip(np.where(fora, 0, x).astype(np.int64), 0, l - 2)
    y0 = np.clip(np.where(fora, 0, y).astype(np.int64), 0, a - 2)
    fx = x - x0
    fy = y - y0
    p = img.astype(np.float64) if img.dtype != np.float64 else img
    va = p[y0, x0]
    vb = p[y0, x0 + 1]
    vc = p[y0 + 1, x0]
    vd = p[y0 + 1, x0 + 1]
    v = (va * (1 - fx) + vb * fx) * (1 - fy) + (vc * (1 - fx) + vd * fx) * fy
    return np.where(fora, -1.0, v)


def _reduzir(img: np.ndarray, fator: int) -> np.ndarray:
    """Média de blocos ``fator × fator`` (como ``ImagemCinza.reduzir``)."""
    if fator <= 1:
        return img
    a, l = img.shape[0] // fator, img.shape[1] // fator
    blocos = img[: a * fator, : l * fator].astype(np.int64).reshape(a, fator, l, fator)
    return (blocos.sum(axis=(1, 3)) // (fator * fator)).astype(np.uint8)


@dataclass(frozen=True)
class Ponto:
    x: float
    y: float


class Homografia:
    """Do referencial do bloco (mm) para pixels da foto: ``x' = (a x + b y + c) / (g x + h y + 1)``."""

    def __init__(self, m: np.ndarray) -> None:
        self.m = m

    @classmethod
    def de(cls, origem: list[Ponto], destino: list[Ponto]) -> Homografia:
        a = np.zeros((8, 9))
        for k in range(4):
            x, y = origem[k].x, origem[k].y
            u, v = destino[k].x, destino[k].y
            a[2 * k] = [x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y, u]
            a[2 * k + 1] = [0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y, v]
        for c in range(8):
            p = c + int(np.argmax(np.abs(a[c:, c])))
            a[[c, p]] = a[[p, c]]
            if abs(a[c, c]) <= 1e-12:
                raise FolhaNaoEncontrada(MENSAGEM_SEM_MARCADORES)
            for r in range(8):
                if r != c:
                    f = a[r, c] / a[c, c]
                    if f != 0.0:
                        a[r, c:] -= f * a[c, c:]
        return cls(np.array([a[i, 8] / a[i, i] for i in range(8)]))

    def aplicar(self, x, y):
        m = self.m
        x = np.asarray(x, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        w = m[6] * x + m[7] * y + 1.0
        return (m[0] * x + m[1] * y + m[2]) / w, (m[3] * x + m[4] * y + m[5]) / w

    def ponto(self, x: float, y: float) -> Ponto:
        px, py = self.aplicar(x, y)
        return Ponto(float(px), float(py))


def _componentes(escuro: np.ndarray) -> np.ndarray:
    """Rótulos dos componentes conexos (vizinhança 4) das regiões ``True``; 0 = fundo."""
    a, _ = escuro.shape
    corridas: list[tuple[int, int, int]] = []  # (linha, início, fim exclusivo)
    inicio_linha = [0] * (a + 1)
    preenchido = np.zeros((a, escuro.shape[1] + 2), dtype=np.int8)
    preenchido[:, 1:-1] = escuro
    bordas = np.diff(preenchido, axis=1)
    ys_ini, xs_ini = np.nonzero(bordas == 1)
    _, xs_fim = np.nonzero(bordas == -1)
    for y, s, e in zip(ys_ini.tolist(), xs_ini.tolist(), xs_fim.tolist()):
        corridas.append((y, s, e))
    contagem = np.bincount(ys_ini, minlength=a) if len(ys_ini) else np.zeros(a, dtype=np.int64)
    acumulado = 0
    for y in range(a):
        inicio_linha[y] = acumulado
        acumulado += int(contagem[y])
    inicio_linha[a] = acumulado
    pai = list(range(len(corridas)))

    def raiz(i: int) -> int:
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i

    for y in range(1, a):
        i, fim_i = inicio_linha[y - 1], inicio_linha[y]
        j, fim_j = inicio_linha[y], inicio_linha[y + 1]
        while i < fim_i and j < fim_j:
            _, s1, e1 = corridas[i]
            _, s2, e2 = corridas[j]
            if s1 < e2 and s2 < e1:
                ri, rj = raiz(i), raiz(j)
                if ri != rj:
                    pai[max(ri, rj)] = min(ri, rj)
            if e1 < e2:
                i += 1
            else:
                j += 1
    rotulos = np.zeros(escuro.shape, dtype=np.int32)
    nomes: dict[int, int] = {}
    for k, (y, s, e) in enumerate(corridas):
        r = raiz(k)
        rotulos[y, s:e] = nomes.setdefault(r, len(nomes) + 1)
    return rotulos


# ---------------------------------------------------------------- marcadores

LADO_TRABALHO = 1000


@dataclass(frozen=True)
class _Mancha:
    area: int
    cx: float
    cy: float
    x0: int
    y0: int
    x1: int
    y1: int
    dmax2: float


def _binarizar(img: np.ndarray) -> np.ndarray:
    """Limiar adaptativo pela média local (tolera sombra e luz desigual)."""
    a, l = img.shape
    integral = np.zeros((a + 1, l + 1), dtype=np.int64)
    integral[1:, 1:] = img.astype(np.int64).cumsum(axis=0).cumsum(axis=1)
    r = max(l, a) // 16
    xs = np.arange(l)
    ys = np.arange(a)
    xa = np.maximum(0, xs - r)
    xb = np.minimum(l, xs + r + 1)
    ya = np.maximum(0, ys - r)
    yb = np.minimum(a, ys + r + 1)
    soma = (
        integral[np.ix_(yb, xb)] - integral[np.ix_(ya, xb)] - integral[np.ix_(yb, xa)] + integral[np.ix_(ya, xa)]
    )
    media = soma / ((yb - ya)[:, None] * (xb - xa)[None, :])
    return img < media * 0.72


def _manchas(escuro: np.ndarray) -> list[_Mancha]:
    a, l = escuro.shape
    rotulos = _componentes(escuro)
    n = int(rotulos.max())
    if n == 0:
        return []
    ys, xs = np.nonzero(rotulos)
    ids = rotulos[ys, xs]
    area = np.bincount(ids, minlength=n + 1)
    cx = np.bincount(ids, weights=xs, minlength=n + 1) / np.maximum(area, 1)
    cy = np.bincount(ids, weights=ys, minlength=n + 1) / np.maximum(area, 1)
    x0 = np.full(n + 1, l)
    y0 = np.full(n + 1, a)
    x1 = np.zeros(n + 1, dtype=np.int64)
    y1 = np.zeros(n + 1, dtype=np.int64)
    np.minimum.at(x0, ids, xs)
    np.minimum.at(y0, ids, ys)
    np.maximum.at(x1, ids, xs)
    np.maximum.at(y1, ids, ys)
    d2 = (xs - cx[ids]) ** 2 + (ys - cy[ids]) ** 2
    dmax2 = np.zeros(n + 1)
    np.maximum.at(dmax2, ids, d2)
    saida = []
    for k in range(1, n + 1):
        if area[k] < 20 or x0[k] == 0 or y0[k] == 0 or x1[k] == l - 1 or y1[k] == a - 1:
            continue
        # + 0,5 px: o pixel é um quadradinho, não um ponto
        saida.append(
            _Mancha(int(area[k]), float(cx[k]), float(cy[k]), int(x0[k]), int(y0[k]), int(x1[k]), int(y1[k]),
                    (math.sqrt(dmax2[k]) + 0.5) ** 2)
        )
    return saida


def _parece_quadrado(m: _Mancha, img: np.ndarray) -> bool:
    w = m.x1 - m.x0 + 1
    h = m.y1 - m.y0 + 1
    if w < 5 or h < 5:
        return False
    if m.area > img.shape[0] * img.shape[1] // 100:
        return False
    if not 0.5 <= w / h <= 2.0:
        return False
    if m.area / (w * h) < 0.45:
        return False
    # Quadrado: área / dmax² = s² / (s²/2) = 2. Círculo: π r² / r² ≈ 3,14.
    return 1.6 <= m.area / m.dmax2 <= 2.3


def _ordenar_convexo(p: list[Ponto]) -> list[Ponto]:
    cx = sum(q.x for q in p) / len(p)
    cy = sum(q.y for q in p) / len(p)
    return sorted(p, key=lambda q: math.atan2(q.y - cy, q.x - cx))


def _d(a: Ponto, b: Ponto) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def _convexo(p: list[Ponto]) -> bool:
    sinal = 0
    for i in range(4):
        a, b, c = p[i], p[(i + 1) % 4], p[(i + 2) % 4]
        z = (b.x - a.x) * (c.y - b.y) - (b.y - a.y) * (c.x - b.x)
        s = 1 if z > 0 else -1
        if sinal == 0:
            sinal = s
        elif s != sinal:
            return False
    return True


def _melhor_quadrilatero(c: list[_Mancha]) -> list[Ponto] | None:
    # O bloco tem largura fixa (180 mm) e altura variável: aceita qualquer proporção possível.
    proporcao_min = L.ALTURA_MIN / L.QUADRO_LARGURA * 0.7
    proporcao_max = L.ALTURA_MAX / L.QUADRO_LARGURA * 1.3
    if not c:
        return None
    maior_area = max(m.area for m in c)
    melhor, melhor_nota = None, math.inf
    for grupo in itertools.combinations(c, 4):
        areas = [float(m.area) for m in grupo]
        variacao = max(areas) / min(areas)
        if variacao > 3.0:
            continue
        pts = _ordenar_convexo([Ponto(m.cx, m.cy) for m in grupo])
        if not _convexo(pts):
            continue
        lados = [_d(pts[i], pts[(i + 1) % 4]) for i in range(4)]
        # Retângulo visto em perspectiva: lados opostos parecidos.
        torto = max(lados[0], lados[2]) / min(lados[0], lados[2]) + max(lados[1], lados[3]) / min(lados[1], lados[3]) - 2
        if torto > 1.0:
            continue
        par1 = (lados[0] + lados[2]) / 2
        par2 = (lados[1] + lados[3]) / 2
        lado_marcador = math.sqrt(sum(areas) / 4)
        erro_escala = math.inf
        for largura, lateral in ((par1, par2), (par2, par1)):
            if not proporcao_min <= lateral / largura <= proporcao_max:
                continue
            escala = lado_marcador / (largura * L.MARCADOR_LADO / L.QUADRO_LARGURA)
            if not 0.5 <= escala <= 2.0:
                continue
            erro_escala = min(erro_escala, abs(escala - 1))
        if erro_escala == math.inf:
            continue
        nota = torto + (variacao - 1) + erro_escala * 2 + 3 * (1 - sum(areas) / 4 / maior_area)
        if nota < melhor_nota:
            melhor_nota, melhor = nota, pts
    return melhor


def _refinar(img: np.ndarray, p: Ponto, fator: int) -> Ponto:
    """Centro de massa da parte escura em volta do ponto, na imagem cheia."""
    a, l = img.shape
    cx = (p.x + 0.5) * fator
    cy = (p.y + 0.5) * fator
    raio = max(fator * 14, 12)
    x0, x1 = max(0, int(cx - raio)), min(l - 1, int(cx + raio))
    y0, y1 = max(0, int(cy - raio)), min(a - 1, int(cy + raio))
    janela = img[y0 : y1 + 1, x0 : x1 + 1]
    limiar = (int(janela.min()) + int(janela.max())) // 2
    ix = min(max(int(cx), x0), x1)
    iy = min(max(int(cy), y0), y1)
    if img[iy, ix] >= limiar:
        return Ponto(cx, cy)
    # só a mancha escura conectada ao ponto de partida (evita pegar texto vizinho)
    rotulos = _componentes(janela < limiar)
    alvo = rotulos[iy - y0, ix - x0]
    ys, xs = np.nonzero(rotulos == alvo)
    return Ponto(float(xs.mean()) + x0 + 0.5, float(ys.mean()) + y0 + 0.5)


def encontrar_marcadores(img: np.ndarray) -> list[Ponto] | None:
    """Centros dos 4 marcadores na foto, em ordem convexa (sentido horário na tela), ou None."""
    fator = max(1, max(img.shape) // LADO_TRABALHO)
    peq = _reduzir(img, fator)
    candidatas = [m for m in _manchas(_binarizar(peq)) if _parece_quadrado(m, peq)]
    candidatas = sorted(candidatas, key=lambda m: -m.area)[:10]
    quatro = _melhor_quadrilatero(candidatas)
    if quatro is None:
        return None
    return [_refinar(img, q, fator) for q in quatro]


# ---------------------------------------------------------------- folha e QR


def _referencial(altura: float) -> list[Ponto]:
    """Cantos do bloco em mm: sup. esq., sup. dir., inf. dir., inf. esq."""
    return [Ponto(0.0, 0.0), Ponto(L.QUADRO_LARGURA, 0.0), Ponto(L.QUADRO_LARGURA, altura), Ponto(0.0, altura)]


@dataclass
class FolhaLocalizada:
    """Bloco de respostas encontrado na foto: cantos (sup. esq., sup. dir., inf. dir., inf. esq.) e QR."""

    cantos: list[Ponto]
    texto_qr: str
    altura: float  # estimada pela foto até decifrar o QR; depois, a exata
    homografia: Homografia = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.homografia = Homografia.de(_referencial(self.altura), self.cantos)

    def na_foto(self, x: float, y: float) -> Ponto:
        return self.homografia.ponto(x, y)

    def para_prova(self, dados: DadosFolha) -> FolhaLocalizada:
        exata = L.layout(dados.questoes, dados.alternativas, versao_layout(self.texto_qr)).altura
        return self if exata == self.altura else FolhaLocalizada(self.cantos, self.texto_qr, exata)


def _proporcao(cantos: list[Ponto], u0: float, v0: float) -> float:
    """Altura ÷ largura do retângulo fotografado, pelo modelo pinhole (Zhang e He, 2007)."""

    def h(p: Ponto):
        return (p.x, p.y, 1.0)

    def vetorial(a, b):
        return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])

    def escalar(a, b):
        return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

    m1, m2, m4, m3 = h(cantos[0]), h(cantos[1]), h(cantos[2]), h(cantos[3])
    k2 = escalar(vetorial(m1, m4), m3) / escalar(vetorial(m2, m4), m3)
    k3 = escalar(vetorial(m1, m4), m2) / escalar(vetorial(m3, m4), m2)
    n2 = [k2 * m2[i] - m1[i] for i in range(3)]  # direção da largura
    n3 = [k3 * m3[i] - m1[i] for i in range(3)]  # direção da altura
    sem_perspectiva = math.sqrt((n3[0] ** 2 + n3[1] ** 2) / (n2[0] ** 2 + n2[1] ** 2))
    zz = n2[2] * n3[2]
    if abs(zz) < 1e-12:
        return sem_perspectiva
    f2 = -((n2[0] * n3[0] - (n2[0] * n3[2] + n2[2] * n3[0]) * u0 + zz * u0 * u0)
           + (n2[1] * n3[1] - (n2[1] * n3[2] + n2[2] * n3[1]) * v0 + zz * v0 * v0)) / zz
    if not f2 > 0:
        return sem_perspectiva
    f = math.sqrt(f2)
    if f < u0 * 0.5 or f > u0 * 8:
        return sem_perspectiva

    def norma2(n):
        x = (n[0] - u0 * n[2]) / f
        y = (n[1] - v0 * n[2]) / f
        return x * x + y * y + n[2] * n[2]

    return math.sqrt(norma2(n3) / norma2(n2))


DEGRAUS = (0, -1, 1, -2, 2)
ESCALAS_QR = (12.0, 8.0, 16.0, 6.0)


def _com_ajuste(f: FolhaLocalizada, degraus: int) -> FolhaLocalizada:
    if degraus == 0:
        return f
    outra = min(max(f.altura + degraus * L.LINHA, L.ALTURA_MIN), L.ALTURA_MAX)
    return FolhaLocalizada(f.cantos, f.texto_qr, L.altura_mais_proxima(outra))


def _textura_do_qr(img: np.ndarray, f: FolhaLocalizada) -> float:
    """Desvio padrão do cinza na região do QR, a 2 px/mm: alto no QR, baixo no papel."""
    r = L.nucleo_qr(f.altura)
    xs = r.x + 0.25 + 0.5 * np.arange(int(math.ceil((r.largura - 0.25) / 0.5)))
    ys = r.y + 0.25 + 0.5 * np.arange(int(math.ceil((r.altura - 0.25) / 0.5)))
    gx, gy = np.meshgrid(xs, ys)
    px, py = f.homografia.aplicar(gx, gy)
    v = _bilinear(img, px, py)
    v = v[v >= 0]
    return float(v.std()) if v.size else 0.0


def _decodificar(img: np.ndarray) -> str | None:
    for binarizador in (zxingcpp.Binarizer.LocalAverage, zxingcpp.Binarizer.GlobalHistogram):
        lidos = zxingcpp.read_barcodes(np.ascontiguousarray(img), formats=zxingcpp.BarcodeFormat.QRCode,
                                       binarizer=binarizador)
        if lidos:
            return lidos[0].text
    return None


def _recorte_qr(img: np.ndarray, f: FolhaLocalizada, escala: float, densidade: float) -> np.ndarray:
    """Região do QR "desentortada", a ``escala`` px/mm."""
    r = L.regiao_qr(f.altura)
    margem = 5.0  # cobre o erro da altura estimada
    x0, y0 = r.x - margem, r.y - margem
    lado = int((r.largura + 2 * margem) * escala)
    n = min(max(int(math.ceil(densidade / escala)), 1), 4)
    idx = np.arange(lado, dtype=np.float64)
    soma = np.zeros((lado, lado))
    for sy in range(n):
        for sx in range(n):
            gx, gy = np.meshgrid(x0 + (idx + (sx + 0.5) / n) / escala, y0 + (idx + (sy + 0.5) / n) / escala)
            px, py = f.homografia.aplicar(gx, gy)
            v = _bilinear(img, px, py)
            soma += np.where(v < 0, 255.0, v)
    return (soma / (n * n)).astype(np.uint8)


def _realcar(recorte: np.ndarray, escala: float) -> np.ndarray:
    """Estica o contraste e devolve as bordas que o desfoque apagou (máscara de nitidez)."""
    v = recorte.astype(np.float64)
    ordenados = np.sort(v, axis=None)
    lo = ordenados[ordenados.size // 50]
    hi = max(ordenados[ordenados.size - 1 - ordenados.size // 50], lo + 1)
    esticado = np.clip((v - lo) * 255.0 / (hi - lo), 0, 255)
    raio = max(1, int(escala * 0.25))
    borrado = esticado
    for eixo in (1, 0):
        acumulado = np.cumsum(np.pad(borrado, [(raio + 1, raio) if e == eixo else (0, 0) for e in (0, 1)]), axis=eixo)
        if eixo == 1:
            soma = acumulado[:, 2 * raio + 1 :] - acumulado[:, : -2 * raio - 1]
        else:
            soma = acumulado[2 * raio + 1 :, :] - acumulado[: -2 * raio - 1, :]
        idx = np.arange(borrado.shape[eixo])
        conta = np.minimum(idx + raio, borrado.shape[eixo] - 1) - np.maximum(idx - raio, 0) + 1
        borrado = soma / (conta[None, :] if eixo == 1 else conta[:, None])
    return np.clip(esticado + 1.5 * (esticado - borrado), 0, 255).astype(np.uint8)


def _ler_qr_sem_reamostrar(img: np.ndarray, f: FolhaLocalizada) -> str | None:
    """QRs densos perdem módulos na reamostragem: o leitor recebe os pixels originais."""
    r = L.regiao_qr(f.altura)
    m = 5.0
    cantos = [f.na_foto(x, y) for x in (r.x - m, r.x + r.largura + m) for y in (r.y - m, r.y + r.altura + m)]
    a, l = img.shape
    x0 = min(max(int(min(p.x for p in cantos)), 0), l - 1)
    x1 = min(max(int(max(p.x for p in cantos)), 0), l - 1)
    y0 = min(max(int(min(p.y for p in cantos)), 0), a - 1)
    y1 = min(max(int(max(p.y for p in cantos)), 0), a - 1)
    if x1 - x0 < 40 or y1 - y0 < 40:
        return None
    return _decodificar(img[y0 : y1 + 1, x0 : x1 + 1])


def _ler_qr(img: np.ndarray, f: FolhaLocalizada, rapido: bool = False) -> str | None:
    r = L.regiao_qr(f.altura)
    a = f.na_foto(r.x, r.y)
    b = f.na_foto(r.x + r.largura, r.y + r.altura)
    densidade = math.hypot(b.x - a.x, b.y - a.y) / math.hypot(r.largura, r.altura)
    escalas = list(dict.fromkeys([min(max(densidade, 6.0), 16.0), *ESCALAS_QR]))
    for escala in escalas[:1] if rapido else escalas:
        recorte = _recorte_qr(img, f, escala, densidade)
        texto = _decodificar(recorte) or _decodificar(_realcar(recorte, escala))
        if texto:
            return texto
    return _ler_qr_sem_reamostrar(img, f)


def _ler_qr_na_foto_inteira(img: np.ndarray) -> tuple[str, Ponto] | None:
    for binarizador in (zxingcpp.Binarizer.LocalAverage, zxingcpp.Binarizer.GlobalHistogram):
        lidos = zxingcpp.read_barcodes(img, formats=zxingcpp.BarcodeFormat.QRCode, binarizer=binarizador)
        if lidos:
            p = lidos[0].position
            cantos = (p.top_left, p.top_right, p.bottom_right, p.bottom_left)
            return lidos[0].text, Ponto(sum(c.x for c in cantos) / 4, sum(c.y for c in cantos) / 4)
    return None


def localizar(img: np.ndarray) -> FolhaLocalizada:
    """Acha o bloco de respostas na foto e lê o QR."""
    pts = encontrar_marcadores(img)
    if pts is None:
        raise FolhaNaoEncontrada(MENSAGEM_SEM_MARCADORES)
    a, l = img.shape
    # Cada um dos 4 pode ser o superior esquerdo; a altura sai da proporção dos lados na foto.
    opcoes = []
    for giro in range(4):
        cantos = [pts[(giro + i) % 4] for i in range(4)]
        estimativa = L.QUADRO_LARGURA * _proporcao(cantos, l / 2, a / 2)
        if L.ALTURA_MIN * 0.7 <= estimativa <= L.ALTURA_MAX * 1.3:
            try:
                opcoes.append(FolhaLocalizada(cantos, "", L.altura_mais_proxima(estimativa)))
            except FolhaNaoEncontrada:
                continue
    if not opcoes:
        raise FolhaNaoEncontrada(MENSAGEM_SEM_MARCADORES)
    opcoes.sort(key=lambda f: -_textura_do_qr(img, f))
    for f in opcoes:
        texto = _ler_qr(img, f)
        if texto:
            return FolhaLocalizada(f.cantos, texto, f.altura)
    # A altura estimada pode ter errado por um ou dois degraus.
    for f in opcoes:
        for passo in DEGRAUS[1:]:
            g = _com_ajuste(f, passo)
            if g.altura == f.altura:
                continue
            texto = _ler_qr(img, g, rapido=True)
            if texto:
                return FolhaLocalizada(g.cantos, texto, g.altura)
    # Último recurso: o QR na foto inteira; a orientação sai da posição dele.
    achado = _ler_qr_na_foto_inteira(img)
    if achado:
        texto, centro = achado

        def distancia(f: FolhaLocalizada) -> float:
            r = L.regiao_qr(f.altura)
            p = f.na_foto(r.x + r.largura / 2, r.y + r.altura / 2)
            return math.hypot(p.x - centro.x, p.y - centro.y)

        f = min(opcoes, key=distancia)
        return FolhaLocalizada(f.cantos, texto, f.altura)
    raise FolhaNaoEncontrada(MENSAGEM_SEM_QR)


# ---------------------------------------------------------------- bolhas

LIMIAR_MINIMO = 0.30
FOLGA = 0.22
ZONA_DUVIDA = 0.07
MARCA_FRACA = 0.09


def _pontos_dentro() -> np.ndarray:
    r = 0.7 * L.DIAMETRO / 2
    pontos = []
    y = -r
    while y <= r:
        x = -r
        while x <= r:
            if x * x + y * y <= r * r:
                pontos.append((x, y))
            x += 0.2
        y += 0.2
    return np.array(pontos)


PONTOS_DENTRO = _pontos_dentro()
PONTOS_PAPEL = np.array([(dx, dy) for dy in (-0.3, 0.0, 0.3) for dx in (-0.3, 0.0, 0.3)])


def _medias(h: Homografia, img: np.ndarray, centros: np.ndarray, pontos: np.ndarray) -> np.ndarray:
    """Média do cinza em volta de cada centro (mm); pontos fora da foto não contam."""
    xs = centros[:, 0:1] + pontos[None, :, 0]
    ys = centros[:, 1:2] + pontos[None, :, 1]
    px, py = h.aplicar(xs, ys)
    v = _bilinear(img, px, py)
    dentro = v >= 0
    n = dentro.sum(axis=1)
    soma = np.where(dentro, v, 0).sum(axis=1)
    return np.where(n == 0, 255.0, soma / np.maximum(n, 1))


@dataclass(frozen=True)
class RespostasLidas:
    respostas: str  # uma letra por linha da folha, "-" (branco) ou "*" (várias)
    escuridao: list[list[float]]  # 0 = papel, 1 = preto, por bolha usada
    duvidosas: list[int]  # linhas (0-based) para conferir
    limiar: float


def ler_bolhas(folha: FolhaLocalizada, img: np.ndarray, dados: DadosFolha) -> RespostasLidas:
    """Mede as bolhas de cada linha (escuridão relativa ao papel em volta)."""
    lay = L.layout(dados.questoes, dados.alternativas, versao_layout(folha.texto_qr))
    h = folha.para_prova(dados).homografia
    usadas = [[lay.bolha(q, j) for j in range(dados.bolhas_na_linha(q - 1))] for q in range(1, dados.questoes + 1)]
    centros = np.array([(b.x, b.y) for linha in usadas for b in linha])
    dentro = _medias(h, img, centros, PONTOS_DENTRO)
    px, py = L.PASSO / 2, L.LINHA / 2
    cantos = [
        _medias(h, img, centros + np.array([dx, dy]), PONTOS_PAPEL)
        for dx, dy in ((-px, -py), (px, -py), (-px, py), (px, py))
    ]
    ordenados = np.sort(np.stack(cantos, axis=1), axis=1)
    papel = (ordenados[:, 1] + ordenados[:, 2]) / 2
    escuridao = np.clip(1.0 - dentro / np.maximum(papel, 1.0), 0.0, 1.0).tolist()
    por_linha: list[list[float]] = []
    k = 0
    for linha in usadas:
        por_linha.append(escuridao[k : k + len(linha)])
        k += len(linha)
    todas = sorted(escuridao)
    vazia = todas[len(todas) // 4]  # a maioria das bolhas está vazia
    limiar = max(LIMIAR_MINIMO, vazia + FOLGA)
    respostas = []
    duvidosas = []
    for i, linha in enumerate(por_linha):
        marcadas = [j for j, v in enumerate(linha) if v >= limiar]
        respostas.append(BRANCO if not marcadas else "ABCDEF"[marcadas[0]] if len(marcadas) == 1 else MULTIPLA)
        if any(abs(v - limiar) < ZONA_DUVIDA for v in linha):
            duvidosas.append(i)
        elif not marcadas and max(linha) >= vazia + MARCA_FRACA:
            # Linha em branco com uma bolha bem mais escura que uma vazia: em geral um X ou
            # um risco. Não conta como resposta, mas fica para o professor conferir.
            duvidosas.append(i)
    return RespostasLidas("".join(respostas), por_linha, duvidosas, limiar)


def recortar(img: np.ndarray, folha: FolhaLocalizada, x: float, y: float, largura: float, altura: float,
             px_por_mm: int = 6) -> np.ndarray | None:
    """Retângulo da página (mm no referencial dos marcadores) sem perspectiva; None se sair da foto."""
    a, l = img.shape
    for cx, cy in ((x, y), (x + largura, y), (x + largura, y + altura), (x, y + altura)):
        p = folha.na_foto(cx, cy)
        if p.x < 0 or p.y < 0 or p.x > l - 1 or p.y > a - 1:
            return None
    gx, gy = np.meshgrid(x + (np.arange(int(largura * px_por_mm)) + 0.5) / px_por_mm,
                         y + (np.arange(int(altura * px_por_mm)) + 0.5) / px_por_mm)
    px, py = folha.homografia.aplicar(gx, gy)
    v = _bilinear(img, px, py)
    return np.where(v < 0, 255, v).astype(np.uint8)


def recortar_nome(img: np.ndarray, folha: FolhaLocalizada) -> np.ndarray | None:
    """O campo "Aluno:" do cabeçalho (nome escrito à mão); None se não estiver na foto."""
    campo = L.CAMPO_NOME_V2 if versao_layout(folha.texto_qr) == 2 else L.CAMPO_NOME
    nome = recortar(img, folha, campo.x, campo.y, campo.largura, campo.altura)
    if nome is None:
        return None
    bloco = recortar(img, folha, 0.0, 0.0, L.QUADRO_LARGURA, folha.altura, px_por_mm=1)
    if bloco is None:
        return nome
    # o papel é a maior parte do bloco e do campo: compara os tons mais claros de cada um
    def claro(r: np.ndarray, q: float) -> int:
        valores = np.sort(r, axis=None)
        return int(valores[int((valores.size - 1) * q)])

    return nome if claro(nome, 0.5) >= 0.75 * claro(bloco, 0.9) else None
