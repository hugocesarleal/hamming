# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Conteúdo do QR da folha de respostas — formatos GP3 (atual), GP2 e GP1 (ver spec/formato-qr.md)."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import string
import unicodedata
from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .marca import ATRIBUICAO

PREFIXO = "GP3."  # formato gerado hoje: corpo do GP2, folha no layout 3
PREFIXO_GP2 = "GP2."  # provas antigas (layout 2): só leitura
PREFIXO_GP1 = "GP1."  # provas antigas: só leitura
ITERACOES_PBKDF2 = 200_000
TAMANHO_PROVA_ID = 8
TAMANHO_NONCE = 12
TAMANHO_TAG = 16
MIN_ALTERNATIVAS = 2
MAX_ALTERNATIVAS = 6
ANULADA = "X"
LINHA_LETRAS = "L"  # bolhas A, B, C… (tantas quantas `a`)
LINHA_VF = "V"  # duas bolhas: V (posição 0) e F (posição 1)


class ErroQR(Exception):
    """Erro ao ler ou montar o conteúdo de um QR."""


class FormatoInvalido(ErroQR):
    """O texto não é um QR do Hamming bem formado."""


class ChaveIncorreta(ErroQR):
    """A chave não corresponde a esta prova (ou o QR foi alterado)."""


def letras(alternativas: int) -> str:
    """Letras válidas para ``alternativas`` alternativas: 4 → ``"ABCD"``."""
    return string.ascii_uppercase[:alternativas]


def novo_prova_id() -> bytes:
    return os.urandom(TAMANHO_PROVA_ID)


ALFABETO_SUGESTAO = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"  # sem 0/O, 1/I/L


def sugerir_senha(grupos: int = 3, tamanho: int = 4) -> str:
    """Chave aleatória fácil de ler e digitar no celular, ex.: ``K7QM-2XPA-9TRD``.

    3 grupos de 4 caracteres de 31 símbolos ≈ 59 bits, mais 200 mil iterações do PBKDF2.
    """
    return "-".join(
        "".join(secrets.choice(ALFABETO_SUGESTAO) for _ in range(tamanho)) for _ in range(grupos)
    )


TAMANHO_CHAVE = 12


def formatar_chave(codigo: str) -> str:
    """Código da prova no formato que entra na derivação: ``XXXX-XXXX-XXXX``.

    Aceita traços, espaços e minúsculas. Ver "Formato da chave" em spec/formato-qr.md.
    """
    c = "".join(ch for ch in codigo.upper() if ch.isalnum())
    if len(c) != TAMANHO_CHAVE:
        raise ValueError(f"o código da prova tem {TAMANHO_CHAVE} caracteres (letras e números)")
    if any(ch not in ALFABETO_SUGESTAO for ch in c):
        raise ValueError("o código da prova só usa letras e números sem 0, O, 1, I e L")
    return "-".join(c[i : i + 4] for i in range(0, TAMANHO_CHAVE, 4))


def normalizar_senha(senha: str) -> str:
    normalizada = unicodedata.normalize("NFC", senha).strip()
    if not normalizada:
        raise ValueError("a senha não pode ser vazia")
    return normalizada


def derivar_chave(senha: str, prova_id: bytes) -> bytes:
    """Deriva a chave AES-256 de uma prova a partir da senha do professor."""
    if len(prova_id) != TAMANHO_PROVA_ID:
        raise ValueError(f"prova_id deve ter {TAMANHO_PROVA_ID} bytes")
    return hashlib.pbkdf2_hmac(
        "sha256",
        normalizar_senha(senha).encode("utf-8"),
        prova_id,
        ITERACOES_PBKDF2,
        dklen=32,
    )


