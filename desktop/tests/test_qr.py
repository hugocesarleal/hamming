# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
import pytest

from hamming.core.qr import (
    ChaveIncorreta,
    DadosFolha,
    FormatoInvalido,
    codificar,
    decodificar,
    derivar_chave,
    ler_prova_id,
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
    assert texto.startswith("Gerado por Hamming © Hugo Leal\nGP1.")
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
    # ~430 bytes cabem num QR versão 14 (nível M); continua legível com 36 mm.
    assert len(codificar(dados, chave, pid).encode()) < 480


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
