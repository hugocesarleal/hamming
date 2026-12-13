# Hamming — app Android

Projeto Android Studio (Kotlin). Abra a pasta `android/` no Android Studio.

| Módulo | O que é |
|---|---|
| `nucleo/` | Kotlin puro, sem Android: lê o QR GP1 (AES-256-GCM + PBKDF2), calcula `layout(q, a)`, lê a folha numa foto (`leitura/`) e corrige. Igual ao núcleo Python, conferido pelos vetores de `../spec/vetores/` e pelas fotos de `../spec/amostras/`. |
| `app/` | O app: abre na câmera (CameraX) e corrige ao vivo, ou por uma foto da galeria; mostra a nota, a foto com as bolhas lidas e a tabela linha a linha. Guarda o código de cada prova (pedido em 12 caixinhas, só na primeira folha) e um histórico de correções agrupado por prova, com foto, que pode ser renomeado e apagado. |

## Testes

```powershell
cd android
.\gradlew :nucleo:test
```

Os testes leem `spec/vetores/*.json` e as fotos de `spec/amostras/`. Se a spec mudar,
regenere os vetores e as fotos no Python (dentro de `desktop/`: `python tests/gerar_vetores.py`
e `python tests/gerar_amostras.py`) e rode os testes dos dois lados.

## Gerar o APK de teste

```powershell
cd android
.\gradlew :app:assembleDebug
```

O APK fica em `app/build/outputs/apk/debug/app-debug.apk`.

Requisitos: JDK 17 (o Gradle 8.13 ainda não roda no JDK 25 que vem com o Android Studio;
no Studio, escolha um JDK 17 em *Settings → Build Tools → Gradle → Gradle JDK*) e o
Android SDK com a plataforma 36.
