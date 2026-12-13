// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
// Núcleo do app: Kotlin puro (sem Android), para rodar os testes na JVM com os mesmos
// vetores de spec/vetores/ que o Python usa.
plugins {
    id("org.jetbrains.kotlin.jvm")
}

kotlin {
    jvmToolchain(17)
}

dependencies {
    // Leitura do QR na foto (Java puro, funciona no Android e nos testes da JVM).
    implementation("com.google.zxing:core:3.5.3")
    testImplementation("junit:junit:4.13.2")
}

tasks.test {
    systemProperty("hamming.vetores", rootProject.file("../spec/vetores").absolutePath)
    // -Pamostras=<pasta> testa o leitor em outras fotos (com o mesmo amostras.json)
    systemProperty("hamming.amostras", (findProperty("amostras") as String?) ?: rootProject.file("../spec/amostras").absolutePath)
    outputs.upToDateWhen { false }
    inputs.dir(rootProject.file("../spec/vetores"))
    inputs.dir(rootProject.file("../spec/amostras"))
    testLogging { showStandardStreams = true }
}
