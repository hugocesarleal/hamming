# Hamming — app Android

Projeto Android Studio (Kotlin). Abra a pasta `android/` no Android Studio.

| Módulo | O que é |
|---|---|
| `nucleo/` | Kotlin puro, sem Android: lê o QR GP1 (AES-256-GCM + PBKDF2), calcula `layout(q, a)` e corrige a folha. Igual ao núcleo Python, conferido pelos vetores de `../spec/vetores/`. |
| `app/` | O app. Por enquanto, uma tela de teste: cole o texto de um QR e a chave da prova para ver o que ele traz. |

## Testes

```powershell
cd android
.\gradlew :nucleo:test
```

Os testes leem `spec/vetores/*.json`. Se a spec mudar, regenere os vetores no Python
(`python tests/gerar_vetores.py`, dentro de `desktop/`) e rode os testes dos dois lados.

## Gerar o APK de teste

```powershell
cd android
.\gradlew :app:assembleDebug
```

O APK fica em `app/build/outputs/apk/debug/app-debug.apk`.

Requisitos: JDK 17 (o Gradle 8.13 ainda não roda no JDK 25 que vem com o Android Studio;
no Studio, escolha um JDK 17 em *Settings → Build Tools → Gradle → Gradle JDK*) e o
Android SDK com a plataforma 36.
