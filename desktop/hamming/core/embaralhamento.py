# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Gera as versões de uma prova de forma determinística.

A versão ``k`` de uma prova com a seed ``s`` é sempre a mesma, em qualquer máquina e
versão do Python. Assim dá para reimprimir a versão 17 sem guardar o PDF. Por isso o
gerador pseudoaleatório é próprio (HMAC-SHA256 em modo contador), e não o ``random``.

Isso só roda no PC: o celular recebe o gabarito pronto pelo QR.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from collections.abc import Hashable, Sequence
from dataclasses import dataclass

from .qr import LINHA_LETRAS, LINHA_VF, MAX_ALTERNATIVAS, MIN_ALTERNATIVAS, letras

# Tipos de questão
MULTIPLA = "multipla"  # uma alternativa correta
VF = "vf"  # verdadeiro ou falso: alternativas (V, F), uma correta
ASSOCIACAO = "associacao"  # itens da coluna A recebem o número do par na coluna B
ORDENACAO = "ordenacao"  # itens recebem a sua posição na sequência correta
ABERTA = "aberta"  # resposta escrita no caderno; nota lançada pelo professor
TIPOS = (MULTIPLA, VF, ASSOCIACAO, ORDENACAO, ABERTA)
FECHADAS = (MULTIPLA, VF, ASSOCIACAO, ORDENACAO)


@dataclass(frozen=True)
class ItemBase:
    """Item de associação (``par`` = índice da opção certa) ou de ordenação."""

    id: Hashable
    par: int | None = None


@dataclass(frozen=True)
class AlternativaBase:
    id: Hashable
    correta: bool = False
    fixa: bool = False  # ex.: "todas as anteriores" não muda de lugar


@dataclass(frozen=True)
class QuestaoBase:
    id: Hashable
    alternativas: tuple[AlternativaBase, ...] = ()
    embaralhar_alternativas: bool = True
    fixa: bool = False  # a questão não muda de posição na prova
    tipo: str = MULTIPLA
    itens: tuple[ItemBase, ...] = ()  # associação: coluna A; ordenação: na ordem certa
    opcoes: tuple[Hashable, ...] = ()  # associação: coluna B

    @property
    def fechada(self) -> bool:
        return self.tipo != ABERTA

    def linhas(self, alternativas: int) -> str:
        """Tipo de cada linha que a questão ocupa na folha (ver ``DadosFolha.tipos_linha``)."""
        if self.tipo == MULTIPLA:
            return LINHA_LETRAS
        if self.tipo == VF:
            return LINHA_VF
        if self.tipo == ASSOCIACAO:
            return str(len(self.opcoes)) * len(self.itens)
        if self.tipo == ORDENACAO:
            return str(len(self.itens)) * len(self.itens)
        return ""

    def bolhas(self) -> int:
        """Bolhas que a questão precisa por linha (0 para aberta)."""
        return {MULTIPLA: len(self.alternativas), VF: 2, ASSOCIACAO: len(self.opcoes),
                ORDENACAO: len(self.itens)}.get(self.tipo, 0)


@dataclass(frozen=True)
class QuestaoNaVersao:
    id: Hashable
    numero_original: int  # 1-based, numeração da prova sem embaralhar (abertas primeiro)
    alternativas: tuple[Hashable, ...]  # ids na ordem em que aparecem (múltipla, V/F)
    correta: int  # índice da correta em ``alternativas`` (-1 se não se aplica)
    tipo: str = MULTIPLA
    itens: tuple[Hashable, ...] = ()  # ids dos itens na ordem em que aparecem
    opcoes: tuple[Hashable, ...] = ()  # ids das opções (associação) na ordem em que aparecem
    respostas: str = ""  # gabarito das linhas desta questão; vazio se aberta
    tipos_linha: str = ""


