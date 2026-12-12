# Gerador de Provas

Gera provas de múltipla escolha com questões e alternativas embaralhadas, cada uma com uma
folha de respostas com QR Code. A correção é feita pelo celular (Android), sem servidor:
tudo roda no seu PC e no seu celular.

> Em desenvolvimento. Veja a [arquitetura](docs/ARQUITETURA.md) e a [especificação](spec/).

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `docs/` | arquitetura e decisões |
| `spec/` | contrato entre o PC e o celular: formato do QR, layout da folha e vetores de teste |
| `desktop/` | app do PC (Python) |
| `android/` | app de correção (Kotlin), ainda não iniciado |

## Desenvolvimento (desktop)

```powershell
cd desktop
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
```

Os vetores em `spec/vetores/` são gerados por `python tests/gerar_vetores.py`. Regenere
somente quando a especificação mudar de propósito.
