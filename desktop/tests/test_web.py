# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Fluxo completo pela interface web: turma → questões → prova → PDFs."""

import io
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlmodel import Session, select

from hamming.db import Aluno, Prova, ProvaQuestao, Questao
from hamming.web.app import criar_app


@pytest.fixture
def cliente(engine, tmp_path, monkeypatch):
    monkeypatch.setenv("HAMMING_DADOS", str(tmp_path / "dados"))
    return TestClient(criar_app(engine))


def _questao(cliente, enunciado, correta=1, n=4, **extra):
    dados = {"enunciado": enunciado, "correta": str(correta), "embaralhar": "on"}
    for i in range(n):
        dados[f"alt_{i}"] = f"{enunciado} / alternativa {i}"
    dados.update(extra)
    return cliente.post("/questoes/nova", data=dados, follow_redirects=False)


def test_paginas_abrem(cliente):
    for url in ["/", "/turmas", "/questoes", "/questoes/nova", "/provas", "/provas/nova"]:
        r = cliente.get(url)
        assert r.status_code == 200, url
        assert "© 2026 Hugo Leal" in r.text
        assert "Gerado por" not in r.text  # o "Gerado por Hamming" é só da prova impressa


def test_turma_com_lista_colada(cliente, engine):
    r = cliente.post("/turmas", data={"nome": "1º A"}, follow_redirects=False)
    assert r.status_code == 303
    url = r.headers["location"].split("?")[0]
    cliente.post(f"{url}/alunos", data={"alunos": "3 - Carla Dias\nAna Souza\n\n1 - Bruno Lima"})
    with Session(engine) as s:
        alunos = {a.nome: a.numero for a in s.exec(select(Aluno)).all()}
    assert alunos == {"Carla Dias": 3, "Ana Souza": 4, "Bruno Lima": 1}
    assert "Carla Dias" in cliente.get(url).text


def test_questao_validacoes(cliente):
    r = cliente.post("/questoes/nova", data={"enunciado": "Sem alternativas"})
    assert "ao menos 2 alternativas" in r.text
    r = cliente.post("/questoes/nova", data={"enunciado": "X", "alt_0": "a", "alt_1": "b"})
    assert "Marque a alternativa correta" in r.text
    r = _questao(cliente, "Fórmula $x^2", markup="on")
    assert "Erro na formatação Typst" in r.text


def test_questao_com_imagem(cliente, engine):
    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), "red").save(buffer, format="PNG")
    r = cliente.post(
        "/questoes/nova",
        data={"enunciado": "Veja a figura", "alt_0": "a", "alt_1": "b", "correta": "0"},
        files={"imagem": ("figura.png", buffer.getvalue(), "image/png")},
        follow_redirects=False,
    )
    assert r.status_code == 303
    with Session(engine) as s:
        q = s.exec(select(Questao)).one()
    assert q.imagem and q.imagem.endswith(".png")
    assert cliente.get(f"/imagens/{q.imagem}").status_code == 200
    assert cliente.get("/imagens/..%2Fhamming.db").status_code == 404


def test_fluxo_completo_ate_o_pdf(cliente, engine):
    turma_url = cliente.post("/turmas", data={"nome": "2º B"}, follow_redirects=False).headers["location"].split("?")[0]
    cliente.post(f"{turma_url}/alunos", data={"alunos": "Ana\nBruno"})
    for k in range(5):
        assert _questao(cliente, f"Questão {k}", correta=k % 4).status_code == 303
    with Session(engine) as s:
        ids = [q.id for q in s.exec(select(Questao)).all()]
    tid = turma_url.rsplit("/", 1)[1]
    form = {"titulo": "Prova 1", "chave": "ABCD-EFGH-JKMN", "turma_id": tid, "nota_maxima": "10",
            "versoes": "1", "embaralhar_questoes": "on", "data": "2027-03-15"}
    for pos, qid in enumerate(reversed(ids), start=1):
        form[f"q_{qid}"] = "on"
        form[f"pos_{qid}"] = str(pos)
        form[f"peso_{qid}"] = "2" if pos == 1 else "1"
    r = cliente.post("/provas/nova", data=form, follow_redirects=False)
    assert r.status_code == 303, r.text
    url = r.headers["location"].split("?")[0]
    pagina = cliente.get(url).text
    assert "ABCD-EFGH-JKMN" in pagina and "Preto e branco" in pagina

    with Session(engine) as s:
        prova = s.exec(select(Prova)).one()
        ordem = [pq.questao_id for pq in s.exec(select(ProvaQuestao).order_by(ProvaQuestao.ordem)).all()]
    assert ordem == list(reversed(ids))
    assert prova.alternativas == 4

    pdf = cliente.get(f"{url}/pdf", params={"modo": "pb", "frente_verso": 1})
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert "-pb.pdf" in pdf.headers["content-disposition"]
    # a escolha fica como padrão da próxima vez
    assert 'value="pb" checked' in cliente.get(url).text

    prof = cliente.get(f"{url}/professor.pdf")
    assert prof.status_code == 200 and prof.content.startswith(b"%PDF")