@dataclass(frozen=True)
class Versao:
    numero: int
    questoes: tuple[QuestaoNaVersao, ...]  # abertas primeiro, depois as fechadas

    @property
    def fechadas(self) -> tuple[QuestaoNaVersao, ...]:
        return tuple(q for q in self.questoes if q.tipo != ABERTA)

    @property
    def abertas(self) -> tuple[QuestaoNaVersao, ...]:
        return tuple(q for q in self.questoes if q.tipo == ABERTA)

    @property
    def gabarito(self) -> str:
        return "".join(q.respostas for q in self.fechadas)

    @property
    def tipos_linha(self) -> str:
        return "".join(q.tipos_linha for q in self.fechadas)

    @property
    def linhas_por_questao(self) -> tuple[int, ...]:
        return tuple(len(q.respostas) for q in self.fechadas)

    @property
    def ordem_original(self) -> tuple[int, ...]:
        """Número original de cada questão fechada, na ordem da folha."""
        return tuple(q.numero_original for q in self.fechadas)


def nova_seed() -> bytes:
    return os.urandom(16)


class _Sorteio:
    """Gerador determinístico: HMAC-SHA256(seed, rótulo || contador)."""

    def __init__(self, seed: bytes, rotulo: str) -> None:
        self._seed = seed
        self._rotulo = rotulo.encode("utf-8")
        self._contador = 0

    def _u64(self) -> int:
        bloco = hmac.new(
            self._seed, self._rotulo + b"|" + self._contador.to_bytes(8, "big"), hashlib.sha256
        ).digest()
        self._contador += 1
        return int.from_bytes(bloco[:8], "big")

    def abaixo_de(self, n: int) -> int:
        """Inteiro uniforme em [0, n), sem viés (amostragem por rejeição)."""
        limite = (1 << 64) - (1 << 64) % n
        while True:
            valor = self._u64()
            if valor < limite:
                return valor % n

    def embaralhar_livres(self, itens: list, fixos: Sequence[bool]) -> list:
        """Fisher–Yates só entre as posições não fixas."""
        livres = [i for i, fixo in enumerate(fixos) if not fixo]
        resultado = list(itens)
        valores = [resultado[i] for i in livres]
        for i in range(len(valores) - 1, 0, -1):
            j = self.abaixo_de(i + 1)
            valores[i], valores[j] = valores[j], valores[i]
        for posicao, valor in zip(livres, valores):
            resultado[posicao] = valor
        return resultado


def validar(questoes: Sequence[QuestaoBase], alternativas: int) -> None:
    if not any(q.fechada for q in questoes):
        raise ValueError("a prova precisa de pelo menos uma questão de marcar na folha")
    if not MIN_ALTERNATIVAS <= alternativas <= MAX_ALTERNATIVAS:
        raise ValueError(f"alternativas deve estar entre {MIN_ALTERNATIVAS} e {MAX_ALTERNATIVAS}")
    for n, q in enumerate(questoes, start=1):
        validar_questao(q, alternativas, n)


def validar_questao(q: QuestaoBase, alternativas: int, n: int = 1) -> None:
    """Confere uma questão isolada; ``alternativas`` = bolhas por linha da folha."""
    if q.tipo not in TIPOS:
        raise ValueError(f"questão {n}: tipo desconhecido {q.tipo!r}")
    if q.tipo in (MULTIPLA, VF):
        minimo, maximo = (2, 2) if q.tipo == VF else (MIN_ALTERNATIVAS, alternativas)
        if not minimo <= len(q.alternativas) <= maximo:
            raise ValueError(f"questão {n}: deve ter entre {minimo} e {maximo} alternativas")
        if sum(a.correta for a in q.alternativas) != 1:
            raise ValueError(f"questão {n}: deve ter exatamente uma alternativa correta")
    elif q.tipo == ASSOCIACAO:
        if len(q.itens) < 2 or not len(q.itens) <= len(q.opcoes) <= alternativas:
            raise ValueError(f"questão {n}: associação precisa de 2+ itens e até {alternativas} opções")
        if any(i.par is None or not 0 <= i.par < len(q.opcoes) for i in q.itens):
            raise ValueError(f"questão {n}: todo item precisa de um par válido")
    elif q.tipo == ORDENACAO:
        if not MIN_ALTERNATIVAS <= len(q.itens) <= alternativas:
            raise ValueError(f"questão {n}: ordenação precisa de 2 a {alternativas} itens")


