// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
package br.com.hugoleal.hamming

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import br.com.hugoleal.hamming.nucleo.EstatisticaQuestao
import java.util.Locale

private val BR = Locale("pt", "BR")

private fun pct(v: Double) = "%.0f%%".format(BR, v * 100)

private fun peso(v: Double) = if (v == Math.floor(v)) "%.0f".format(BR, v) else "%s".format(BR, v.toString().replace('.', ','))

/** Como a turma foi em cada questão, com os alertas e o botão de anular. */
@Composable
fun QuestoesDaProva(prova: String, lista: List<Registro>, voltar: () -> Unit) {
    val contexto = LocalContext.current
    val nomeProva = nomeDaProva(prova, lista)
    val estat = Historico.estatisticas(prova, lista)
    val paraConferir = estat.count { it.alertas.isNotEmpty() }
    val anuladas = Historico.anuladas[prova].orEmpty()
    var anulando by remember { mutableStateOf<EstatisticaQuestao?>(null) }
    LazyColumn(
        Modifier.fillMaxSize(),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                TextButton(onClick = voltar) { Text("‹ Notas") }
                Text("Questões", style = MaterialTheme.typography.headlineSmall)
                Text(
                    "$nomeProva · ${lista.size} ${if (lista.size == 1) "folha" else "folhas"}. " +
                        "Números da prova no PC (os do PDF do professor), iguais em todas as versões.",
                    color = Cores.suave,
                )
                if (paraConferir > 0) {
                    Text(
                        "$paraConferir ${if (paraConferir == 1) "questão merece" else "questões merecem"} uma conferida: " +
                            "veja se o gabarito e o enunciado estão certos. Se a questão tiver problema, anule.",
                        color = Cores.terracota,
                    )
                }
                if (anuladas.isNotEmpty()) {
                    Text("Anuladas: ${anuladas.sorted().joinToString(", ")}. Contam como certas para todos.", color = Cores.suave)
                }
                Button(
                    onClick = { compartilharQuestoes(contexto, nomeProva, estat) },
                    colors = ButtonDefaults.buttonColors(containerColor = Cores.verdeEscuro),
                    modifier = Modifier.padding(top = 4.dp),
                ) { Text("Exportar planilha das questões") }
            }
        }
        items(estat, key = { it.original }) { q -> CartaoDaQuestao(q) { anulando = q } }
    }
    anulando?.let { q ->
        val desfazer = q.anulada
        AlertDialog(
            onDismissRequest = { anulando = null },
            title = { Text(if (desfazer) "Desfazer a anulação da questão ${q.original}?" else "Anular a questão ${q.original}?") },
            text = {
                Text(
                    if (desfazer) "A questão volta a ser corrigida normalmente em todas as folhas desta prova."
                    else "Ela passa a contar como certa para todos os alunos, em todas as versões. " +
                        "As notas de todas as folhas desta prova são refeitas, inclusive as corrigidas depois. Dá para desfazer.",
                )
            },
            confirmButton = {
                TextButton(onClick = { Historico.anular(prova, q.original, !desfazer); anulando = null }) {
                    Text(if (desfazer) "Desfazer" else "Anular", color = Cores.terracota)
                }
            },
            dismissButton = { TextButton(onClick = { anulando = null }) { Text("Cancelar") } },
        )
    }
}

@Composable
private fun CartaoDaQuestao(q: EstatisticaQuestao, anular: () -> Unit) {
    Surface(
        color = Cores.cartao, shape = MaterialTheme.shapes.small,
        border = BorderStroke(1.dp, if (q.alertas.isNotEmpty()) Cores.terracota else Cores.linha),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("Questão ${q.original}", fontFamily = Serifa, fontWeight = FontWeight.SemiBold, fontSize = 18.sp)
                    Text(
                        listOfNotNull("aberta".takeIf { q.aberta }, "peso ${peso(q.peso)}", "anulada".takeIf { q.anulada })
                            .joinToString(" · "),
                        color = if (q.anulada) Cores.terracota else Cores.suave, fontSize = 13.sp,
                    )
                }
                Text(
                    if (q.folhas == 0) "—" else pct(q.acerto),
                    fontFamily = Serifa, fontWeight = FontWeight.SemiBold, fontSize = 22.sp,
                    color = if (q.alertas.isNotEmpty()) Cores.terracota else Cores.verdeEscuro,
                )
            }
            if (q.folhas > 0) {
                Box(Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(4.dp)).background(Cores.linha)) {
                    Box(
                        Modifier.fillMaxHeight().fillMaxWidth(q.acerto.toFloat().coerceIn(0f, 1f))
                            .background(if (q.alertas.isNotEmpty()) Cores.terracota else Cores.verde),
                    )
                }
                Text(contagem(q), color = Cores.suave, fontSize = 13.sp)
            } else {
                Text("Nenhuma nota lançada ainda.", color = Cores.suave, fontSize = 13.sp)
            }
            for (a in q.alertas) Text(a.texto + ".", color = Cores.terracota, fontSize = 14.sp)
            if (!q.aberta) {
                OutlinedButton(onClick = anular) { Text(if (q.anulada) "Desfazer anulação" else "Anular questão") }
            }
        }
    }
}

private fun contagem(q: EstatisticaQuestao): String = listOfNotNull(
    "${q.certas} ${if (q.certas == 1) "certa" else "certas"}",
    q.parciais.takeIf { it > 0 }?.let { "$it em parte" },
    "${q.erradas} ${if (q.erradas == 1) "errada" else "erradas"}",
    q.brancos.takeIf { it > 0 }?.let { "$it em branco" },
    q.duplas.takeIf { it > 0 }?.let { "$it com duas marcadas" },
).joinToString(" · ")
