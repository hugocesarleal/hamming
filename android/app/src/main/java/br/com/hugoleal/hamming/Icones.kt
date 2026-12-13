// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.unit.dp

/** Ícones do menu, desenhados a partir de caminhos SVG de 24 × 24 (estilo Material). */
object Icones {
    private fun icone(nome: String, caminho: String): ImageVector =
        ImageVector.Builder(nome, 24.dp, 24.dp, 24f, 24f)
            .addPath(PathParser().parsePathString(caminho).toNodes(), fill = SolidColor(Color.Black))
            .build()

    val camera = icone(
        "camera",
        "M12 15.2A3.2 3.2 0 1 0 12 8.8a3.2 3.2 0 1 0 0 6.4zM9 2L7.17 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 " +
            "2-2V6c0-1.1-.9-2-2-2h-3.17L15 2H9zm3 15c-2.76 0-5-2.24-5-5s2.24-5 5-5 5 2.24 5 5-2.24 5-5 5z",
    )
    val historico = icone(
        "historico",
        "M13 3c-4.97 0-9 4.03-9 9H1l3.89 3.89.07.14L9 12H6c0-3.87 3.13-7 7-7s7 3.13 7 7-3.13 7-7 7c-1.93 0-3.68-.79-4.94-2.06" +
            "l-1.42 1.42C8.27 19.99 10.51 21 13 21c4.97 0 9-4.03 9-9s-4.03-9-9-9zm-1 5v5l4.28 2.54.72-1.21-3.5-2.08V8H12z",
    )
    val foto = icone(
        "foto",
        "M21 19V5c0-1.1-.9-2-2-2H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2zM8.5 13.5l2.5 3.01L14.5 12l4.5 6H5l3.5-4.5z",
    )
    val sol = icone(
        "sol",
        "M12 7a5 5 0 1 0 0 10 5 5 0 0 0 0-10zM11 1h2v3h-2zM11 20h2v3h-2zM1 11h3v2H1zM20 11h3v2h-3zM4.22 5.64l1.42-1.42 2.12 2.12-1.42 1.42z" +
            "M16.24 17.66l1.42-1.42 2.12 2.12-1.42 1.42zM4.22 18.36l2.12-2.12 1.42 1.42-2.12 2.12zM16.24 6.34l2.12-2.12 1.42 1.42-2.12 2.12z",
    )
    val lua = icone("lua", "M12.1 3a9 9 0 1 0 8.9 10.6A7 7 0 0 1 12.1 3z")
    val automatico = icone(
        "automatico",
        "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm0 2v16a8 8 0 0 1 0-16z",
    )
    val exportar = icone("exportar", "M5 20h14v-2H5v2zM11 4v8.17l-3.59-3.58L6 10l6 6 6-6-1.41-1.41L13 12.17V4h-2z")
    val importar = icone("importar", "M5 20h14v-2H5v2zM13 16V7.83l3.59 3.58L18 10l-6-6-6 6 1.41 1.41L11 7.83V16h2z")
}