def bolhas_do_tipo(tipo_linha: str, alternativas: int) -> int:
    """Quantas bolhas uma linha da folha tem, pelo seu caractere em ``r``."""
    if tipo_linha == LINHA_LETRAS:
        return alternativas
    if tipo_linha == LINHA_VF:
        return 2
    if tipo_linha.isdigit() and MIN_ALTERNATIVAS <= int(tipo_linha) <= MAX_ALTERNATIVAS:
        return int(tipo_linha)
    raise ValueError(f"tipo de linha inválido: {tipo_linha!r}")


def rotulos_do_tipo(tipo_linha: str, alternativas: int) -> str:
    """O que vai impresso dentro de cada bolha da linha."""
    if tipo_linha == LINHA_LETRAS:
        return letras(alternativas)
    if tipo_linha == LINHA_VF:
        return "VF"
    return "123456"[: bolhas_do_tipo(tipo_linha, alternativas)]


@dataclass(frozen=True)
class DadosFolha:
    """O que vai cifrado no QR de uma folha de respostas.

    A folha é uma grade de *linhas* de bolhas. Numa prova só de múltipla escolha cada
    questão é uma linha. Associação e ordenação usam várias linhas (``linhas_por_questao``)
    e as questões abertas não usam nenhuma (``abertas``).
    """

    versao: int
    alternativas: int
    gabarito: str  # um caractere por linha da folha
    ordem_original: tuple[int, ...]  # um por questão fechada
    nota_maxima: float = 10.0
    pesos: tuple[float, ...] | None = None  # um por questão fechada
    nome: str | None = None
    turma: str | None = None
    tipos_linha: str | None = None  # "r": um caractere por linha; ausente = só letras
    linhas_por_questao: tuple[int, ...] | None = None  # "u"; ausente = 1 por questão
    abertas: tuple[float, ...] | None = None  # "d": peso de cada questão aberta

    def __post_init__(self) -> None:
        q = len(self.gabarito)
        if self.versao < 1:
            raise ValueError("versao deve ser >= 1")
        if not MIN_ALTERNATIVAS <= self.alternativas <= MAX_ALTERNATIVAS:
            raise ValueError(f"alternativas deve estar entre {MIN_ALTERNATIVAS} e {MAX_ALTERNATIVAS}")
        if q < 1:
            raise ValueError("o gabarito não pode ser vazio")
        if self.tipos_linha is not None and len(self.tipos_linha) != q:
            raise ValueError("tipos_linha deve ter um caractere por linha")
        for i, g in enumerate(self.gabarito):
            n = self.bolhas_na_linha(i)
            if n > self.alternativas:
                raise ValueError(f"linha {i + 1}: mais bolhas que alternativas")
            if g != ANULADA and g not in letras(n):
                raise ValueError(f"gabarito com letra inválida: {self.gabarito!r}")
        if self.linhas_por_questao is not None:
            if any(u < 1 for u in self.linhas_por_questao) or sum(self.linhas_por_questao) != q:
                raise ValueError("linhas_por_questao deve somar o número de linhas")
        nc = self.fechadas
        na = len(self.abertas or ())
        if len(self.ordem_original) != nc:
            raise ValueError("ordem_original deve ter um item por questão fechada")
        if sorted(self.ordem_original) != list(range(na + 1, na + nc + 1)):
            raise ValueError("ordem_original deve ser uma permutação dos números das questões fechadas")
        if self.nota_maxima <= 0:
            raise ValueError("nota_maxima deve ser > 0")
        if self.pesos is not None:
            if len(self.pesos) != nc:
                raise ValueError("pesos deve ter um item por questão fechada")
            if any(p <= 0 for p in self.pesos):
                raise ValueError("pesos devem ser > 0")
        if self.abertas is not None and (not self.abertas or any(p <= 0 for p in self.abertas)):
            raise ValueError("abertas deve ter pesos > 0")

    @property
    def questoes(self) -> int:
        """Número de linhas de bolhas na folha (o campo ``q``)."""
        return len(self.gabarito)

    @property
    def fechadas(self) -> int:
        return len(self.linhas_por_questao) if self.linhas_por_questao else len(self.gabarito)

    def tipo_da_linha(self, i: int) -> str:
        return self.tipos_linha[i] if self.tipos_linha else LINHA_LETRAS

    def bolhas_na_linha(self, i: int) -> int:
        return bolhas_do_tipo(self.tipo_da_linha(i), self.alternativas)

    def questao_da_linha(self) -> tuple[int, ...]:
        """Para cada linha, o índice (0-based, ordem da folha) da questão fechada."""
        if not self.linhas_por_questao:
            return tuple(range(len(self.gabarito)))
        return tuple(i for i, u in enumerate(self.linhas_por_questao) for _ in range(u))

    def para_json(self) -> dict:
        dados: dict = {
            "v": self.versao,
            "q": self.questoes,
            "a": self.alternativas,
            "g": self.gabarito,
            "o": list(self.ordem_original),
            "m": _numero(self.nota_maxima),
        }
        if self.pesos is not None:
            dados["p"] = [_numero(p) for p in self.pesos]
        if self.nome is not None:
            dados["n"] = self.nome
        if self.turma is not None:
            dados["t"] = self.turma
        if self.tipos_linha is not None:
            dados["r"] = self.tipos_linha
        if self.linhas_por_questao is not None:
            dados["u"] = list(self.linhas_por_questao)
        if self.abertas is not None:
            dados["d"] = [_numero(p) for p in self.abertas]
        return dados

    @classmethod
    def de_json(cls, dados: dict) -> DadosFolha:
        try:
            folha = cls(
                versao=int(dados["v"]),
                alternativas=int(dados["a"]),
                gabarito=str(dados["g"]),
                ordem_original=tuple(int(x) for x in dados["o"]),
                nota_maxima=float(dados["m"]),
                pesos=tuple(float(p) for p in dados["p"]) if "p" in dados else None,
                nome=dados.get("n"),
                turma=dados.get("t"),
                tipos_linha=str(dados["r"]) if "r" in dados else None,
                linhas_por_questao=tuple(int(x) for x in dados["u"]) if "u" in dados else None,
                abertas=tuple(float(x) for x in dados["d"]) if "d" in dados else None,
            )
            questoes = int(dados["q"])
        except (KeyError, TypeError, ValueError) as erro:
            raise FormatoInvalido(f"conteúdo do QR inválido: {erro}") from erro
        if questoes != folha.questoes:
            raise FormatoInvalido("campo q não confere com o gabarito")
        return folha


