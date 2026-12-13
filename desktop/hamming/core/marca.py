# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Identidade do software: nome, autoria e o aviso impresso nas folhas de respostas."""

NOME = "Hamming"
AUTOR = "Hugo Leal"
ANO_COPYRIGHT = 2026

COR_TINTA = "#1E3A2F"  # lousa (docs/marca/linguagem-visual.md)
COR_DIFERENCA = "#B8502A"  # terracota

#: Aviso de autoria. Aparece em dois lugares, sempre igual e não configurável:
#: - em texto aberto na 1ª linha do QR, autenticado na cifra (spec/formato-qr.md);
#: - pequeno no canto inferior direito de toda folha (spec/layout-folha.md, "rodapé").
ATRIBUICAO = f"Gerado por {NOME} © {AUTOR}"
RODAPE_FOLHA = ATRIBUICAO

#: Copyright do próprio software (rodapé do app no PC e no celular). O "Gerado por" é só da prova.
COPYRIGHT = f"© {ANO_COPYRIGHT} {AUTOR}. Todos os direitos reservados."