def gerar_versao(
    questoes: Sequence[QuestaoBase],
    seed: bytes,
    numero: int,
    alternativas: int = 5,
    embaralhar_questoes: bool = True,
    ordem_fechadas: Sequence[int] | None = None,
) -> Versao:
    """Gera a versão ``numero`` (1-based) da prova.

    ``alternativas`` é o número de bolhas por questão na folha. Questões com menos
    alternativas apenas não usam as últimas letras.

    ``ordem_fechadas`` (índices em ``questoes``) substitui a ordem sorteada das questões
    fechadas, por exemplo para a paginação evitar espaços em branco. As fixas continuam no
    lugar e o sorteio das alternativas não muda.
    """
    validar(questoes, alternativas)
    if numero < 1:
        raise ValueError("o número da versão começa em 1")

    sorteio = _Sorteio(seed, f"versao:{numero}")
    # Abertas sempre primeiro e sempre na mesma ordem, em todas as versões: a questão 1 é
    # a mesma pergunta em todos os cadernos, o que facilita a correção à mão.
    abertas = [i for i, q in enumerate(questoes) if not q.fechada]
    fechadas = [i for i, q in enumerate(questoes) if q.fechada]
    numero_original = {i: n for n, i in enumerate(abertas + fechadas, start=1)}
    if embaralhar_questoes:
        fechadas_sorteadas = sorteio.embaralhar_livres(fechadas, [questoes[i].fixa for i in fechadas])
    else:
        fechadas_sorteadas = list(fechadas)
    if ordem_fechadas is not None:
        ordem_fechadas = list(ordem_fechadas)
        if sorted(ordem_fechadas) != sorted(fechadas):
            raise ValueError("ordem_fechadas precisa ter exatamente as questões fechadas")
        if any(questoes[i].fixa and ordem_fechadas[k] != i
               for k, i in enumerate(fechadas_sorteadas)):
            raise ValueError("ordem_fechadas não pode mover uma questão fixa")
        fechadas = ordem_fechadas
    else:
        fechadas = fechadas_sorteadas

    ab = letras(MAX_ALTERNATIVAS)
    resultado: list[QuestaoNaVersao] = []
    for indice in abertas + fechadas:
        q = questoes[indice]
        n = numero_original[indice]
        if q.tipo in (MULTIPLA, VF):
            alts = list(q.alternativas)
            if q.embaralhar_alternativas and q.tipo == MULTIPLA:
                alts = sorteio.embaralhar_livres(alts, [a.fixa for a in alts])
            correta = next(i for i, a in enumerate(alts) if a.correta)
            resultado.append(QuestaoNaVersao(
                q.id, n, tuple(a.id for a in alts), correta, q.tipo,
                respostas=ab[correta], tipos_linha=q.linhas(alternativas),
            ))
        elif q.tipo == ASSOCIACAO:
            itens = list(q.itens)
            opcoes = list(range(len(q.opcoes)))
            if q.embaralhar_alternativas:
                itens = sorteio.embaralhar_livres(itens, [False] * len(itens))
                opcoes = sorteio.embaralhar_livres(opcoes, [False] * len(opcoes))
            respostas = "".join(ab[opcoes.index(item.par)] for item in itens)
            resultado.append(QuestaoNaVersao(
                q.id, n, (), -1, q.tipo, tuple(i.id for i in itens),
                tuple(q.opcoes[o] for o in opcoes), respostas, q.linhas(alternativas),
            ))
        elif q.tipo == ORDENACAO:
            posicoes = list(range(len(q.itens)))
            if q.embaralhar_alternativas:
                posicoes = sorteio.embaralhar_livres(posicoes, [False] * len(posicoes))
            respostas = "".join(ab[p] for p in posicoes)
            resultado.append(QuestaoNaVersao(
                q.id, n, (), -1, q.tipo, tuple(q.itens[p].id for p in posicoes),
                respostas=respostas, tipos_linha=q.linhas(alternativas),
            ))
        else:
            resultado.append(QuestaoNaVersao(q.id, n, (), -1, ABERTA))
    return Versao(numero, tuple(resultado))


def gerar_versoes(
    questoes: Sequence[QuestaoBase],
    seed: bytes,
    quantidade: int,
    alternativas: int = 5,
    embaralhar_questoes: bool = True,
) -> list[Versao]:
    return [
        gerar_versao(questoes, seed, n, alternativas, embaralhar_questoes)
        for n in range(1, quantidade + 1)
    ]
