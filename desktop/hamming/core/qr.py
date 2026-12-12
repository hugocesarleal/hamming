# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Conteúdo do QR da folha de respostas — formato GP1 (ver spec/formato-qr.md)."""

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

PREFIXO = "GP1."
ITERACOES_PBKDF2 = 200_000
TAMANHO_PROVA_ID = 8
TAMANHO_NONCE = 12
TAMANHO_TAG = 16
MIN_ALTERNATIVAS = 2
MAX_ALTERNATIVAS = 6
ANULADA = "X"


class ErroQR(Exception):
    """Erro ao ler ou montar o conteúdo de um QR."""


class FormatoInvalido(ErroQR):
    """O texto não é um QR GP1 bem formado."""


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


@dataclass(frozen=True)
class DadosFolha:
    """O que vai cifrado no QR de uma folha de respostas."""

    versao: int
    alternativas: int
    gabarito: str
    ordem_original: tuple[int, ...]
    nota_maxima: float = 10.0
    pesos: tuple[float, ...] | None = None
    nome: str | None = None
    turma: str | None = None

    def __post_init__(self) -> None:
        q = len(self.gabarito)
        if self.versao < 1:
            raise ValueError("versao deve ser >= 1")
        if not MIN_ALTERNATIVAS <= self.alternativas <= MAX_ALTERNATIVAS:
            raise ValueError(f"alternativas deve estar entre {MIN_ALTERNATIVAS} e {MAX_ALTERNATIVAS}")
        if q < 1:
            raise ValueError("o gabarito não pode ser vazio")
        validas = set(letras(self.alternativas)) | {ANULADA}
        if not set(self.gabarito) <= validas:
            raise ValueError(f"gabarito com letra inválida: {self.gabarito!r}")
        if len(self.ordem_original) != q:
            raise ValueError("ordem_original deve ter um item por questão")
        if sorted(self.ordem_original) != list(range(1, q + 1)):
            raise ValueError("ordem_original deve ser uma permutação de 1..q")
        if self.nota_maxima <= 0:
            raise ValueError("nota_maxima deve ser > 0")
        if self.pesos is not None:
            if len(self.pesos) != q:
                raise ValueError("pesos deve ter um item por questão")
            if any(p <= 0 for p in self.pesos):
                raise ValueError("pesos devem ser > 0")

    @property
    def questoes(self) -> int:
        return len(self.gabarito)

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


def _aad(prova_id: bytes) -> bytes:
    # Sempre a constante oficial, nunca o texto lido do QR.
    return b"GP1" + prova_id + ATRIBUICAO.encode("utf-8")


def _normalizar_autoria(linha: str) -> str:
    """Tolera leitores que decodificam UTF-8 como Latin-1 (``Â©``)."""
    return unicodedata.normalize("NFC", linha.replace("Â©", "©")).strip()


def codificar(dados: DadosFolha, chave: bytes, prova_id: bytes, nonce: bytes | None = None) -> str:
    """Monta o texto do QR. ``nonce`` só deve ser passado em testes."""
    if len(prova_id) != TAMANHO_PROVA_ID:
        raise ValueError(f"prova_id deve ter {TAMANHO_PROVA_ID} bytes")
    if nonce is None:
        nonce = os.urandom(TAMANHO_NONCE)
    if len(nonce) != TAMANHO_NONCE:
        raise ValueError(f"nonce deve ter {TAMANHO_NONCE} bytes")
    claro = json.dumps(dados.para_json(), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    cifrado = AESGCM(chave).encrypt(nonce, claro, _aad(prova_id))
    binario = prova_id + nonce + cifrado
    carga = PREFIXO + base64.urlsafe_b64encode(binario).rstrip(b"=").decode("ascii")
    return f"{ATRIBUICAO}\n{carga}"


def _binario(texto: str) -> bytes:
    linhas = texto.replace("\r\n", "\n").strip().split("\n")
    if len(linhas) != 2:
        raise FormatoInvalido("não é um QR do Hamming (esperava autoria + carga)")
    autoria, carga = linhas[0], linhas[1].strip()
    if _normalizar_autoria(autoria) != ATRIBUICAO:
        raise FormatoInvalido("QR sem a autoria oficial do Hamming")
    if not carga.startswith(PREFIXO):
        raise FormatoInvalido("não é um QR do Hamming (prefixo GP1. ausente)")
    corpo = carga[len(PREFIXO):]
    try:
        binario = base64.urlsafe_b64decode(corpo + "=" * (-len(corpo) % 4))
    except ValueError as erro:
        raise FormatoInvalido("base64 inválido") from erro
    if len(binario) < TAMANHO_PROVA_ID + TAMANHO_NONCE + TAMANHO_TAG + 1:
        raise FormatoInvalido("QR curto demais")
    return binario


def ler_prova_id(texto: str) -> bytes:
    """Identifica a prova sem precisar da senha."""
    return _binario(texto)[:TAMANHO_PROVA_ID]


def decodificar(texto: str, chave: bytes) -> DadosFolha:
    binario = _binario(texto)
    prova_id = binario[:TAMANHO_PROVA_ID]
    nonce = binario[TAMANHO_PROVA_ID:TAMANHO_PROVA_ID + TAMANHO_NONCE]
    cifrado = binario[TAMANHO_PROVA_ID + TAMANHO_NONCE:]
    try:
        claro = AESGCM(chave).decrypt(nonce, cifrado, _aad(prova_id))
    except InvalidTag as erro:
        raise ChaveIncorreta("chave incorreta para esta prova") from erro
    try:
        dados = json.loads(claro.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as erro:
        raise FormatoInvalido("JSON inválido dentro do QR") from erro
    return DadosFolha.de_json(dados)
