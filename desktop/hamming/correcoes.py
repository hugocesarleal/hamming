# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Correção no PC a partir das fotos das folhas de respostas (para quem não usa o app Android).

O professor fotografa as folhas com qualquer celular, passa as fotos para o computador e as
envia na página de correção da prova. Cada foto é lida como no celular: o QR diz de qual
prova é a folha, e o código da prova (guardado aqui) decifra o gabarito.
"""

from __future__ import annotations

import csv
import io
import hashlib
import json
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw
from sqlmodel import Session, select

from .config import pasta_correcoes
from .core import layout as L
from .core.correcao import BRANCO, MULTIPLA, Resultado, Situacao, corrigir
from .core.leitura import (
    FolhaNaoEncontrada,
    FotoInvalida,
    Homografia,
    Ponto,
    abrir_foto,
    ler_bolhas,
    localizar,
    recortar_nome,
)
from .core.qr import ChaveIncorreta, DadosFolha, ErroQR, decodificar, derivar_chave, ler_prova_id, rotulos_do_tipo, versao_layout
from .db import Correcao, Prova

LADO_FOTO = 2000  # a foto é guardada com no máximo este lado (px)


class ErroCorrecao(Exception):
    """A foto não pôde ser corrigida; a mensagem é para o professor."""


@lru_cache(maxsize=64)
def _chave(prova_id_hex: str, codigo: str) -> bytes:
    return derivar_chave(codigo, bytes.fromhex(prova_id_hex))


def chave_da_prova(prova: Prova) -> bytes:
    return _chave(prova.prova_id, prova.chave)


def dados_da_folha(prova: Prova, c: Correcao) -> DadosFolha:
    return decodificar(c.texto_qr, chave_da_prova(prova))


def anuladas_da_prova(prova: Prova) -> set[int]:
    return {int(n) for n in prova.anuladas.split(",") if n.strip().isdigit()}


def notas_abertas(c: Correcao) -> list[float] | None:
    return json.loads(c.notas_abertas) if c.notas_abertas else None


def duvidosas(c: Correcao) -> list[int]:
    return [int(n) for n in c.duvidosas.split(",") if n.strip().isdigit()]


def avaliar(prova: Prova, c: Correcao, dados: DadosFolha | None = None) -> Resultado:
    dados = dados or dados_da_folha(prova, c)
    return corrigir(dados, c.respostas, anuladas_da_prova(prova), notas_abertas(c))


@dataclass(frozen=True)
class FotoCorrigida:
    correcao: Correcao
    prova: Prova
    resultado: Resultado
    substituiu: bool  # a mesma folha já tinha sido corrigida: a foto nova a substituiu


def corrigir_foto(s: Session, conteudo: bytes) -> FotoCorrigida:
    """Lê a foto, acha a prova pelo QR, corrige e guarda (com a foto, reduzida)."""
    try:
        img, foto = abrir_foto(conteudo)
        folha = localizar(img)
    except (FotoInvalida, FolhaNaoEncontrada) as e:
        raise ErroCorrecao(str(e)) from e
    try:
        pid = ler_prova_id(folha.texto_qr)
    except ErroQR as e:
        raise ErroCorrecao("O QR Code desta foto não é de uma folha de respostas do Hamming.") from e
    prova = s.exec(select(Prova).where(Prova.prova_id == pid.hex())).first()
    if prova is None:
        raise ErroCorrecao("Esta folha é de uma prova que não está cadastrada neste computador.")
    try:
        dados = decodificar(folha.texto_qr, chave_da_prova(prova))
    except ChaveIncorreta as e:
        raise ErroCorrecao(f"O código da prova “{prova.titulo}” foi alterado depois da impressão desta folha.") from e
    except ErroQR as e:
        raise ErroCorrecao("O QR Code desta folha está danificado.") from e
    folha = folha.para_prova(dados)
    lidas = ler_bolhas(folha, img, dados)
    nome = recortar_nome(img, folha)

    # Folha com o nome do aluno impresso é única: uma foto nova dela substitui a anterior.
    # Sem nome, todas as cópias de uma versão têm o mesmo QR: só a mesma foto substitui.
    hash_foto = hashlib.sha256(conteudo).hexdigest()
    mesma = select(Correcao).where(Correcao.prova_id == prova.id)
    if dados.nome:
        mesma = mesma.where(Correcao.texto_qr == folha.texto_qr)
    else:
        mesma = mesma.where(Correcao.hash_foto == hash_foto)
    c = s.exec(mesma).first()
    substituiu = c is not None
    if c is None:
        c = Correcao(prova_id=prova.id, texto_qr=folha.texto_qr, aluno=dados.nome or "", lidas="", respostas="")
    c.hash_foto = hash_foto
    c.lidas = c.respostas = lidas.respostas
    c.duvidosas = ",".join(map(str, lidas.duvidosas))
    s.add(c)
    s.commit()
    s.refresh(c)

    fator = min(1.0, LADO_FOTO / max(foto.size))
    reduzida = foto.convert("RGB")
    if fator < 1:
        reduzida = reduzida.resize((round(foto.width * fator), round(foto.height * fator)), Image.LANCZOS)
    c.foto = f"{c.id}.jpg"
    reduzida.save(pasta_correcoes() / c.foto, "JPEG", quality=85)
    c.cantos = json.dumps({"cantos": [[p.x * fator, p.y * fator] for p in folha.cantos], "altura": folha.altura})
    c.tem_nome = nome is not None
    if nome is not None:
        Image.fromarray(nome).save(pasta_correcoes() / f"{c.id}-nome.png")
    s.add(c)
    s.commit()
    s.refresh(c)
    return FotoCorrigida(c, prova, avaliar(prova, c, dados), substituiu)


def apagar_arquivos(c: Correcao) -> None:
    for nome in (c.foto, f"{c.id}-nome.png"):
        if nome:
            (pasta_correcoes() / nome).unlink(missing_ok=True)


def caminho_nome(c: Correcao) -> Path:
    return pasta_correcoes() / f"{c.id}-nome.png"


# ---------------------------------------------------------------- linhas da folha


@dataclass(frozen=True)
class LinhaFolha:
    indice: int  # 0-based
    rotulo: str  # como impresso na folha: "7", "8a"
    opcoes: str  # rótulo de cada bolha: "ABCDE", "VF", "123"
    gabarito: str  # letra (A = 1ª bolha) ou "X" (anulada na impressão)
    lida: str
    resposta: str
    situacao: Situacao
    duvidosa: bool

    def legivel(self, letra: str) -> str:
        """Letra da folha (A = 1ª bolha) como o aluno vê: "B", "V", "2"."""
        if letra in "ABCDEF" and letra:
            i = "ABCDEF".index(letra)
            return self.opcoes[i] if i < len(self.opcoes) else letra
        return {BRANCO: "em branco", MULTIPLA: "várias"}.get(letra, letra)


def linhas_da_folha(c: Correcao, dados: DadosFolha, resultado: Resultado) -> list[LinhaFolha]:
    abertas = len(dados.abertas or ())
    lpq = dados.linhas_por_questao or (1,) * dados.fechadas
    rotulos = []
    for k, n in enumerate(lpq):
        numero = abertas + k + 1
        rotulos += [str(numero)] if n == 1 else [f"{numero}{chr(97 + j)}" for j in range(n)]
    marcadas = set(duvidosas(c))
    return [
        LinhaFolha(
            i, rotulos[i], rotulos_do_tipo(dados.tipo_da_linha(i), dados.alternativas), dados.gabarito[i],
            c.lidas[i], c.respostas[i], resultado.situacoes[i], i in marcadas,
        )
        for i in range(dados.questoes)
    ]


# ---------------------------------------------------------------- foto com as marcas

COR_CERTA = (46, 125, 82)
COR_ERRADA = (192, 70, 38)
COR_CONFERIR = (214, 160, 0)
COR_ANULADA = (130, 130, 130)


def foto_marcada(c: Correcao, dados: DadosFolha, resultado: Resultado, inteira: bool = False) -> bytes:
    """A foto salva com a leitura desenhada: verde = certa, vermelho = errada, amarelo = conferir.

    Sem ``inteira``, recortada no quadro de respostas (e no nome, logo acima dele)."""
    foto = Image.open(pasta_correcoes() / c.foto).convert("RGB")
    recorte = None
    if c.cantos:
        info = json.loads(c.cantos)
        cantos = [Ponto(x, y) for x, y in info["cantos"]]
        altura = info["altura"]
        h = Homografia.de([Ponto(0, 0), Ponto(L.QUADRO_LARGURA, 0), Ponto(L.QUADRO_LARGURA, altura), Ponto(0, altura)], cantos)
        lay = L.layout(dados.questoes, dados.alternativas, versao_layout(c.texto_qr))
        desenho = ImageDraw.Draw(foto)
        escala = abs(h.ponto(L.QUADRO_LARGURA, 0).x - h.ponto(0, 0).x) / L.QUADRO_LARGURA or 1
        raio = L.DIAMETRO / 2 * escala * 1.25
        espessura = max(2, round(escala * 0.45))
        marcadas = set(duvidosas(c))
        for i in range(dados.questoes):
            situacao = resultado.situacoes[i]
            n = dados.bolhas_na_linha(i)
            if i in marcadas:
                a = h.ponto(lay.bolha(i + 1, 0).x - L.PASSO / 2, lay.bolha(i + 1, 0).y - L.LINHA / 2 + 0.3)
                b = h.ponto(lay.bolha(i + 1, n - 1).x + L.PASSO / 2, lay.bolha(i + 1, 0).y + L.LINHA / 2 - 0.3)
                desenho.rectangle([min(a.x, b.x), min(a.y, b.y), max(a.x, b.x), max(a.y, b.y)], outline=COR_CONFERIR, width=espessura)
            for j in range(n):
                letra = "ABCDEF"[j]
                b = lay.bolha(i + 1, j)
                p = h.ponto(b.x, b.y)
                caixa = [p.x - raio, p.y - raio, p.x + raio, p.y + raio]
                marcada = c.respostas[i] == letra
                if situacao == Situacao.ANULADA:
                    if marcada:
                        desenho.ellipse(caixa, outline=COR_ANULADA, width=espessura)
                elif marcada:
                    desenho.ellipse(caixa, outline=COR_CERTA if situacao == Situacao.CERTA else COR_ERRADA, width=espessura)
                elif dados.gabarito[i] == letra:
                    desenho.ellipse(caixa, outline=COR_CERTA, width=max(1, espessura // 2))
        if not inteira:
            pontos = [h.ponto(x, y) for x in (-6.0, L.QUADRO_LARGURA + 6) for y in (L.CAMPO_NOME.y - 2, altura + 6)]
            recorte = (
                max(0, int(min(p.x for p in pontos))), max(0, int(min(p.y for p in pontos))),
                min(foto.width, int(max(p.x for p in pontos)) + 1), min(foto.height, int(max(p.y for p in pontos)) + 1),
            )
    if recorte and recorte[2] - recorte[0] > 50 and recorte[3] - recorte[1] > 50:
        foto = foto.crop(recorte)
    saida = io.BytesIO()
    foto.save(saida, "JPEG", quality=85)
    return saida.getvalue()


# ---------------------------------------------------------------- notas da prova


def _chave_nome(nome: str) -> str:
    return unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().casefold().strip()


@dataclass(frozen=True)
class NotaAluno:
    correcao: Correcao
    dados: DadosFolha
    resultado: Resultado
    conferir: int  # linhas marcadas para conferir
    repetido: bool  # outro aluno com o mesmo nome


def notas_da_prova(s: Session, prova: Prova) -> list[NotaAluno]:
    """Todas as folhas corrigidas da prova, em ordem alfabética (sem nome no fim)."""
    correcoes = s.exec(select(Correcao).where(Correcao.prova_id == prova.id)).all()
    nomes = [_chave_nome(c.aluno) for c in correcoes]
    notas = []
    for c, chave in zip(correcoes, nomes):
        dados = dados_da_folha(prova, c)
        notas.append(NotaAluno(c, dados, avaliar(prova, c, dados), len(duvidosas(c)), bool(chave) and nomes.count(chave) > 1))
    return sorted(notas, key=lambda n: (not n.correcao.aluno.strip(), _chave_nome(n.correcao.aluno), n.correcao.id))


@dataclass(frozen=True)
class EstatisticaQuestao:
    numero: int  # número original (abertas primeiro)
    acertos: float  # fração média de acerto (0 a 1)
    folhas: int


def estatisticas(notas: list[NotaAluno], anuladas: set[int]) -> list[EstatisticaQuestao]:
    """Acerto médio de cada questão fechada (pela numeração original da prova)."""
    soma: dict[int, float] = {}
    conta: dict[int, int] = {}
    for n in notas:
        pesos = n.dados.pesos or (1.0,) * n.dados.fechadas
        for k, original in enumerate(n.dados.ordem_original):
            if original in anuladas:
                continue
            soma[original] = soma.get(original, 0.0) + (n.resultado.pontos_questoes[k] / pesos[k] if pesos[k] else 0.0)
            conta[original] = conta.get(original, 0) + 1
    return [EstatisticaQuestao(q, soma[q] / conta[q], conta[q]) for q in sorted(soma)]


def planilha(prova: Prova, notas: list[NotaAluno]) -> str:
    """CSV (separado por ponto e vírgula, como o Excel em português espera)."""
    saida = io.StringIO()
    w = csv.writer(saida, delimiter=";", lineterminator="\r\n")
    w.writerow(["Aluno", "Turma", "Versão", "Nota", "Acertos", "Linhas", "Abertas pendentes", "Respostas"])
    for n in notas:
        r = n.resultado
        w.writerow([
            n.correcao.aluno, n.dados.turma or "", n.dados.versao, f"{r.nota:.2f}".replace(".", ","),
            r.acertos, n.dados.questoes, "sim" if r.abertas_pendentes else "", n.correcao.respostas,
        ])
    return "﻿" + saida.getvalue()
