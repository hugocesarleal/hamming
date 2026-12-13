# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Gera os vetores de teste de spec/vetores/ a partir da implementação Python.

Uso (dentro de desktop/):  python tests/gerar_vetores.py

Os vetores são o contrato com o app Android. Só regenere depois de mudar a spec de
propósito; ``test_vetores.py`` falha se o código divergir dos arquivos salvos.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from hamming.core import layout as L  # noqa: E402
from hamming.core.correcao import corrigir  # noqa: E402
from hamming.core.marca import ATRIBUICAO  # noqa: E402
from hamming.core.qr import DadosFolha, base44, codificar, compactar, derivar_chave  # noqa: E402

PASTA_VETORES = RAIZ.parent / "spec" / "vetores"


def vetores_chave() -> list[dict]:
    casos = [
        ("segredo", "0001020304050607"),
        ("  Prova 1º bimestre\n", "a1b2c3d4e5f60718"),  # trim
        ("café", "ffeeddccbbaa9988"),  # NFC (é composto)
        ("café", "ffeeddccbbaa9988"),  # NFD → mesma chave do caso anterior
        ("🔑 senha longa com ç e ã", "1122334455667788"),
    ]
    return [
        {"senha": senha, "prova_id": pid, "chave": derivar_chave(senha, bytes.fromhex(pid)).hex()}
        for senha, pid in casos
    ]


def _folhas() -> list[tuple[str, DadosFolha]]:
    return [
        ("minima", DadosFolha(1, 2, "B", (1,))),
        (
            "nominal",
            DadosFolha(3, 4, "BDACA", (2, 5, 1, 4, 3), nome="Maria Souza", turma="1º A"),
        ),
        (
            "pesos_e_anulada",
            DadosFolha(
                12, 5, "EAXCB", (5, 4, 3, 2, 1), nota_maxima=8.5, pesos=(1, 2, 1.5, 1, 0.5)
            ),
        ),
        (
            "grande",
            DadosFolha(
                30,
                5,
                ("ABCDE" * 10),
                tuple(range(50, 0, -1)),
                nome="João Pedro de Albuquerque Sant'Anna",
                turma="3º Ano B — Noite",
            ),
        ),
        (
            # 2 abertas (1 e 2) + múltipla, V/F, associação (3 itens × 4) e ordenação (3)
            "tipos",
            DadosFolha(
                2, 4, "CBBADCAB", (5, 3, 4, 6), pesos=(1, 1, 3, 2),
                tipos_linha="LV444333", linhas_por_questao=(1, 1, 3, 3), abertas=(2, 1.5),
            ),
        ),
    ]


