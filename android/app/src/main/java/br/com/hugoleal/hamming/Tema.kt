// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
package br.com.hugoleal.hamming

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.foundation.shape.RoundedCornerShape

/** Linguagem visual "Editorial com lousa" (docs/marca/linguagem-visual.md). */
object Cores {
    val lousa = Color(0xFF1E3A2F)
    val lousaTexto = Color(0xFFC3D3CA)
    val giz = Color(0xFFFFF3C4)
    val gizForte = Color(0xFFF2DC9B)
    val verde = Color(0xFF1F5136)
    val verdeEscuro = Color(0xFF163C28)
    val verdeClaro = Color(0xFFECF1EA)
    val papel = Color(0xFFF7F3EA)
    val cartao = Color(0xFFFFFDF8)
    val linha = Color(0xFFE3DACA)
    val linhaForte = Color(0xFFCFC4AE)
    val tinta = Color(0xFF1C1A17)
    val suave = Color(0xFF625C52)
    val terracota = Color(0xFFB8502A)
    val terracotaClaro = Color(0xFFF7E4DA)
}

// Fontes do sistema por enquanto; Source Serif 4 / IBM Plex entram com as telas (fase 5).
val Serifa = FontFamily.Serif
val Mono = FontFamily.Monospace

@Composable
fun TemaHamming(conteudo: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = lightColorScheme(
            primary = Cores.verde,
            onPrimary = Color.White,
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