def test_prova_sem_questoes_mostra_erro(cliente):
    r = cliente.post("/provas/nova", data={"titulo": "Vazia", "chave": "K7QM-2XPA-9TRD", "versoes": "3"})
    assert "Selecione ao menos uma questão" in r.text


def test_questao_em_prova_nao_pode_ser_excluida(cliente, engine):
    _questao(cliente, "Usada")
    with Session(engine) as s:
        qid = s.exec(select(Questao)).one().id
    cliente.post("/provas/nova", data={"titulo": "P", "chave": "K7QM-2XPA-9TRD", "versoes": "1", f"q_{qid}": "on"})
    r = cliente.post(f"/questoes/{qid}/excluir", follow_redirects=False)
    assert "erro=" in r.headers["location"]


def _ids(engine):
    with Session(engine) as s:
        return {q.tipo: q.id for q in s.exec(select(Questao)).all()}


def test_tipos_de_questao_pela_web(cliente, engine):
    ok = {"follow_redirects": False}
    assert cliente.post("/questoes/nova", data={"tipo": "vf", "enunciado": "A Terra é redonda.", "vf": "V"}, **ok).status_code == 303
    assert cliente.post("/questoes/nova", data={
        "tipo": "associacao", "enunciado": "Capitais", "embaralhar": "on",
        "item_0": "Lima", "par_0": "2", "item_1": "Quito", "par_1": "4",
        "opcao_0": "Chile", "opcao_1": "Peru", "opcao_3": "Equador",  # opção 3 em branco
    }, **ok).status_code == 303
    assert cliente.post("/questoes/nova", data={
        "tipo": "ordenacao", "enunciado": "Ordene", "embaralhar": "on",
        "passo_0": "Ler", "passo_1": "Pensar", "passo_2": "Escrever",
    }, **ok).status_code == 303
    assert cliente.post("/questoes/nova", data={"tipo": "aberta", "enunciado": "Explique.", "linhas_resposta": "6"}, **ok).status_code == 303
    ids = _ids(engine)
    with Session(engine) as s:
        assert s.get(Questao, ids["aberta"]).linhas_resposta == 6
    # o editor devolve o que foi salvo
    r = cliente.get(f"/questoes/{ids['associacao']}")
    assert 'value="Equador"' in r.text and 'value="Lima"' in r.text
    lista = cliente.get("/questoes").text
    assert "Associação de colunas" in lista and "2 itens × 3 opções" in lista

    dados = {"titulo": "Mista", "chave": "K7QM-2XPA-9TRD", "versoes": "2", "destino": "avulsas"}
    dados.update({f"q_{i}": "on" for i in ids.values()})
    r = cliente.post("/provas/nova", data=dados, follow_redirects=False)
    assert r.status_code == 303, r.text
    url = r.headers["location"].split("?")[0]
    pagina = cliente.get(url).text
    assert "Aberta" in pagina and "Ordenação" in pagina
    assert cliente.get(f"{url}/pdf").status_code == 200
    assert cliente.get(f"{url}/professor.pdf").status_code == 200


def test_tipos_de_questao_validacoes(cliente):
    r = cliente.post("/questoes/nova", data={"tipo": "vf", "enunciado": "X"})
    assert "verdadeira ou falsa" in r.text
    r = cliente.post("/questoes/nova", data={"tipo": "associacao", "enunciado": "X", "item_0": "a", "item_1": "b", "opcao_0": "1"})
    assert "ao menos tantas opções" in r.text
    r = cliente.post("/questoes/nova", data={"tipo": "associacao", "enunciado": "X", "item_0": "a", "par_0": "1",
                                             "item_1": "b", "par_1": "3", "opcao_0": "1", "opcao_1": "2"})
    assert "Selecione o par de “b”" in r.text
    r = cliente.post("/questoes/nova", data={"tipo": "ordenacao", "enunciado": "X", "passo_0": "só um"})
    assert "ao menos 2 itens" in r.text