def vetores_qr() -> dict:
    senha = "Avaliação 1"
    prova_id = bytes.fromhex("5a17c0ffee000042")
    chave = derivar_chave(senha, prova_id)
    import base64
    import json as _json

    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    def gp2(corpo: bytes, nonce: bytes, aad: bytes) -> str:
        """Texto GP2 com um corpo qualquer (para os casos inválidos)."""
        return autoria + "\nGP2." + base44(prova_id + nonce + AESGCM(chave).encrypt(nonce, corpo, aad))

    autoria = ATRIBUICAO
    validos = []
    for n, (nome, dados) in enumerate(_folhas()):
        nonce = bytes([n] * 12)
        validos.append({
            "caso": nome, "formato": "GP3", "layout": 3, "nonce": nonce.hex(), "corpo": compactar(dados).hex(),
            "texto": codificar(dados, chave, prova_id, nonce), "dados": dados.para_json(),
        })
    # Provas impressas antes do GP2 continuam valendo.
    for n, (nome, dados) in enumerate(_folhas()):
        nonce = bytes([0x40 + n] * 12)
        validos.append({
            "caso": f"gp1_{nome}", "formato": "GP1", "layout": 2, "nonce": nonce.hex(),
            "texto": codificar(dados, chave, prova_id, nonce, formato="GP1"), "dados": dados.para_json(),
        })
    # Provas impressas no layout 2 (GP2): mesmo corpo do GP3, outro nome no prefixo e no AAD.
    for n, (nome, dados) in enumerate(_folhas()):
        nonce = bytes([0x80 + n] * 12)
        validos.append({
            "caso": f"gp2_{nome}", "formato": "GP2", "layout": 2, "nonce": nonce.hex(), "corpo": compactar(dados).hex(),
            "texto": codificar(dados, chave, prova_id, nonce, formato="GP2"), "dados": dados.para_json(),
        })

    base = validos[1]["texto"]
    _, carga = base.split("\n")
    meio = len(carga) // 2
    adulterado = carga[:meio] + ("A" if carga[meio] != "A" else "B") + carga[meio + 1:]
    corpo = compactar(_folhas()[1][1])
    n9 = bytes([9] * 12)
    pirata = gp2(corpo, n9, b"GP2" + prova_id + "Gerado por Outro © Fulano".encode("utf-8"))
    aad_gp1 = gp2(corpo, n9, b"GP1" + prova_id + ATRIBUICAO.encode("utf-8"))
    # Corpo cifrado com o AAD do GP2, mas com o prefixo GP3 (trocar o prefixo não engana a leitura).
    aad_gp2 = autoria + "\nGP3." + base44(prova_id + n9 + AESGCM(chave).encrypt(n9, corpo, b"GP2" + prova_id + ATRIBUICAO.encode("utf-8")))
    sobra = gp2(corpo + b"\x00", n9, b"GP2" + prova_id + ATRIBUICAO.encode("utf-8"))
    cortado = gp2(corpo[:3], n9, b"GP2" + prova_id + ATRIBUICAO.encode("utf-8"))
    gp1 = validos[len(_folhas()) + 1]["texto"].split("\n")[1]
    gp1_adulterado = gp1[:40] + ("A" if gp1[40] != "A" else "B") + gp1[41:]
    # GP1 cifrado com o AAD de outro autor (gerador pirata do formato antigo).
    claro = _json.dumps(validos[1]["dados"], ensure_ascii=False, separators=(",", ":")).encode()
    cifrado = AESGCM(chave).encrypt(n9, claro, b"GP1" + prova_id + "Gerado por Outro © Fulano".encode("utf-8"))
    pirata_gp1 = autoria + "\nGP1." + base64.urlsafe_b64encode(prova_id + n9 + cifrado).rstrip(b"=").decode()

    variantes = [
        {"caso": "crlf", "texto": base.replace("\n", "\r\n"), "igual_a": "nominal"},
        {"caso": "utf8_lido_como_latin1", "texto": base.replace("©", "Â©"), "igual_a": "nominal"},
    ]
    invalidos = [
        {"caso": "senha_errada", "texto": base, "senha": "avaliação 1", "erro": "chave_incorreta"},
        {"caso": "adulterado", "texto": autoria + "\n" + adulterado, "senha": senha, "erro": "chave_incorreta"},
        {"caso": "autoria_no_aad_trocada", "texto": pirata, "senha": senha, "erro": "chave_incorreta"},
        {"caso": "aad_do_gp1_num_gp2", "texto": aad_gp1, "senha": senha, "erro": "chave_incorreta"},
        {"caso": "aad_do_gp2_num_gp3", "texto": aad_gp2, "senha": senha, "erro": "chave_incorreta"},
        {"caso": "gp1_adulterado", "texto": autoria + "\n" + gp1_adulterado, "senha": senha, "erro": "chave_incorreta"},
        {"caso": "gp1_autoria_no_aad_trocada", "texto": pirata_gp1, "senha": senha, "erro": "chave_incorreta"},
        {"caso": "sem_autoria", "texto": carga, "senha": senha, "erro": "formato_invalido"},
        {"caso": "autoria_trocada", "texto": "Gerado por Outro © Fulano\n" + carga, "senha": senha, "erro": "formato_invalido"},
        {"caso": "sem_prefixo", "texto": autoria + "\n" + carga[4:], "senha": senha, "erro": "formato_invalido"},
        {"caso": "outro_prefixo", "texto": autoria + "\nGP9." + carga[4:], "senha": senha, "erro": "formato_invalido"},
        {"caso": "curto", "texto": autoria + "\nGP2.000", "senha": senha, "erro": "formato_invalido"},
        {"caso": "base44_minuscula", "texto": autoria + "\n" + carga[:10] + "a" + carga[11:], "senha": senha, "erro": "formato_invalido"},
        {"caso": "base44_tamanho", "texto": autoria + "\n" + carga + "0", "senha": senha, "erro": "formato_invalido"},
        {"caso": "base44_estouro", "texto": autoria + "\n" + carga + ":::", "senha": senha, "erro": "formato_invalido"},
        {"caso": "corpo_com_sobra", "texto": sobra, "senha": senha, "erro": "formato_invalido"},
        {"caso": "corpo_cortado", "texto": cortado, "senha": senha, "erro": "formato_invalido"},
    ]
    return {
        "autoria": ATRIBUICAO,
        "senha": senha,
        "prova_id": prova_id.hex(),
        "chave": chave.hex(),
        "validos": validos,
        "variantes": variantes,
        "invalidos": invalidos,
    }


