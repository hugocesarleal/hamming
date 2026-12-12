// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
package br.com.hugoleal.hamming

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import br.com.hugoleal.hamming.nucleo.ChaveIncorreta
import br.com.hugoleal.hamming.nucleo.DadosFolha
import br.com.hugoleal.hamming.nucleo.ErroQr
import br.com.hugoleal.hamming.nucleo.Marca
import br.com.hugoleal.hamming.nucleo.Qr
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * Fase 3: só a tela de teste do núcleo (cole o texto de um QR e a chave da prova).
 * Câmera, leitura da folha e lista de notas vêm nas fases 4 e 5.
 */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { TemaHamming { TelaTesteQr() } }
    }
}

private sealed interface Estado {
    data object Vazio : Estado
    data object Calculando : Estado
    data class Ok(val dados: DadosFolha) : Estado
    data class Falha(val mensagem: String) : Estado
}

@Composable
fun TelaTesteQr() {
    var texto by remember { mutableStateOf("") }
    var chave by remember { mutableStateOf("") }
    var estado by remember { mutableStateOf<Estado>(Estado.Vazio) }
    val escopo = rememberCoroutineScope()

    Column(Modifier.fillMaxSize().background(Cores.papel)) {
        Row(
            Modifier.fillMaxWidth().background(Cores.lousa).statusBarsPadding().padding(horizontal = 20.dp, vertical = 14.dp),
        ) {
            Text("hamming", color = Cores.giz, fontFamily = Serifa, fontWeight = FontWeight.SemiBold, fontSize = 22.sp)
        }
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Text("Testar QR da folha", style = MaterialTheme.typography.headlineSmall)
            Text(
                "Cole o texto lido de um QR e digite a chave da prova.",
                color = Cores.suave,
            )
            OutlinedTextField(
                value = texto, onValueChange = { texto = it },
                label = { Text("Texto do QR") }, minLines = 3, modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = chave, onValueChange = { chave = it.uppercase() },
                label = { Text("Chave da prova") }, singleLine = true, modifier = Modifier.fillMaxWidth(),
                textStyle = MaterialTheme.typography.bodyLarge.copy(fontFamily = Mono),
            )
            Button(
                enabled = texto.isNotBlank() && chave.isNotBlank() && estado != Estado.Calculando,
                onClick = {
                    estado = Estado.Calculando
                    escopo.launch {
                        estado = withContext(Dispatchers.Default) { decifrar(texto, chave) }
                    }
                },
            ) { Text(if (estado == Estado.Calculando) "Decifrando…" else "Decifrar") }

            when (val e = estado) {
                is Estado.Ok -> Resumo(e.dados)
                is Estado.Falha -> Surface(color = Cores.terracotaClaro, shape = MaterialTheme.shapes.small) {
                    Text(e.mensagem, color = Cores.terracota, modifier = Modifier.padding(12.dp))
                }
                else -> {}
            }
            Spacer(Modifier.height(8.dp))
            Text(Marca.ATRIBUICAO, color = Cores.suave, fontSize = 12.sp)
        }
    }
}

private fun decifrar(texto: String, chave: String): Estado = try {
    val pid = Qr.lerProvaId(texto)
    Estado.Ok(Qr.decodificar(texto, Qr.derivarChave(chave, pid)))
} catch (e: ChaveIncorreta) {
    Estado.Falha("Chave incorreta para esta prova.")
} catch (e: ErroQr) {
    Estado.Falha("Não é um QR do Hamming: ${e.message}")
} catch (e: IllegalArgumentException) {
    Estado.Falha(e.message ?: "Dados inválidos.")
}

@Composable
private fun Resumo(d: DadosFolha) {
    Surface(
        color = Cores.cartao, shape = MaterialTheme.shapes.small,
        border = BorderStroke(1.dp, Cores.linha), modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(d.nome ?: "Folha sem nome", style = MaterialTheme.typography.titleMedium)
            Text(listOfNotNull(d.turma, "versão ${d.versao}").joinToString(" · "), color = Cores.suave)
            Text("${d.fechadas} questões na folha (${d.questoes} linhas) · nota máxima ${"%.1f".format(d.notaMaxima)}")
            d.abertas?.let { Text("${it.size} questões abertas para lançar a nota") }
            Text("Gabarito", fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(top = 6.dp))
            Text(
                d.gabarito.mapIndexed { i, g -> Qr.rotulosDoTipo(d.tipoDaLinha(i), d.alternativas).getOrNull("ABCDEF".indexOf(g)) ?: g }
                    .joinToString(" "),
                fontFamily = Mono, color = Cores.verdeEscuro,
            )
        }
    }
}
