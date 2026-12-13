// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.DocumentsContract
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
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
import androidx.compose.runtime.LaunchedEffect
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
    var provaAberta by rememberSaveable { mutableStateOf<String?>(null) }
    var vendoQuestoes by rememberSaveable { mutableStateOf(false) }
    val registro = aberto?.let { id -> Historico.registros.firstOrNull { it.id == id } }
    if (registro != null) {
        BackHandler { aberto = null }
        DetalheDoHistorico(registro, voltar = { aberto = null }, volta = if (provaAberta != null) "‹ Notas" else "‹ Histórico")
        return
    }
    val daProva = provaAberta?.let { pr -> Historico.registros.filter { it.prova == pr } }
    // ao trocar ou fechar a prova, a próxima abre nas notas (não nas questões)
    LaunchedEffect(provaAberta, daProva.isNullOrEmpty()) { if (daProva.isNullOrEmpty()) vendoQuestoes = false }
    if (!daProva.isNullOrEmpty()) {
        if (vendoQuestoes) {
            BackHandler { vendoQuestoes = false }
            QuestoesDaProva(provaAberta!!, daProva, voltar = { vendoQuestoes = false })
            return
        }
        BackHandler { provaAberta = null }
        NotasDaProva(
            provaAberta!!, daProva, voltar = { provaAberta = null }, abrir = { aberto = it },
            questoes = { vendoQuestoes = true },
        )
        return
    }
    var renomeando by remember { mutableStateOf<String?>(null) }

    val grupos = Historico.registros.groupBy { it.prova } // a ordem segue a correção mais recente
    if (grupos.isEmpty()) {
        Column(Modifier.fillMaxSize().padding(24.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("Histórico", style = MaterialTheme.typography.headlineSmall)
            Text("As correções feitas pela câmera ou pela galeria aparecem aqui.", color = Cores.suave)
            Text("Para trazer correções de outro aparelho, importe o histórico exportado.", color = Cores.suave)
            ExportarImportar(temRegistros = false)
        }
        return
    }
    LazyColumn(
        Modifier.fillMaxSize(),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(bottom = 4.dp)) {
                Text("Histórico", style = MaterialTheme.typography.headlineSmall, modifier = Modifier.weight(1f))
                ExportarImportar(temRegistros = true)
            }
        }
        for ((prova, lista) in grupos) {
            item(key = "prova-$prova") {
                Surface(
                    color = Cores.cartao, shape = MaterialTheme.shapes.small,
                    border = BorderStroke(1.dp, Cores.linha), modifier = Modifier.fillMaxWidth(),
                ) {
                    Column {
                        Row(Modifier.clickable { provaAberta = prova }.padding(start = 16.dp, end = 4.dp, top = 12.dp, bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f)) {
                                Text(nomeDaProva(prova, lista), style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                                val media = lista.map { it.resultado.nota }.average()
                                Text(
                                    "${lista.size} ${if (lista.size == 1) "prova" else "provas"} · média ${nota(media)} · ver notas ›",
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
                OutlinedTextField(nome, { nome = it }, singleLine = true, placeholder = { Text("Matemática — 1º bimestre") })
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
            NomeOuFoto(r)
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
fun DetalheDoHistorico(r: Registro, voltar: () -> Unit, volta: String) {
    val folha = remember(r.id, r.quando) { Historico.folha(r) }
    var apagar by remember { mutableStateOf(false) }
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            TextButton(onClick = voltar) { Text(volta) }
            Spacer(Modifier.weight(1f))
            Text("corrigida em ${DIA_HORA.format(Date(r.quando))}", color = Cores.suave, fontSize = 13.sp)
        }
        if (folha == null) {
            Text("A foto desta correção não está mais disponível.", color = Cores.terracota)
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
            text = { Text("A correção será removida do histórico deste aparelho.") },
            confirmButton = { TextButton(onClick = { apagar = false; Historico.apagar(r); voltar() }) { Text("Apagar", color = Cores.terracota) } },
            dismissButton = { TextButton(onClick = { apagar = false }) { Text("Cancelar") } },
        )
    }
}

/** Notas de uma prova em ordem alfabética, com a média, aviso de aluno repetido e a planilha. */
@Composable
private fun NotasDaProva(prova: String, lista: List<Registro>, voltar: () -> Unit, abrir: (String) -> Unit, questoes: () -> Unit) {
    val contexto = LocalContext.current
    val nomeProva = nomeDaProva(prova, lista)
    val repetidos = nomesRepetidos(lista)
    val ordenada = emOrdemDeNome(lista)
    LazyColumn(
        Modifier.fillMaxSize(),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                TextButton(onClick = voltar) { Text("‹ Histórico") }
                Text(nomeProva, style = MaterialTheme.typography.headlineSmall)
                val notas = lista.map { it.resultado.nota }
                Text(
                    "${lista.size} ${if (lista.size == 1) "aluno" else "alunos"} · média ${nota(notas.average())} · " +
                        "maior ${nota(notas.max())} · menor ${nota(notas.min())}",
                    color = Cores.suave,
                )
                if (repetidos.isNotEmpty()) {
                    Text("Há alunos com mais de uma correção, marcados abaixo. Apague as duplicadas.", color = Cores.terracota)
                }
                val semNome = lista.count { it.nome == null }
                if (semNome > 0) {
                    Text("$semNome ${if (semNome == 1) "folha" else "folhas"} sem nome.", color = Cores.terracota)
                }
                val pendentes = lista.count { it.resultado.abertasPendentes }
                if (pendentes > 0) {
                    Text("$pendentes ${if (pendentes == 1) "folha" else "folhas"} com questões abertas sem nota.", color = Cores.terracota)
                }
                Button(
                    onClick = { compartilharNotas(contexto, nomeProva, lista) },
                    colors = ButtonDefaults.buttonColors(containerColor = Cores.verdeFundo),
                    modifier = Modifier.padding(top = 4.dp),
                ) { Text("Exportar planilha de notas") }
                val estat = Historico.estatisticas(prova, lista)
                val conferir = estat.count { it.alertas.isNotEmpty() }
                val anuladas = Historico.anuladas[prova].orEmpty()
                OutlinedButton(onClick = questoes) {
                    Text(
                        "Questões: acertos e anulação" +
                            (if (conferir > 0) " · $conferir para conferir" else "") + " ›",
                    )
                }
                if (anuladas.isNotEmpty()) {
                    Text("Anuladas: ${anuladas.sorted().joinToString(", ")}.", color = Cores.suave)
                }
            }
        }
        item {
            Surface(
                color = Cores.cartao, shape = MaterialTheme.shapes.small,
                border = BorderStroke(1.dp, Cores.linha), modifier = Modifier.fillMaxWidth(),
            ) {
                Column {
                    for ((i, r) in ordenada.withIndex()) {
                        if (i > 0) HorizontalDivider(color = Cores.linha, modifier = Modifier.padding(start = 16.dp))
                        val repetido = r.nome?.let { chaveDoNome(it) in repetidos } == true
                        Row(
                            Modifier.fillMaxWidth().clickable { abrir(r.id) }.padding(horizontal = 16.dp, vertical = 10.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Column(Modifier.weight(1f)) {
                                NomeOuFoto(r)
                                val avisos = listOfNotNull(
                                    "corrigido mais de uma vez".takeIf { repetido },
                                    "abertas sem nota".takeIf { r.resultado.abertasPendentes },
                                )
                                Row {
                                    Text("versão ${r.dados.versao}", color = Cores.suave, fontSize = 13.sp)
                                    if (avisos.isNotEmpty()) Text(" · ${avisos.joinToString(", ")}", color = Cores.terracota, fontSize = 13.sp)
                                }
                            }
                            Spacer(Modifier.width(12.dp))
                            Text(nota(r.resultado.nota), fontFamily = Serifa, fontWeight = FontWeight.SemiBold, fontSize = 22.sp, color = Cores.verdeEscuro)
                        }
                    }
                }
            }
        }
    }
}

/** O nome do aluno; sem nome, a foto do que ele escreveu no campo "Aluno:" (se houver). */
@Composable
private fun NomeOuFoto(r: Registro) {
    val nome = r.nome
    if (nome != null) {
        Text(nome, fontWeight = FontWeight.Medium, maxLines = 1, overflow = TextOverflow.Ellipsis)
        return
    }
    val foto = remember(r.id) { Historico.fotoDoNome(r.id) }
    if (foto == null) {
        Text("Sem nome", fontWeight = FontWeight.Medium, color = Cores.suave)
    } else {
        Image(
            foto.asImageBitmap(), contentDescription = "Nome escrito pelo aluno",
            contentScale = ContentScale.FillWidth,
            modifier = Modifier.fillMaxWidth().aspectRatio(foto.width.toFloat() / foto.height),
        )
    }
}

/**
 * Levar o histórico para outro celular (ou guardar uma cópia): um arquivo JSON com as
 * correções, as fotos das folhas e os códigos das provas. Importar só acrescenta o que falta.
 */
@Composable
private fun ExportarImportar(temRegistros: Boolean) {
    val contexto = LocalContext.current
    val escopo = rememberCoroutineScope()
    var aviso by avisoDoArquivo  // fora do componente: a tela troca de "vazia" para a lista ao importar
    // Escolhe só a pasta; o nome do arquivo é do app. A pasta fica lembrada para a próxima vez.
    val exportar = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocumentTree()) { pasta ->
        if (pasta == null) return@rememberLauncherForActivityResult
        val texto = Historico.exportar()
        val nome = "hamming-historico-${ARQUIVO_HORA.format(Date())}.json"
        escopo.launch {
            aviso = withContext(Dispatchers.IO) {
                runCatching {
                    lembrarPasta(contexto, pasta)
                    val raiz = DocumentsContract.buildDocumentUriUsingTree(pasta, DocumentsContract.getTreeDocumentId(pasta))
                    val arquivo = DocumentsContract.createDocument(contexto.contentResolver, raiz, "application/json", nome)!!
                    contexto.contentResolver.openOutputStream(arquivo, "wt")!!.use { it.write(texto.toByteArray()) }
                    "Histórico salvo em ${nomeDaPasta(pasta)} ($nome). O arquivo contém gabaritos e códigos " +
                        "das provas: armazene-o em local seguro."
                }.getOrElse { "Não foi possível salvar o arquivo nessa pasta. Escolha outra." }
            }
        }
    }
    val importar = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        escopo.launch {
            val texto = withContext(Dispatchers.IO) {
                runCatching { contexto.contentResolver.openInputStream(uri)!!.use { it.readBytes().decodeToString() } }.getOrNull()
            }
            aviso = when {
                texto == null -> "Não foi possível abrir o arquivo."
                else -> try {
                    val n = Historico.importar(texto)
                    if (n == 0) "Nenhuma correção nova no arquivo." else "$n ${if (n == 1) "folha importada" else "folhas importadas"} para o histórico."
                } catch (e: IllegalArgumentException) {
                    e.message
                }
            }
        }
    }
    Row(horizontalArrangement = Arrangement.spacedBy(4.dp), verticalAlignment = Alignment.CenterVertically) {
        if (temRegistros) {
            IconButton(onClick = { exportar.launch(pastaLembrada(contexto)) }) {
                Icon(Icones.exportar, contentDescription = "Exportar o histórico", tint = Cores.verdeEscuro)
            }
            IconButton(onClick = { importar.launch(arrayOf("application/json", "text/plain", "application/octet-stream")) }) {
                Icon(Icones.importar, contentDescription = "Importar um histórico", tint = Cores.verdeEscuro)
            }
        } else {
            OutlinedButton(onClick = { importar.launch(arrayOf("application/json", "text/plain", "application/octet-stream")) }) {
                Text("Importar histórico")
            }
        }
    }
    aviso?.let { texto ->
        AlertDialog(
            onDismissRequest = { aviso = null },
            confirmButton = { TextButton(onClick = { aviso = null }) { Text("OK") } },
            text = { Text(texto) },
        )
    }
}

private val avisoDoArquivo = mutableStateOf<String?>(null)

private val ARQUIVO_HORA = SimpleDateFormat("yyyy-MM-dd-HHmm", Locale("pt", "BR"))

private const val PREF_PASTA = "pasta_exportacao"

private fun lembrarPasta(contexto: Context, pasta: Uri) {
    runCatching {
        contexto.contentResolver.takePersistableUriPermission(
            pasta, Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION,
        )
    }
    contexto.getSharedPreferences("hamming", Context.MODE_PRIVATE).edit().putString(PREF_PASTA, pasta.toString()).apply()
}

/** A última pasta usada, para o seletor já abrir nela (ou null). */
private fun pastaLembrada(contexto: Context): Uri? =
    contexto.getSharedPreferences("hamming", Context.MODE_PRIVATE).getString(PREF_PASTA, null)?.let(Uri::parse)

/** "Documents/Hamming" a partir de "primary:Documents/Hamming". */
private fun nomeDaPasta(pasta: Uri): String =
    DocumentsContract.getTreeDocumentId(pasta).substringAfter(':').ifEmpty { "pasta escolhida" }
