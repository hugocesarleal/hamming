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
LINHA_LETRAS = "L"  # bolhas A, B, C… (tantas quantas `a`)
LINHA_VF = "V"  # duas bolhas: V (posição 0) e F (posição 1)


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
