// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming

import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties

private const val ZOOM_MAXIMO = 8f
private const val ZOOM_DUPLO_TOQUE = 3f

/** Foto da correção em tela cheia: pinça para ampliar, arrastar para mover, dois toques alternam. */
@Composable
fun FotoAmpliada(e: FolhaCorrigida, fechar: () -> Unit) {
    Dialog(onDismissRequest = fechar, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        var escala by remember { mutableFloatStateOf(1f) }
        var desloc by remember { mutableStateOf(Offset.Zero) }
        BoxWithConstraints(Modifier.fillMaxSize().background(Color.Black)) {
            val centro = Offset(constraints.maxWidth / 2f, constraints.maxHeight / 2f)
            fun limitar(t: Offset, s: Float) = Offset(
                t.x.coerceIn(-(s - 1) * centro.x, (s - 1) * centro.x),
                t.y.coerceIn(-(s - 1) * centro.y, (s - 1) * centro.y),
            )
            // Mantém sob o ponto p o mesmo ponto da foto ao passar da escala atual para s.
            fun ampliar(p: Offset, s: Float, mover: Offset = Offset.Zero) {
                val nova = s.coerceIn(1f, ZOOM_MAXIMO)
                val r = nova / escala
                desloc = limitar((p - centro) * (1 - r) + desloc * r + mover, nova)
                escala = nova
            }
            Box(
                Modifier.fillMaxSize()
                    .pointerInput(Unit) {
                        detectTapGestures(onDoubleTap = { p ->
                            if (escala > 1f) { escala = 1f; desloc = Offset.Zero } else ampliar(p, ZOOM_DUPLO_TOQUE)
                        })
                    }
                    .pointerInput(Unit) {
                        detectTransformGestures { centroide, pan, zoom, _ -> ampliar(centroide, escala * zoom, pan) }
                    }
                    .graphicsLayer {
                        scaleX = escala; scaleY = escala
                        translationX = desloc.x; translationY = desloc.y
                    },
                contentAlignment = Alignment.Center,
            ) {
                FolhaDesenhada(e, Modifier) // cabe inteira na tela, pela largura ou pela altura
            }
            TextButton(onClick = fechar, modifier = Modifier.align(Alignment.TopEnd).statusBarsPadding().padding(8.dp)) {
                Text("Fechar", color = Color.White)
            }
        }
    }
}