def test_prova_so_com_abertas_e_recusada(cliente, engine):
    cliente.post("/questoes/nova", data={"tipo": "aberta", "enunciado": "Explique."})
    qid = _ids(engine)["aberta"]
    r = cliente.post("/provas/nova", data={"titulo": "P", "chave": "K7QM-2XPA-9TRD", "versoes": "1", "destino": "avulsas", f"q_{qid}": "on"})
    assert "ao menos uma questão objetiva" in r.text


def test_chave_fora_do_formato_e_recusada(cliente, sessao):
    from conftest import criar_questao

    q = criar_questao(sessao, "Q", n=4, correta=0)
    r = cliente.post("/provas/nova", data={"titulo": "P", "chave": "minha senha", "versoes": "1",
                                           "destino": "avulsas", f"q_{q.id}": "on"})
    assert "12 letras e números" in r.text
    r = cliente.post("/provas/nova", data={"titulo": "P", "chave": "k7qm 2xpa 9trd", "versoes": "1",
                                           "destino": "avulsas", f"q_{q.id}": "on"}, follow_redirects=False)
    assert r.status_code in (302, 303)


def test_formula_previa_e_validacao(cliente, engine):
    r = cliente.post("/formula", json={"latex": r"\frac{1}{2} + \sqrt{x}"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg+xml")
    assert b"<svg" in r.content
    r = cliente.post("/formula", json={"latex": r"\naoexiste{x}"})
    assert r.status_code == 422 and "naoexiste" in r.text

    r = _questao(cliente, r"Quanto vale \(\frac{1}{2} + \naoexiste\)?")
    assert "Não consegui ler a fórmula" in r.text
    r = _questao(cliente, r"Fórmula aberta \(x^2 sem fechar")
    assert "sem o fechamento" in r.text
    r = _questao(cliente, r"Chave sem par \(\frac{1}{2\)")
    assert "chave { sem par }" in r.text

    r = _questao(cliente, r"Área: \(A = \pi r^2\). Custa R$ 10.", alt_0=r"\(2\pi r\)")
    assert r.status_code == 303
    with Session(engine) as s:
        q = s.exec(select(Questao).where(Questao.enunciado.startswith("Área"))).one()
    assert r"\(A = \pi r^2\)" in q.enunciado
    assert "fórmulas" in cliente.get("/questoes").text


def test_saude_e_encerrar(cliente):
    """O iniciador usa /saude para não abrir dois Hamming; /encerrar fecha o servidor."""
    assert cliente.get("/saude").json()["app"] == "hamming"
    assert "Encerrar o Hamming" in cliente.get("/").text
    chamado = []
    cliente.app.state.encerrar = lambda: chamado.append(True)
    r = cliente.post("/encerrar")
    assert r.status_code == 200 and "foi encerrado" in r.text and chamado == [True]


def _prova(cliente, qids, **extra):
    form = {"titulo": "Prova", "chave": "ABCD-EFGH-JKMN", "destino": "avulsas", "versoes": "2", "nota_maxima": "10"}
    for pos, qid in enumerate(qids, start=1):
        form[f"q_{qid}"] = "on"
        form[f"pos_{qid}"] = str(pos)
    form.update(extra)
    return cliente.post("/provas/nova", data=form, follow_redirects=False)


def test_etiquetas_em_provas_e_questoes(cliente, engine):
    _questao(cliente, "Porta NAND", tags="Sistemas digitais, bimestre 1")
    _questao(cliente, "Laço while", tags="algoritmos")
    with Session(engine) as s:
        nand, laco = [q.id for q in s.exec(select(Questao).order_by(Questao.id)).all()]
    assert _prova(cliente, [nand], titulo="P1 digitais", tags="sistemas digitais,  revisão ,").status_code == 303
    assert _prova(cliente, [laco], titulo="P2 algoritmos", tags="algoritmos").status_code == 303
    with Session(engine) as s:
        assert s.exec(select(Prova).where(Prova.titulo == "P1 digitais")).one().tags == "sistemas digitais, revisão"

    # filtro da lista de provas: sem diferença de maiúsculas e acentos
    lista = cliente.get("/provas", params={"tag": "Sistemas Digitais"}).text
    assert "P1 digitais" in lista and "P2 algoritmos" not in lista
    assert "P1 digitais" in cliente.get("/provas", params={"busca": "revisao"}).text
    assert "P1 digitais" in cliente.get("/busca", params={"q": "revisao"}).text
    # filtro do banco de questões
    banco = cliente.get("/questoes", params={"tag": "sistemas digitais"}).text
    assert "Porta NAND" in banco and "Laço while" not in banco
    # os formulários sugerem as etiquetas já usadas, de questões e de provas
    for url in ["/questoes/nova", "/provas/nova"]:
        pagina = cliente.get(url).text
        for t in ["algoritmos", "bimestre 1", "revisão", "Sistemas digitais"]:
            assert f'data-etiqueta="{t}"' in pagina, (url, t)


def test_nova_questao_dentro_da_prova(cliente, engine):
    # o formulário abre sem a barra do site e já com as etiquetas da prova
    form = cliente.get("/questoes/nova", params={"embutida": "1", "tags": "sistemas digitais, ,bimestre 1"}).text
    assert 'class="barra"' not in form and "Salvar e adicionar à prova" in form
    assert 'value="sistemas digitais, bimestre 1"' in form
    assert 'action="/questoes/nova?embutida=1"' in form
    # erro de validação continua dentro da janela
    r = cliente.post("/questoes/nova?embutida=1", data={"enunciado": "", "correta": "0", "alt_0": "a", "alt_1": "b"})
    assert r.status_code == 200 and 'class="barra"' not in r.text and "Informe o enunciado" in r.text
    # ao salvar, a página avisa a prova em vez de ir para o banco
    r = cliente.post("/questoes/nova?embutida=1", data={"enunciado": "Quantos estados tem um flip-flop?",
                     "correta": "1", "alt_0": "1", "alt_1": "2", "alt_2": "3", "tags": "sistemas digitais"})
    assert r.status_code == 200
    with Session(engine) as s:
        q = s.exec(select(Questao).where(Questao.enunciado.startswith("Quantos estados"))).one()
    assert f"hamming: 'questao', id: {q.id}" in r.text
    # e a prova busca o item para pôr na lista
    item = cliente.get(f"/provas/item-banco/{q.id}").text
    assert f'data-id="{q.id}"' in item and "Quantos estados tem um flip-flop?" in item and "data-adicionar" in item
    assert 'data-tags="sistemas digitais"' in item
    assert cliente.get("/provas/item-banco/9999").status_code == 404


def test_recusa_pedidos_de_outros_sites(cliente, engine):
    """CSRF e DNS rebinding: um site qualquer não pode mexer no Hamming pelo navegador."""
    _questao(cliente, "Não pode sumir")
    with Session(engine) as s:
        qid = s.exec(select(Questao)).one().id
    url = f"/questoes/{qid}/excluir"
    for cab in [{"origin": "https://site-malicioso.example"}, {"referer": "http://evil.example/pagina"},
                {"sec-fetch-site": "cross-site"}, {"origin": "null"}]:
        assert cliente.post(url, headers=cab, follow_redirects=False).status_code == 403, cab
    # outro nome de host (DNS rebinding): nem leitura
    assert cliente.get("/provas", headers={"host": "evil.example:8765"}).status_code == 403
    assert cliente.post("/encerrar", headers={"origin": "http://evil.example"}).status_code == 403
    with Session(engine) as s:
        assert s.get(Questao, qid) is not None
    # as próprias páginas continuam funcionando
    assert cliente.post(url, headers={"origin": "http://127.0.0.1:8765", "sec-fetch-site": "same-origin"},
                        follow_redirects=False).status_code == 303
    assert cliente.get("/provas", headers={"host": "localhost:8765"}).status_code == 200


def test_duplicar_prova(cliente, engine):
    _questao(cliente, "Primeira")
    _questao(cliente, "Segunda")
    with Session(engine) as s:
        q1, q2 = [q.id for q in s.exec(select(Questao).order_by(Questao.id)).all()]
    _prova(cliente, [q1, q2], titulo="P1")
    with Session(engine) as s:
        original = s.exec(select(Prova)).one()
        pq = s.exec(select(ProvaQuestao).where(ProvaQuestao.prova_id == original.id, ProvaQuestao.questao_id == q2)).one()
        pq.peso, pq.fixa = 2.5, True
        s.add(pq)
        s.commit()
        oid = original.id
    r = cliente.post(f"/provas/{oid}/duplicar", follow_redirects=False)
    assert r.status_code == 303 and "/editar" in r.headers["location"]
    with Session(engine) as s:
        a, b = s.exec(select(Prova).order_by(Prova.id)).all()
        assert b.titulo == "P1 (cópia)" and b.tags == a.tags and b.nota_maxima == a.nota_maxima
        assert (b.prova_id, b.seed, b.chave) != (a.prova_id, a.seed, a.chave)
        copia = s.exec(select(ProvaQuestao).where(ProvaQuestao.prova_id == b.id).order_by(ProvaQuestao.ordem)).all()
        assert [(x.questao_id, x.peso, x.fixa) for x in copia] == [(q1, 1.0, False), (q2, 2.5, True)]
    assert cliente.get(f"/provas/{b.id}").status_code == 200


def test_gerenciar_etiquetas(cliente, engine):
    from hamming.db import EtiquetaCor
    from hamming.etiquetas import PALETA

    _questao(cliente, "Q1", tags="Álgebra, bimestre 1", tags_cores='{"Álgebra": "#1f5fad"}')
    _questao(cliente, "Q2", tags="algebra linear, bimestre 1")
    with Session(engine) as s:
        q1, q2 = s.exec(select(Questao).order_by(Questao.id)).all()
        cores = {e.chave: e.cor for e in s.exec(select(EtiquetaCor)).all()}
    # cada etiqueta ganhou uma cor; a sorteada no formulário foi respeitada
    assert cores["algebra"] == "#1F5FAD" and set(cores) == {"algebra", "bimestre 1", "algebra linear"}
    assert all(c in PALETA for k, c in cores.items() if k != "algebra")
    pagina = cliente.get("/etiquetas").text
    assert "Álgebra" in pagina and "2 questões" in pagina and "--cor: #1F5FAD" in pagina
    assert "--cor: #1F5FAD" in cliente.get("/questoes").text
    # trocar a cor
    cliente.post("/etiquetas/cor", data={"nome": "bimestre 1", "cor": "#00aa00"})
    with Session(engine) as s:
        assert s.get(EtiquetaCor, "bimestre 1").cor == "#00AA00"
    assert cliente.post("/etiquetas/cor", data={"nome": "bimestre 1", "cor": "verde"}, follow_redirects=False).status_code == 303
    # renomear para um nome que já existe junta as duas (fica a cor da que já existia)
    r = cliente.post("/etiquetas/renomear", data={"nome": "algebra linear", "novo": " ALGEBRA "}, follow_redirects=False)
    assert "unida a" in unquote(r.headers["location"])
    with Session(engine) as s:
        assert s.get(Questao, q2.id).tags == "ALGEBRA, bimestre 1"
        assert s.get(EtiquetaCor, "algebra linear") is None and s.get(EtiquetaCor, "algebra").cor == "#1F5FAD"
    # renomear de verdade leva a cor junto
    cliente.post("/etiquetas/renomear", data={"nome": "bimestre 1", "novo": "1º bimestre"})
    with Session(engine) as s:
        assert s.get(Questao, q1.id).tags == "Álgebra, 1º bimestre"
        assert s.get(EtiquetaCor, "1o bimestre").cor == "#00AA00"  # chave normalizada
    # apagar tira de todo lugar, mas a questão fica
    cliente.post("/etiquetas/apagar", data={"nome": "algebra"})
    with Session(engine) as s:
        assert [q.tags for q in s.exec(select(Questao).order_by(Questao.id))] == ["1º bimestre", "1º bimestre"]



def test_paginas_carregadas_na_abertura(cliente, monkeypatch):
    """Com o Hamming aberto, mexer nos arquivos das páginas (atualização) não afeta o app:
    elas foram carregadas na abertura, junto com o código da mesma versão."""
    import jinja2

    def disco_trocado(*_):
        raise AssertionError("a página foi relida do disco")

    monkeypatch.setattr(jinja2.FileSystemLoader, "get_source", disco_trocado)
    for url in ("/", "/questoes", "/provas", "/provas/nova", "/questoes/nova", "/etiquetas", "/backup"):
        assert cliente.get(url).status_code == 200, url
