# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Ordem das questões de cada versão que evita espaços grandes em branco no caderno.

As questões sorteadas entram nas colunas na ordem do sorteio; quando a próxima não cabe no
espaço que resta na coluna, entra no lugar dela a primeira das seguintes que caiba. As alturas
vêm do próprio Typst (``medida`` em ``prova.typ``), numa compilação de um só caderno.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

import typst

from ..db import Prova
from .formulas import pasta_pacotes

ALTURA_PAGINA = 297.0
MARGEM_TOPO = 12.0  # MY em prova.typ
MARGEM_BAIXO = 16.0  # MB em prova.typ
ESPACO = 16 * 25.4 / 72  # espaço entre questões (above: 16pt)
LINHA = 7.5 + 0.4 * 25.4 / 72  # linha de resposta da questão aberta
FOLGA = 1.0  # margem de segurança da estimativa, em mm


@dataclass(frozen=True)
class Medida:
    altura: float  # questão inteira, sem as linhas de resposta que podem ir para a próxima coluna
    cabeca: float  # parte que não se divide entre colunas
    linhas: int = 0  # linhas de resposta (abertas) que podem seguir na próxima coluna

    @property
    def total(self) -> float:
        return self.altura + self.linhas * LINHA

    @property
    def divisivel(self) -> bool:
        return self.cabeca < self.total


class Colunas:
    """Simula o preenchimento das colunas do caderno (as duas da 1ª página são mais baixas)."""

    def __init__(self, topo: float):
        self.primeira = ALTURA_PAGINA - MARGEM_BAIXO - topo
        self.demais = ALTURA_PAGINA - MARGEM_BAIXO - MARGEM_TOPO
        self.coluna = 0
        self.usado = 0.0

    def capacidade(self, coluna: int | None = None) -> float:
        return self.primeira if (self.coluna if coluna is None else coluna) < 2 else self.demais

    def livre(self) -> float:
        espaco = ESPACO if self.usado > 0 else 0.0
        return self.capacidade() - self.usado - espaco - FOLGA

    def _transbordar(self, resto: float) -> None:
        """Começa na próxima coluna com ``resto`` mm de conteúdo."""
        self.coluna += 1
        while resto > self.capacidade():
            resto -= self.capacidade()
            self.coluna += 1
        self.usado = resto

    def colocar(self, m: Medida) -> None:
        livre = self.livre()
        if m.total <= livre:
            self.usado = self.capacidade() - livre - FOLGA + m.total
        elif m.divisivel and m.cabeca <= livre:
            self._transbordar(m.total - livre)
        else:
            self._transbordar(m.total)


def _preencher(abertas, fechadas, fixas, medidas, topo, maior: bool) -> tuple[list[int], tuple]:
    """Preenche as colunas; quando a próxima questão não cabe, usa outra que caiba: a primeira
    na ordem do sorteio ou, com ``maior``, a que mais ocupa o espaço livre."""
    colunas = Colunas(topo)
    for qid in abertas:
        colunas.colocar(medidas[qid])
    restantes = [qid for qid in fechadas if qid not in fixas]
    resultado = []
    for qid in fechadas:
        if qid not in fixas:
            livre = colunas.livre()
            cabem = [r for r in restantes if medidas[r].total <= livre]
            if not cabem:
                qid = restantes[0]
            elif maior and medidas[restantes[0]].total > livre:
                qid = max(cabem, key=lambda r: medidas[r].total)
            else:
                qid = cabem[0]
            restantes.remove(qid)
        colunas.colocar(medidas[qid])
        resultado.append(qid)
    return resultado, (colunas.coluna, colunas.usado)


def fim(abertas, fechadas, medidas, topo) -> tuple:
    """Onde termina o caderno nessa ordem: (coluna, mm usados na última coluna)."""
    colunas = Colunas(topo)
    for qid in [*abertas, *fechadas]:
        colunas.colocar(medidas[qid])
    return colunas.coluna, colunas.usado


def arrumar(abertas: list[int], fechadas: list[int], fixas: set[int], medidas: dict[int, Medida],
            topo: float) -> list[int]:
    """Nova ordem das questões ``fechadas`` (ids), mantendo as fixas na mesma posição.

    Das tentativas (ordem sorteada, primeira que cabe, maior que cabe), fica a que termina o
    caderno mais cedo; no empate, a mais próxima do sorteio.
    """
    candidatas = [(fim(abertas, fechadas, medidas, topo), 0, fechadas)]
    for k, maior in enumerate((False, True), start=1):
        ordem, final = _preencher(abertas, fechadas, fixas, medidas, topo, maior)
        candidatas.append((final, k, ordem))
    return min(candidatas, key=lambda c: (c[0][0], round(c[0][1]), c[1]))[2]


_cache: dict[str, tuple[dict[int, Medida], float]] = {}


def medir(prova: Prova, folha) -> tuple[dict[int, Medida], float]:
    """Medidas das questões de um caderno e a altura (mm) onde começam as colunas."""
    from .gerador import _dados_documento, _preparar  # gerador importa servicos, que importa este

    pasta = Path(tempfile.mkdtemp(prefix="hamming-"))
    try:
        dados = _dados_documento(prova, [folha], pasta, "cor", False)
        chave_dados = dict(dados, folhas=[{k: v for k, v in f.items() if k not in ("qr", "versao", "aluno")}
                                          for f in dados["folhas"]])
        chave = hashlib.sha256(json.dumps(chave_dados, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        if chave in _cache:
            return _cache[chave]
        _preparar("prova.typ", dados, pasta)
        compilador = typst.Compiler(str(pasta / "main.typ"), root=str(pasta), package_path=pasta_pacotes())
        lidas = json.loads(compilador.query("<medida>", field="value"))
        topo = float(json.loads(compilador.query("<topo-colunas>", field="value"))[0])
        medidas = {int(m["id"]): Medida(float(m["altura"]), float(m["cabeca"]), int(m["linhas"])) for m in lidas}
        if len(_cache) > 64:
            _cache.clear()
        _cache[chave] = (medidas, topo)
        return medidas, topo
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


def ordens_sem_vazios(prova: Prova, folhas: list, fixas: set[int]) -> dict[int, list[int]]:
    """Versão → nova ordem (ids das questões fechadas), só para as versões que mudam."""
    try:
        medidas, topo = medir(prova, folhas[0])
    except Exception:  # sem medidas, fica a ordem sorteada; o erro real aparece ao gerar o PDF
        return {}
    ordens = {}
    for f in folhas:
        fechadas = [qi.questao.id for qi in f.fechadas]
        if any(qid not in medidas for qid in fechadas):
            continue
        nova = arrumar([qi.questao.id for qi in f.abertas], fechadas, fixas, medidas, topo)
        if nova != fechadas:
            ordens[f.versao] = nova
    return ordens
