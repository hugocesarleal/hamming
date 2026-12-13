# Hamming para Android

Projeto Gradle em Kotlin, aberto pela pasta `android/` no Android Studio.

| Módulo | Conteúdo |
|---|---|
| `nucleo/` | Kotlin puro, sem dependências do Android: leitura do QR (AES-256-GCM e PBKDF2), layout da folha, leitura das bolhas numa foto (`leitura/`) e correção. Validado pelos mesmos vetores de `../spec/vetores/` usados no PC e pelas fotos de `../spec/amostras/`. |
| `app/` | Interface em Jetpack Compose: correção pela câmera (CameraX) ou por fotos da galeria, códigos das provas, histórico, notas da turma, estatísticas por questão e exportação. |

## Testes

```powershell
cd android
.\gradlew :nucleo:test
```

Quando a especificação muda, regenere os vetores e as amostras no PC
(`python tests/gerar_vetores.py` e `python tests/gerar_amostras.py`, em `desktop/`) e rode os
testes dos dois lados.

## Build

```powershell
cd android
.\gradlew :app:assembleDebug
```

Saída: `app/build/outputs/apk/debug/app-debug.apk`.

Requer JDK 17 e Android SDK 36. O Gradle 8.13 não roda no JDK 25 do Android Studio: selecione
um JDK 17 em *Settings → Build Tools → Gradle → Gradle JDK*.
