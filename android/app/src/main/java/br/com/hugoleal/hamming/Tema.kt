// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import android.content.Context
import android.content.SharedPreferences
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.foundation.shape.RoundedCornerShape

/**
 * Linguagem visual "Editorial com lousa" (docs/marca/linguagem-visual.md), com o modo escuro
 * "lousa à noite" (o mesmo do app do PC). As cores leem [escuro], que é estado do Compose:
 * trocar o tema redesenha tudo.
 */
object Cores {
    var escuro by mutableStateOf(false)

    private fun c(claro: Long, noite: Long) = Color(if (escuro) noite else claro)

    val lousa get() = c(0xFF1E3A2F, 0xFF0E1A15)
    val lousaTexto get() = c(0xFFC3D3CA, 0xFFB5C7BD)
    val giz get() = Color(0xFFFFF3C4)
    val gizForte get() = Color(0xFFF2DC9B)
    val verde get() = c(0xFF1F5136, 0xFF3A8C5E)
    /** Verde de texto e ícones (sobre o fundo do tema). */
    val verdeEscuro get() = c(0xFF163C28, 0xFFA6DDBB)
    /** Verde de fundo de botões e fichas cheias (texto branco por cima). */
    val verdeFundo get() = c(0xFF163C28, 0xFF2F7A51)
    val verdeClaro get() = c(0xFFECF1EA, 0xFF1D3127)
    val papel get() = c(0xFFF7F3EA, 0xFF111714)
    val cartao get() = c(0xFFFFFDF8, 0xFF19201C)
    val linha get() = c(0xFFE3DACA, 0xFF2A332E)
    val linhaForte get() = c(0xFFCFC4AE, 0xFF3C4842)
    val tinta get() = c(0xFF1C1A17, 0xFFECE7DC)
    val suave get() = c(0xFF625C52, 0xFFA49E91)
    val terracota get() = c(0xFFB8502A, 0xFFE27D55)
    val terracotaClaro get() = c(0xFFF7E4DA, 0xFF36211A)
}

/** Escolha do professor: claro, escuro ou automático (segue o celular). Guardada no aparelho. */
enum class ModoTema(val rotulo: String) { AUTO("Tema automático"), CLARO("Tema claro"), ESCURO("Tema escuro") }

object Aparencia {
    var modo by mutableStateOf(ModoTema.AUTO)
        private set
    private var preferencias: SharedPreferences? = null

    fun iniciar(contexto: Context) {
        val p = contexto.applicationContext.getSharedPreferences("aparencia", Context.MODE_PRIVATE)
        preferencias = p
        modo = runCatching { ModoTema.valueOf(p.getString("tema", "AUTO")!!) }.getOrDefault(ModoTema.AUTO)
    }

    /** claro → escuro → automático → claro */
    fun proximo() {
        modo = when (modo) { ModoTema.CLARO -> ModoTema.ESCURO; ModoTema.ESCURO -> ModoTema.AUTO; ModoTema.AUTO -> ModoTema.CLARO }
        preferencias?.edit()?.putString("tema", modo.name)?.apply()
    }
}

// Fontes do sistema por enquanto; Source Serif 4 / IBM Plex entram com as telas (fase 5).
val Serifa = FontFamily.Serif
val Mono = FontFamily.Monospace

@Composable
fun TemaHamming(conteudo: @Composable () -> Unit) {
    val sistema = isSystemInDarkTheme()
    val escuro = when (Aparencia.modo) { ModoTema.AUTO -> sistema; ModoTema.CLARO -> false; ModoTema.ESCURO -> true }
    if (Cores.escuro != escuro) Cores.escuro = escuro
    val base = if (escuro) darkColorScheme() else lightColorScheme()
    MaterialTheme(
        colorScheme = base.copy(
            primary = Cores.verde,
            onPrimary = Color.White,
            surfaceVariant = Cores.verdeClaro,
            surfaceContainer = Cores.cartao,
            surfaceContainerHigh = Cores.cartao,
            surfaceContainerHighest = Cores.cartao,
            primaryContainer = Cores.verdeClaro,
            onPrimaryContainer = Cores.verdeEscuro,
            secondary = Cores.lousa,
            onSecondary = Cores.giz,
            background = Cores.papel,
            onBackground = Cores.tinta,
            surface = Cores.cartao,
            onSurface = Cores.tinta,
            onSurfaceVariant = Cores.suave,
            outline = Cores.linhaForte,
            outlineVariant = Cores.linha,
            error = Cores.terracota,
            errorContainer = Cores.terracotaClaro,
            onError = Color.White,
        ),
        typography = Typography(
            headlineSmall = TextStyle(fontFamily = Serifa, fontWeight = FontWeight.SemiBold, fontSize = 24.sp),
            titleMedium = TextStyle(fontFamily = Serifa, fontWeight = FontWeight.SemiBold, fontSize = 18.sp),
        ),
        shapes = Shapes(
            extraSmall = RoundedCornerShape(4.dp),
            small = RoundedCornerShape(4.dp),
            medium = RoundedCornerShape(4.dp),
            large = RoundedCornerShape(4.dp),
        ),
        content = conteudo,
    )
}