def vetores_layout() -> dict:
    validos = [(1, 5), (2, 5), (3, 5), (4, 6), (10, 5), (16, 5), (20, 5), (26, 5), (28, 6), (30, 4), (90, 5),
               (90, 3), (90, 2), (60, 6), (8, 2)]
    invalidos = [(0, 5), (10, 1), (10, 7), (91, 5), (61, 6), (91, 2), (91, 3)]
    return {
        "versao": L.VERSAO_LAYOUT,
        "largura": L.QUADRO_LARGURA,
        "deslocamento_pagina": list(L.DESLOCAMENTO_PAGINA),
        "marcador_lado": L.MARCADOR_LADO,
        "diametro_bolha": L.DIAMETRO,
        "qr": {"x": L.QR_X, "lado_minimo": L.QR_LADO, "lado_maximo": L.QR_MAX},
        "capacidade": {str(a): L.capacidade(a) for a in range(2, 7)},
        "validos": [L.layout(q, a).para_json() for q, a in validos],
        "invalidos": [{"questoes": q, "alternativas": a} for q, a in invalidos],
    }


def vetores_correcao() -> list[dict]:
    casos = [
        ("tudo_certo", DadosFolha(1, 4, "ABCD", (1, 2, 3, 4)), "ABCD", []),
        ("branco_multipla_errada", DadosFolha(1, 4, "ABCD", (1, 2, 3, 4)), "A-*C", []),
        ("anulada_no_gabarito", DadosFolha(1, 5, "AXCDE", (1, 2, 3, 4, 5)), "AB-DA", []),
        (
            "anulada_depois",
            DadosFolha(2, 5, "EDCBA", (3, 1, 5, 2, 4)),
            "EDBBA",
            [5],  # questão original 5 está na posição 3
        ),
        (
            "pesos",
            DadosFolha(1, 5, "EAXCB", (5, 4, 3, 2, 1), nota_maxima=8.5, pesos=(1, 2, 1.5, 1, 0.5)),
            "EB*CA",
            [],
        ),
        ("zero", DadosFolha(1, 3, "AAA", (1, 2, 3)), "---", []),
    ]
    tipos = DadosFolha(
        2, 4, "CBBADCAB", (5, 3, 4, 6), pesos=(1, 1, 3, 2),
        tipos_linha="LV444333", linhas_por_questao=(1, 1, 3, 3), abertas=(2, 1.5),
    )
    casos += [
        # associação 2 de 3 linhas, ordenação 1 de 3; abertas ainda sem nota
        ("tipos_parcial", tipos, "CABDDCBA", [], None),
        # mesmas respostas com as abertas lançadas (frações de 0 a 1)
        ("tipos_abertas_lancadas", tipos, "CABDDCBA", [], [1, 0.5]),
        # anular a associação (questão original 4) anula as 3 linhas dela
        ("tipos_anulada_grupo", tipos, "C*---CAB", [4], [0, 0]),
    ]
    saida = []
    for nome, dados, respostas, anuladas, *extra in casos:
        notas = extra[0] if extra else None
        r = corrigir(dados, respostas, anuladas, notas)
        saida.append(
            {
                "caso": nome,
                "dados": dados.para_json(),
                "respostas": respostas,
                "anuladas_originais": anuladas,
                "notas_abertas": notas,
                "esperado": {
                    "pontos_questoes": list(r.pontos_questoes),
                    "abertas_pendentes": r.abertas_pendentes,
                    "situacoes": [s.value for s in r.situacoes],
                    "acertos": r.acertos,
                    "pontos": r.pontos,
                    "total": r.total,
                    "nota": r.nota,
                },
            }
        )
    return saida


def todos() -> dict[str, object]:
    return {
        "chave.json": vetores_chave(),
        "qr.json": vetores_qr(),
        "layout.json": vetores_layout(),
        "correcao.json": vetores_correcao(),
    }


def serializar(conteudo: object) -> str:
    return json.dumps(conteudo, ensure_ascii=False, indent=2) + "\n"


def main() -> None:
    PASTA_VETORES.mkdir(parents=True, exist_ok=True)
    for nome, conteudo in todos().items():
        (PASTA_VETORES / nome).write_text(serializar(conteudo), encoding="utf-8", newline="\n")
        print(f"escrito {PASTA_VETORES / nome}")


if __name__ == "__main__":
    main()