def _numero(valor: float) -> int | float:
    """Escreve 10.0 como 10 no JSON, para o QR ficar menor."""
    return int(valor) if float(valor).is_integer() else float(valor)


def _aad(prova_id: bytes, formato: str = "GP2") -> bytes:
    # Sempre a constante oficial, nunca o texto lido do QR.
    return formato.encode("ascii") + prova_id + ATRIBUICAO.encode("utf-8")


# ---------------------------------------------------------------------------------------
# GP2: dados em bits ("Corpo compacto" em spec/formato-qr.md) e texto em Base44.

BASE44 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ$%*+-./:"  # Base45 (RFC 9285) sem o espaço
CASAS_DECIMAIS = 3
_TIPOS_GP2 = "LV23456"  # r: código 0..6
_PRESENCA = "pntrud"


def base44(dados: bytes) -> str:
    """2 bytes → 3 símbolos, 1 byte final → 2 símbolos; o menos significativo primeiro."""
    saida = []
    for i in range(0, len(dados) - 1, 2):
        n = dados[i] * 256 + dados[i + 1]
        saida += [BASE44[n % 44], BASE44[n // 44 % 44], BASE44[n // 1936]]
    if len(dados) % 2:
        n = dados[-1]
        saida += [BASE44[n % 44], BASE44[n // 44]]
    return "".join(saida)


def de_base44(texto: str) -> bytes:
    if len(texto) % 3 == 1 or any(c not in BASE44 for c in texto):
        raise FormatoInvalido("Base44 inválido")
    saida = bytearray()
    for i in range(0, len(texto), 3):
        bloco = [BASE44.index(c) for c in texto[i:i + 3]]
        n = sum(v * 44**k for k, v in enumerate(bloco))
        if len(bloco) == 3:
            if n > 0xFFFF:
                raise FormatoInvalido("Base44 inválido")
            saida += bytes([n >> 8, n & 0xFF])
        else:
            if n > 0xFF:
                raise FormatoInvalido("Base44 inválido")
            saida.append(n)
    return bytes(saida)


class _Escritor:
    def __init__(self) -> None:
        self.valor, self.tamanho = 0, 0

    def bits(self, valor: int, largura: int) -> None:
        if not 0 <= valor < 1 << largura:
            raise ValueError(f"{valor} não cabe em {largura} bits")
        self.valor = self.valor << largura | valor
        self.tamanho += largura

    def natural(self, valor: int) -> None:
        """Blocos de 7 bits (1 de continuação + 6 de valor), o menos significativo primeiro."""
        if valor < 0:
            raise ValueError("número natural negativo")
        while True:
            resto = valor >> 6
            self.bits((64 if resto else 0) | valor & 63, 7)
            valor = resto
            if not valor:
                return

    def decimal(self, valor: float) -> None:
        """2 bits com as casas decimais (0–3) + o número sem vírgula."""
        for casas in range(CASAS_DECIMAIS + 1):
            inteiro = round(valor * 10**casas)
            if abs(inteiro - valor * 10**casas) < 1e-6 or casas == CASAS_DECIMAIS:
                break
        if inteiro <= 0:
            raise ValueError("número decimal deve ser > 0")
        self.bits(casas, 2)
        self.natural(inteiro)

    def em_bytes(self) -> bytes:
        sobra = -self.tamanho % 8
        return (self.valor << sobra).to_bytes((self.tamanho + sobra) // 8, "big")


class _Leitor:
    def __init__(self, dados: bytes) -> None:
        self.dados, self.pos = dados, 0  # pos em bits

    def bits(self, largura: int) -> int:
        valor = 0
        for _ in range(largura):
            byte = self.pos // 8
            if byte >= len(self.dados):
                raise FormatoInvalido("dados do QR terminaram antes da hora")
            valor = valor << 1 | (self.dados[byte] >> (7 - self.pos % 8)) & 1
            self.pos += 1
        return valor

    def natural(self) -> int:
        valor, deslocamento = 0, 0
        while True:
            bloco = self.bits(7)
            valor |= (bloco & 63) << deslocamento
            deslocamento += 6
            if not bloco & 64:
                return valor
            if deslocamento > 30:
                raise FormatoInvalido("número grande demais no QR")

    def decimal(self) -> float:
        casas = self.bits(2)
        return self.natural() / 10**casas

    def alinhar(self) -> None:
        if self.pos % 8 and self.bits(8 - self.pos % 8):
            raise FormatoInvalido("bits de preenchimento diferentes de zero")

    def byte(self) -> int:
        return self.bits(8)


def _largura(n: int) -> int:
    """Bits para guardar um número de 0 a n−1."""
    return max(1, (n - 1).bit_length())


def compactar(dados: DadosFolha) -> bytes:
    """O corpo GP2: os campos do JSON, na ordem da spec, em bits."""
    e = _Escritor()
    presentes = {
        "p": dados.pesos is not None, "n": dados.nome is not None, "t": dados.turma is not None,
        "r": dados.tipos_linha is not None, "u": dados.linhas_por_questao is not None,
        "d": dados.abertas is not None,
    }
    e.natural(dados.versao)
    e.natural(dados.questoes)
    e.bits(dados.alternativas - MIN_ALTERNATIVAS, 3)
    for campo in _PRESENCA:
        e.bits(int(presentes[campo]), 1)
    e.decimal(dados.nota_maxima)
    if dados.tipos_linha is not None:
        for t in dados.tipos_linha:
            e.bits(_TIPOS_GP2.index(t), 3)
    if dados.linhas_por_questao is not None:
        for u in dados.linhas_por_questao:
            e.natural(u)
    abertas = len(dados.abertas or ())
    if dados.abertas is not None:
        e.natural(abertas)
        for peso in dados.abertas:
            e.decimal(peso)
    for g in dados.gabarito:
        e.bits(7 if g == ANULADA else ord(g) - ord("A"), 3)
    largura = _largura(dados.fechadas)
    for o in dados.ordem_original:
        e.bits(o - abertas - 1, largura)
    if dados.pesos is not None:
        for peso in dados.pesos:
            e.decimal(peso)
    saida = e.em_bytes()
    for texto in (dados.nome, dados.turma):
        if texto is not None:
            b = texto.encode("utf-8")
            if len(b) > 255:
                raise ValueError("nome e turma cabem no QR com até 255 bytes")
            saida += bytes([len(b)]) + b
    return saida


def descompactar(corpo: bytes) -> DadosFolha:
    """Inverso de :func:`compactar`; qualquer problema vira :class:`FormatoInvalido`."""
    try:
        r = _Leitor(corpo)
        versao = r.natural()
        q = r.natural()
        alternativas = r.bits(3) + MIN_ALTERNATIVAS
        presentes = {campo: bool(r.bits(1)) for campo in _PRESENCA}
        if not 1 <= q <= 1000:
            raise FormatoInvalido("número de linhas inválido")
        nota_maxima = r.decimal()
        tipos = None
        if presentes["r"]:
            codigos = [r.bits(3) for _ in range(q)]
            if any(c >= len(_TIPOS_GP2) for c in codigos):
                raise FormatoInvalido("tipo de linha inválido")
            tipos = "".join(_TIPOS_GP2[c] for c in codigos)
        linhas = None
        if presentes["u"]:
            lista: list[int] = []
            while sum(lista) < q:
                lista.append(r.natural())
                if lista[-1] < 1:
                    raise FormatoInvalido("questão sem linhas")
            linhas = tuple(lista)
        abertas = None
        if presentes["d"]:
            quantas = r.natural()
            if not 1 <= quantas <= 1000:
                raise FormatoInvalido("número de abertas inválido")
            abertas = tuple(r.decimal() for _ in range(quantas))
        codigos = [r.bits(3) for _ in range(q)]
        if any(c == 6 for c in codigos):
            raise FormatoInvalido("gabarito inválido")
        gabarito = "".join(ANULADA if c == 7 else chr(ord("A") + c) for c in codigos)
        fechadas = len(linhas) if linhas else q
        na = len(abertas or ())
        largura = _largura(fechadas)
        ordem = tuple(r.bits(largura) + na + 1 for _ in range(fechadas))
        pesos = tuple(r.decimal() for _ in range(fechadas)) if presentes["p"] else None
        r.alinhar()
        textos = {}
        for campo in "nt":
            if presentes[campo]:
                tamanho = r.byte()
                textos[campo] = bytes(r.byte() for _ in range(tamanho)).decode("utf-8")
        if r.pos != len(corpo) * 8:
            raise FormatoInvalido("sobram dados no QR")
        return DadosFolha(
            versao=versao, alternativas=alternativas, gabarito=gabarito, ordem_original=ordem,
            nota_maxima=nota_maxima, pesos=pesos, nome=textos.get("n"), turma=textos.get("t"),
            tipos_linha=tipos, linhas_por_questao=linhas, abertas=abertas,
        )
    except (ValueError, UnicodeDecodeError) as erro:
        if isinstance(erro, FormatoInvalido):
            raise
        raise FormatoInvalido(f"conteúdo do QR inválido: {erro}") from erro


def _normalizar_autoria(linha: str) -> str:
    """Tolera leitores que decodificam UTF-8 como Latin-1 (``Â©``)."""
    return unicodedata.normalize("NFC", linha.replace("Â©", "©")).strip()


def codificar(
    dados: DadosFolha, chave: bytes, prova_id: bytes, nonce: bytes | None = None, formato: str = "GP3"
) -> str:
    """Monta o texto do QR. ``nonce`` e os formatos antigos só devem ser usados em testes."""
    if len(prova_id) != TAMANHO_PROVA_ID:
        raise ValueError(f"prova_id deve ter {TAMANHO_PROVA_ID} bytes")
    if nonce is None:
        nonce = os.urandom(TAMANHO_NONCE)
    if len(nonce) != TAMANHO_NONCE:
        raise ValueError(f"nonce deve ter {TAMANHO_NONCE} bytes")
    if formato == "GP1":
        claro = json.dumps(dados.para_json(), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        cifrado = AESGCM(chave).encrypt(nonce, claro, _aad(prova_id, "GP1"))
        texto = base64.urlsafe_b64encode(prova_id + nonce + cifrado).rstrip(b"=").decode("ascii")
        return f"{ATRIBUICAO}\n{PREFIXO_GP1}{texto}"
    if formato not in ("GP2", "GP3"):
        raise ValueError(f"formato desconhecido: {formato}")
    cifrado = AESGCM(chave).encrypt(nonce, compactar(dados), _aad(prova_id, formato))
    return f"{ATRIBUICAO}\n{formato}.{base44(prova_id + nonce + cifrado)}"


def _binario(texto: str) -> tuple[str, bytes]:
    """O formato ("GP1", "GP2" ou "GP3") e o binário da carga."""
    linhas = texto.replace("\r\n", "\n").strip().split("\n")
    if len(linhas) != 2:
        raise FormatoInvalido("não é um QR do Hamming (esperava autoria + carga)")
    autoria, carga = linhas[0], linhas[1].strip()
    if _normalizar_autoria(autoria) != ATRIBUICAO:
        raise FormatoInvalido("QR sem a autoria oficial do Hamming")
    if carga.startswith((PREFIXO, PREFIXO_GP2)):
        formato, binario = carga[:3], de_base44(carga[len(PREFIXO):])
    elif carga.startswith(PREFIXO_GP1):
        corpo = carga[len(PREFIXO_GP1):]
        try:
            formato, binario = "GP1", base64.urlsafe_b64decode(corpo + "=" * (-len(corpo) % 4))
        except ValueError as erro:
            raise FormatoInvalido("base64 inválido") from erro
    else:
        raise FormatoInvalido("não é um QR do Hamming (prefixo GP3. ausente)")
    if len(binario) < TAMANHO_PROVA_ID + TAMANHO_NONCE + TAMANHO_TAG + 1:
        raise FormatoInvalido("QR curto demais")
    return formato, binario


def versao_layout(texto: str) -> int:
    """Layout da folha impressa com este QR: 3 no GP3; 2 nos formatos anteriores."""
    return 3 if _binario(texto)[0] == "GP3" else 2


def ler_prova_id(texto: str) -> bytes:
    """Identifica a prova sem precisar da senha."""
    return _binario(texto)[1][:TAMANHO_PROVA_ID]


def decodificar(texto: str, chave: bytes) -> DadosFolha:
    formato, binario = _binario(texto)
    prova_id = binario[:TAMANHO_PROVA_ID]
    nonce = binario[TAMANHO_PROVA_ID:TAMANHO_PROVA_ID + TAMANHO_NONCE]
    cifrado = binario[TAMANHO_PROVA_ID + TAMANHO_NONCE:]
    try:
        claro = AESGCM(chave).decrypt(nonce, cifrado, _aad(prova_id, formato))
    except InvalidTag as erro:
        raise ChaveIncorreta("chave incorreta para esta prova") from erro
    if formato in ("GP2", "GP3"):
        return descompactar(claro)
    try:
        dados = json.loads(claro.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as erro:
        raise FormatoInvalido("JSON inválido dentro do QR") from erro
    return DadosFolha.de_json(dados)
