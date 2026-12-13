// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
package br.com.hugoleal.hamming

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

private val DIA = SimpleDateFormat("dd/MM/yyyy", Locale("pt", "BR"))
private val DIA_HORA = SimpleDateFormat("dd/MM 'às' HH:mm", Locale("pt", "BR"))

private fun nota(v: Double) = "%.1f".format(Locale("pt", "BR"), v)

/** Nome da prova no histórico: o que o professor deu, ou turma e data da 1ª correção. */
fun nomeDaProva(prova: String, registros: List<Registro>): String =
    Historico.nomesDasProvas[prova] ?: run {
        val primeira = registros.minOf { it.quando }
        listOfNotNull(registros.firstNotNullOfOrNull { it.dados.turma }, "corrigida em ${DIA.format(Date(primeira))}")
            .joinToString(" · ")
    }

/** Correções feitas neste celular, agrupadas por prova, mais recentes primeiro. */
@Composable
fun TelaHistorico() {
    var aberto by rememberSaveable { mutableStateOf<String?>(null) }
    val registro = aberto?.let { id -> Historico.registros.firstOrNull { it.id == id } }
    if (registro != null) {
        BackHandler { aberto = null }
        DetalheDoHistorico(registro, voltar = { aberto = null })
        return
    }
    var renomeando by remember { mutableStateOf<String?>(null) }

    val grupos = Historico.registros.groupBy { it.prova } // a ordem segue a correção mais recente
    if (grupos.isEmpty()) {
        Column(Modifier.fillMaxSize().padding(24.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("Histórico", style = MaterialTheme.typography.headlineSmall)
            Text("As provas que você corrigir pela câmera ou pela galeria aparecem aqui, com a nota e a correção de cada linha.", color = Cores.suave)
        }
        return
    }
    LazyColumn(
        Modifier.fillMaxSize(),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item { Text("Histórico", style = MaterialTheme.typography.headlineSmall, modifier = Modifier.padding(bottom = 4.dp)) }
        for ((prova, lista) in grupos) {
            item(key = "prova-$prova") {
                Surface(
                    color = Cores.cartao, shape = MaterialTheme.shapes.small,
                    border = BorderStroke(1.dp, Cores.linha), modifier = Modifier.fillMaxWidth(),
                ) {
                    Column {
                        Row(Modifier.padding(start = 16.dp, end = 4.dp, top = 12.dp, bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f)) {
                                Text(nomeDaProva(prova, lista), style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                                val media = lista.map { it.resultado.nota }.average()
                                Text(
                                    "${lista.size} ${if (lista.size == 1) "prova" else "provas"} · média ${nota(media)}",
                                    color = Cores.suave, fontSize = 13.sp,
                                )
                            }
                            TextButton(onClick = { renomeando = prova }) { Text("Renomear") }
                        }
                        for ((i, r) in lista.withIndex()) {
                            if (i > 0) HorizontalDivider(color = Cores.linha, modifier = Modifier.padding(start = 16.dp))
                            LinhaDoHistorico(r) { aberto = r.id }
                        }
                    }
                }
            }
        }
    }
    renomeando?.let { prova ->
        var nome by remember(prova) { mutableStateOf(Historico.nomesDasProvas[prova] ?: "") }
        AlertDialog(
            onDismissRequest = { renomeando = null },
            title = { Text("Nome da prova") },
            text = {
                OutlinedTextField(nome, { nome = it }, singleLine = true, placeholder = { Text("Ex.: Matemática — 1º bimestre") })
            },
            confirmButton = { TextButton(onClick = { Historico.renomearProva(prova, nome); renomeando = null }) { Text("Salvar") } },
            dismissButton = { TextButton(onClick = { renomeando = null }) { Text("Cancelar") } },
        )
    }
}

@Composable
private fun LinhaDoHistorico(r: Registro, abrir: () -> Unit) {
    val d = r.dados
    Row(Modifier.fillMaxWidth().clickable(onClick = abrir).padding(horizontal = 16.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(d.nome ?: "Sem nome", fontWeight = FontWeight.Medium, maxLines = 1, overflow = TextOverflow.Ellipsis)
            val avisos = listOfNotNull(
                "conferir".takeIf { r.duvidosas.isNotEmpty() },
                "abertas sem nota".takeIf { r.resultado.abertasPendentes },
            )
            Row {
                Text("versão ${d.versao} · ${DIA_HORA.format(Date(r.quando))}", color = Cores.suave, fontSize = 13.sp)
                if (avisos.isNotEmpty()) Text(" · ${avisos.joinToString(", ")}", color = Cores.terracota, fontSize = 13.sp)
            }
        }
        Spacer(Modifier.width(12.dp))
        Text(nota(r.resultado.nota), fontFamily = Serifa, fontWeight = FontWeight.SemiBold, fontSize = 22.sp, color = Cores.verdeEscuro)
    }
}

@Composable
private fun DetalheDoHistorico(r: Registro, voltar: () -> Unit) {
    val folha = remember(r.id, r.quando) { Historico.folha(r) }
    var apagar by remember { mutableStateOf(false) }
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            TextButton(onClick = voltar) { Text("‹ Histórico") }
            Spacer(Modifier.weight(1f))
            Text("corrigida em ${DIA_HORA.format(Date(r.quando))}", color = Cores.suave, fontSize = 13.sp)
        }
        if (folha == null) {
            Text("A foto desta correção não está mais no celular.", color = Cores.terracota)
        } else {
            ResumoDaNota(folha)
            DetalhesDaFolha(folha)
        }
        OutlinedButton(onClick = { apagar = true }, modifier = Modifier.fillMaxWidth()) {
            Text("Apagar do histórico", color = Cores.terracota)
        }
    }
    if (apagar) {
        AlertDialog(
            onDismissRequest = { apagar = false },
            title = { Text("Apagar esta correção?") },
            text = { Text("Ela sai do histórico deste celular. Para ter a nota de novo, basta corrigir a prova outra vez.") },
            confirmButton = { TextButton(onClick = { apagar = false; Historico.apagar(r); voltar() }) { Text("Apagar", color = Cores.terracota) } },
            dismissButton = { TextButton(onClick = { apagar = false }) { Text("Cancelar") } },
        )
    }
}
