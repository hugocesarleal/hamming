# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Geração dos PDFs (Typst): cadernos + folhas de respostas e página do professor."""

from .gerador import ErroPDF, gerar_pdf_alunos, gerar_pdf_professor, validar_markup

__all__ = ["ErroPDF", "gerar_pdf_alunos", "gerar_pdf_professor", "validar_markup"]
