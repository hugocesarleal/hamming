# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
import pytest

from hamming.core.qr import (
    ChaveIncorreta,
    DadosFolha,
    FormatoInvalido,
    codificar,
    decodificar,
    derivar_chave,
    ler_prova_id,
    base44,
    compactar,
    de_base44,
    descompactar,
    novo_prova_id,
)


@pytest.fixture(scope="module")
def prova():
    pid = novo_prova_id()
    return pid, derivar_chave("minha senha", pid)


def test_ida_e_volta(prova):
    pid, chave = prova
    dados = DadosFolha(7, 5, "ABCDEX", (6, 5, 4, 3, 2, 1), nome="Ana", turma="2B", pesos=(1, 1, 2, 1, 1, 1))
    texto = codificar(dados, chave, pid)
    assert texto.startswith("Gerado por Hamming © Hugo Leal\nGP3.")
    assert ler_prova_id(texto) == pid
    assert decodificar(texto, chave) == dados


def test_folhas_iguais_geram_qr_diferentes(prova):
    pid, chave = prova
    dados = DadosFolha(1, 4, "ABCD", (1, 2, 3, 4))
    assert codificar(dados, chave, pid) != codificar(dados, chave, pid)


def test_gabarito_nao_aparece_em_claro(prova):
    pid, chave = prova
    dados = DadosFolha(1, 4, "ABCD", (1, 2, 3, 4), nome="Fulano")
    texto = codificar(dados, chave, pid)
    assert "ABCD" not in texto and "Fulano" not in texto


def test_senha_errada(prova):
    pid, chave = prova
    texto = codificar(DadosFolha(1, 4, "ABCD", (1, 2, 3, 4)), chave, pid)
    with pytest.raises(ChaveIncorreta):
        decodificar(texto, derivar_chave("outra senha", pid))


def test_qr_de_outra_coisa():
    with pytest.raises(FormatoInvalido):
        ler_prova_id("https://exemplo.com")


def test_tamanho_do_qr_com_50_questoes(prova):
    pid, chave = prova
    dados = DadosFolha(30, 5, "ABCDE" * 10, tuple(range(1, 51)), nome="Nome Bem Comprido da Silva Souza", turma="3º B")
    # GP2: 50 questões com nome: ~240 caracteres (hoje no GP1 seriam ~430 bytes).
    assert len(codificar(dados, chave, pid).encode()) < 260


def test_senha_vazia():
    with pytest.raises(ValueError):
        derivar_chave("   ", bytes(8))


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(versao=0, alternativas=4, gabarito="A", ordem_original=(1,)),
        dict(versao=1, alternativas=7, gabarito="A", ordem_original=(1,)),
        dict(versao=1, alternativas=4, gabarito="E", ordem_original=(1,)),
        dict(versao=1, alternativas=4, gabarito="AB", ordem_original=(1, 1)),
        dict(versao=1, alternativas=4, gabarito="AB", ordem_original=(1, 2), pesos=(1,)),
        dict(versao=1, alternativas=4, gabarito="AB", ordem_original=(1, 2), pesos=(1, 0)),
    ],
)
def test_dados_invalidos(kwargs):
    with pytest.raises(ValueError):
        DadosFolha(**kwargs)


def test_sugerir_senha():
    from hamming.core.qr import ALFABETO_SUGESTAO, sugerir_senha

    s = sugerir_senha()
    grupos = s.split("-")
    assert len(grupos) == 3 and all(len(g) == 4 for g in grupos)
    assert set(s.replace("-", "")) <= set(ALFABETO_SUGESTAO)
    assert sugerir_senha() != s


def test_formatar_chave():
    from hamming.core.qr import formatar_chave, sugerir_senha

    assert formatar_chave("k7qm 2xpa-9trd") == "K7QM-2XPA-9TRD"
    assert formatar_chave("K7QM2XPA9TRD") == "K7QM-2XPA-9TRD"
    s = sugerir_senha()
    assert formatar_chave(s) == s
    for ruim in ("K7QM-2XPA-9TR", "K7QM-2XPA-9TRDX", "K7QM-2XPA-9TR0", "K7QM-2XPA-9TRI", ""):
        with pytest.raises(ValueError):
            formatar_chave(ruim)


def test_base44_ida_e_volta():
    import random

    r = random.Random(5)
    for n in range(0, 40):
        dados = bytes(r.randrange(256) for _ in range(n))
        texto = base44(dados)
        assert " " not in texto and len(texto) == n // 2 * 3 + n % 2 * 2
        assert de_base44(texto) == dados
    assert base44(b"\xff\xff") == "J%X" and base44(b"\x00\x01\xff") == "100Z5"


def test_compacto_ida_e_volta_aleatorio():
    import random

    r = random.Random(11)
    for _ in range(300):
        abertas = tuple(r.choice([1, 2, 0.5, 1.25, 3.333]) for _ in range(r.randint(1, 4))) if r.random() < .3 else None
        a = r.randint(2, 6)
        linhas, tipos, gab = [], "", ""
        for _ in range(r.randint(1, 60)):
            tipo = r.choice("LLLLV" + "".join(str(n) for n in range(2, a + 1)))
            u = int(tipo) if tipo.isdigit() and r.random() < .5 else 1
            for _ in range(u):
                bolhas = a if tipo == "L" else 2 if tipo == "V" else int(tipo)
                tipos += tipo
                gab += r.choice("ABCDEF"[:bolhas] + "X")
            linhas.append(u)
        na = len(abertas or ())
        ordem = list(range(na + 1, na + len(linhas) + 1))
        r.shuffle(ordem)
        varios = any(u > 1 for u in linhas)
        dados = DadosFolha(
            versao=r.randint(1, 500), alternativas=a, gabarito=gab, ordem_original=tuple(ordem),
            nota_maxima=r.choice([10, 100, 8.5, 7.25]),
            pesos=tuple(r.choice([1, 2, 1.5, 0.1, 12.125]) for _ in linhas) if r.random() < .4 else None,
            nome=r.choice([None, "", "Ana", "João Pedro de Albuquerque Sant'Anna 🎓"]),
            turma=r.choice([None, "3º B — Noite"]),
            tipos_linha=tipos if tipos.strip("L") or r.random() < .2 else None,
            linhas_por_questao=tuple(linhas) if varios else None,
            abertas=abertas,
        )
        assert descompactar(compactar(dados)) == dados


@pytest.mark.parametrize("corpo", [b"", b"\x01", b"\xff" * 8])
def test_compacto_invalido(corpo):
    with pytest.raises(FormatoInvalido):
        descompactar(corpo)


def test_ainda_le_o_formato_gp1(prova):
    pid, chave = prova
    dados = DadosFolha(2, 4, "ABCD", (4, 3, 2, 1), nome="Ana")
    texto = codificar(dados, chave, pid, formato="GP1")
    assert texto.split("\n")[1].startswith("GP1.")
    assert ler_prova_id(texto) == pid and decodificar(texto, chave) == dados


def test_decimais_ficam_com_3_casas(prova):
    pid, chave = prova
    dados = DadosFolha(1, 4, "AB", (1, 2), nota_maxima=10, pesos=(1 / 3, 2.5))
    lido = decodificar(codificar(dados, chave, pid), chave)
    assert lido.pesos == (0.333, 2.5)
