# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Teste do AppImage pronto: abre o programa com uma prova de exemplo, gera o PDF e lê o QR.

Uso: python instalador/linux/testar.py dist/Hamming-X.Y.Z-x86_64.AppImage
"""

import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pypdfium2 as pdfium
import zxingcpp
from sqlmodel import Session

from hamming import __version__
from hamming.db import Alternativa, ProvaQuestao, Questao, criar_engine
from hamming.servicos import nova_prova

PORTA = 8799
appimage = Path(sys.argv[1]).resolve()
dados = Path(tempfile.mkdtemp())
casa = Path(tempfile.mkdtemp())
with Session(criar_engine(dados / "hamming.db")) as s:
    prova = nova_prova(titulo="Teste do AppImage", alternativas=5, versoes=1, chave="TESTE-LINUX-1")
    s.add(prova)
    s.commit()
    for k in range(10):
        q = Questao(enunciado=f"Questão {k + 1}: quanto é {k} + 1?", tipo="multipla")
        s.add(q)
        s.commit()
        for j in range(5):
            s.add(Alternativa(questao_id=q.id, ordem=j, texto=str(k + j), correta=j == 1))
        s.add(ProvaQuestao(prova_id=prova.id, questao_id=q.id, ordem=k))
    s.commit()

ambiente = dict(os.environ, HAMMING_DADOS=str(dados), HOME=str(casa), APPIMAGE_EXTRACT_AND_RUN="1")
ambiente.pop("XDG_DATA_HOME", None)
processo = subprocess.Popen([str(appimage), "--porta", str(PORTA), "--sem-navegador"], env=ambiente)
url = f"http://127.0.0.1:{PORTA}"
try:
    for _ in range(60):
        try:
            with urllib.request.urlopen(f"{url}/saude", timeout=2) as r:
                saude = r.read().decode()
            break
        except OSError:
            time.sleep(1)
    else:
        raise SystemExit("o Hamming não respondeu")
    assert f'"versao":"{__version__}"' in saude, saude
    with urllib.request.urlopen(f"{url}/provas/1/pdf", timeout=120) as r:
        pdf = r.read()
    pagina = pdfium.PdfDocument(pdf)[0].render(scale=200 / 72).to_pil()
    lidos = zxingcpp.read_barcodes(pagina)
    assert lidos and lidos[0].text.split("\n")[1].startswith("GP3."), "QR não lido"
    atalho = casa / ".local" / "share" / "applications" / "hamming.desktop"
    assert atalho.is_file() and str(appimage) in atalho.read_text(), "atalho no menu não criado"
    pedido = urllib.request.Request(f"{url}/encerrar", method="POST", headers={"Origin": url})
    urllib.request.urlopen(pedido, timeout=10).read()
    processo.wait(timeout=30)
    print(f"AppImage OK: versão {__version__}, PDF com {len(pdf)} bytes, QR lido, atalho criado")
finally:
    if processo.poll() is None:
        processo.kill()
