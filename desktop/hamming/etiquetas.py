# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Etiquetas de questões e provas: cor de cada uma, e renomear, juntar e apagar em todo lugar."""

from __future__ import annotations

import random
import re

from sqlmodel import Session, select

from .busca import etiquetas, juntar_etiquetas, normalizar, todas_as_etiquetas
from .db import EtiquetaCor, Prova, Questao

#: Cores sorteadas para etiquetas novas (legíveis sobre o papel creme, distintas entre si).
PALETA = (
    "#C0392B", "#D35400", "#B7950B", "#2E7D32", "#138D75",
    "#1F5FAD", "#5B4BB7", "#8E44AD", "#C2185B", "#6D4C41",
)
COR_PADRAO = "#6B6B6B"
_HEX = re.compile(r"#[0-9A-Fa-f]{6}")


def cor_valida(cor: str | None) -> str | None:
    return cor.upper() if cor and _HEX.fullmatch(cor) else None


def todas(sessao: Session) -> list[str]:
    """Todas as etiquetas em uso, em questões e provas, em ordem alfabética."""
    return todas_as_etiquetas(*sessao.exec(select(Questao.tags)).all(), *sessao.exec(select(Prova.tags)).all())


def cores(sessao: Session) -> dict[str, str]:
    return {e.chave: e.cor for e in sessao.exec(select(EtiquetaCor)).all()}


def garantir_cores(sessao: Session, preferidas: dict[str, str] | None = None) -> dict[str, str]:
    """Dá uma cor a cada etiqueta em uso que ainda não tem (a escolhida no formulário ou uma
    sorteada, de preferência ainda não usada). Devolve o mapa chave → cor."""
    atuais = cores(sessao)
    escolhidas = {normalizar(k): cor_valida(v) for k, v in (preferidas or {}).items()}
    novas = False
    for nome in todas(sessao):
        chave = normalizar(nome)
        if chave in atuais:
            continue
        livres = [c for c in PALETA if c not in atuais.values()] or list(PALETA)
        cor = escolhidas.get(chave) or random.choice(livres)
        sessao.add(EtiquetaCor(chave=chave, cor=cor))
        atuais[chave] = cor
        novas = True
    if novas:
        sessao.commit()
    return atuais


def definir_cor(sessao: Session, nome: str, cor: str) -> None:
    cor = cor_valida(cor)
    if not cor:
        raise ValueError("Cor inválida.")
    item = sessao.get(EtiquetaCor, normalizar(nome)) or EtiquetaCor(chave=normalizar(nome), cor=cor)
    item.cor = cor
    sessao.add(item)
    sessao.commit()


def uso(sessao: Session) -> dict[str, tuple[int, int]]:
    """Quantas questões e quantas provas usam cada etiqueta (chave normalizada)."""
    contagem: dict[str, list[int]] = {}
    for i, modelo in enumerate((Questao, Prova)):
        for tags in sessao.exec(select(modelo.tags)).all():
            for t in etiquetas(tags):
                contagem.setdefault(normalizar(t), [0, 0])[i] += 1
    return {k: (q, p) for k, (q, p) in contagem.items()}


def _trocar(sessao: Session, troca) -> int:
    """Aplica troca(lista de etiquetas) → nova lista em todas as questões e provas."""
    mudadas = 0
    for modelo in (Questao, Prova):
        for obj in sessao.exec(select(modelo)).all():
            antes = etiquetas(obj.tags)
            depois = juntar_etiquetas(", ".join(troca(antes)))
            if depois != juntar_etiquetas(obj.tags):
                obj.tags = depois
                sessao.add(obj)
                mudadas += 1
    return mudadas


def renomear(sessao: Session, de: str, para: str) -> int:
    """Troca o nome da etiqueta em todo lugar. Se o novo nome já existe, as duas se juntam
    (e fica a cor da que já existia). Devolve quantas questões e provas mudaram."""
    para = " ".join(para.split()).replace(",", " ").strip()
    if not para:
        raise ValueError("Escreva o novo nome da etiqueta.")
    alvo = normalizar(de)
    mudadas = _trocar(sessao, lambda lista: [para if normalizar(t) == alvo else t for t in lista])
    cor_antiga = sessao.get(EtiquetaCor, alvo)
    if normalizar(para) != alvo and cor_antiga is not None:
        if sessao.get(EtiquetaCor, normalizar(para)) is None:
            sessao.add(EtiquetaCor(chave=normalizar(para), cor=cor_antiga.cor))
        sessao.delete(cor_antiga)
    sessao.commit()
    return mudadas


def apagar(sessao: Session, nome: str) -> int:
    """Tira a etiqueta de todas as questões e provas (elas continuam existindo)."""
    alvo = normalizar(nome)
    mudadas = _trocar(sessao, lambda lista: [t for t in lista if normalizar(t) != alvo])
    cor = sessao.get(EtiquetaCor, alvo)
    if cor is not None:
        sessao.delete(cor)
    sessao.commit()
    return mudadas
