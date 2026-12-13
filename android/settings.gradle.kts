// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
    resolutionStrategy {
        eachPlugin {
            // Os plugins do Kotlin vêm todos do mesmo artefato.
            if (requested.id.id.startsWith("org.jetbrains.kotlin.") && requested.id.id != "org.jetbrains.kotlin.plugin.compose") {
                useModule("org.jetbrains.kotlin:kotlin-gradle-plugin:${requested.version}")
            }
        }
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "hamming"
include(":nucleo", ":app")
