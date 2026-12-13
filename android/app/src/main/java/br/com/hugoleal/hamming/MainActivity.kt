// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LocalContentColor
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** O app abre na câmera; o menu de baixo leva ao histórico e à correção por foto. */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Chaves.iniciar(this)
        Historico.iniciar(this)
        Aparencia.iniciar(this)
        setContent { TemaHamming { App() } }
    }
}

enum class Destino(val rotulo: String, val icone: ImageVector) {
    CAMERA("Corrigir", Icones.camera),
    HISTORICO("Histórico", Icones.historico),
    GALERIA("Foto", Icones.foto),
}

@Composable
fun App() {
    var destino by rememberSaveable { mutableStateOf(Destino.CAMERA) }
    BackHandler(enabled = destino != Destino.CAMERA) { destino = Destino.CAMERA }
    Column(Modifier.fillMaxSize().background(Cores.papel)) {
        Row(
            Modifier.fillMaxWidth().background(Cores.lousa).statusBarsPadding().padding(horizontal = 20.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text("hamming", color = Cores.giz, fontFamily = Serifa, fontWeight = FontWeight.SemiBold, fontSize = 22.sp, modifier = Modifier.weight(1f))
            // claro → escuro → automático (segue o celular)
            IconButton(onClick = { Aparencia.proximo() }) {
                Icon(
                    when (Aparencia.modo) { ModoTema.CLARO -> Icones.sol; ModoTema.ESCURO -> Icones.lua; ModoTema.AUTO -> Icones.automatico },
                    contentDescription = "${Aparencia.modo.rotulo}. Toque para trocar.",
                    tint = Cores.giz,
                )
            }
        }
        Box(Modifier.weight(1f).fillMaxWidth()) {
            // texto sem cor própria segue o tema (claro ou escuro)
            CompositionLocalProvider(LocalContentColor provides Cores.tinta) {
                when (destino) {
                    Destino.CAMERA -> TelaCamera()
                    Destino.HISTORICO -> TelaHistorico()
                    Destino.GALERIA -> TelaGaleria()
                }
            }
        }
        NavigationBar(containerColor = Cores.cartao) {
            for (d in Destino.entries) {
                NavigationBarItem(
                    selected = destino == d,
                    onClick = { destino = d },
                    icon = { Icon(d.icone, contentDescription = null) },
                    label = { Text(d.rotulo) },
                    colors = NavigationBarItemDefaults.colors(
                        selectedIconColor = Cores.verdeEscuro,
                        selectedTextColor = Cores.verdeEscuro,
                        indicatorColor = Cores.verdeClaro,
                        unselectedIconColor = Cores.suave,
                        unselectedTextColor = Cores.suave,
                    ),
                )
            }
        }
    }
}
