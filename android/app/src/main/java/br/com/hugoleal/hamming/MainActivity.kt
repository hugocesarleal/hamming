// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
package br.com.hugoleal.hamming

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * Fase 4: corrigir pela câmera ao vivo (tela principal) ou por uma foto da galeria.
 * A lista de notas vem na fase 5.
 */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { TemaHamming { App() } }
    }
}

@Composable
fun App() {
    var galeria by rememberSaveable { mutableStateOf(false) }
    BackHandler(enabled = galeria) { galeria = false }
    Column(Modifier.fillMaxSize().background(Cores.papel)) {
        Row(
            Modifier.fillMaxWidth().background(Cores.lousa).statusBarsPadding().padding(horizontal = 20.dp, vertical = 14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text("hamming", color = Cores.giz, fontFamily = Serifa, fontWeight = FontWeight.SemiBold, fontSize = 22.sp)
            Text(
                if (galeria) "Câmera" else "Foto da galeria",
                color = Cores.giz, fontSize = 15.sp,
                modifier = Modifier.clickable { galeria = !galeria }.padding(6.dp),
            )
        }
        Box(Modifier.fillMaxSize()) {
            if (galeria) TelaGaleria() else TelaCamera()
        }
    }
}
