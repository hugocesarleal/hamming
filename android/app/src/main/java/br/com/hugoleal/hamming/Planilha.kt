// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming

import android.content.Context
import android.content.Intent
import br.com.hugoleal.hamming.nucleo.EstatisticaQuestao
import androidx.core.content.FileProvider
import java.io.File
import java.text.Collator
import java.text.Normalizer
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

private val BR = Locale("pt", "BR")

/** Ordem alfabética do português (acentos e maiúsculas não atrapalham); sem nome vai para o fim. */
fun emOrdemDeNome(lista: List<Registro>): List<Registro> {
    val colacao = Collator.getInstance(BR).apply { strength = Collator.PRIMARY }
    return lista.sortedWith(compareBy<Registro> { it.nome == null }.thenComparator { a, b ->
        colacao.compare(a.nome ?: "", b.nome ?: "")
    }.thenBy { it.dados.versao })
}

/** Chave para achar o mesmo aluno corrigido mais de uma vez (sem acentos nem maiúsculas). */
fun chaveDoNome(nome: String): String =
    Normalizer.normalize(nome, Normalizer.Form.NFD).replace(Regex("\\p{M}"), "").lowercase(BR).trim().replace(Regex("\\s+"), " ")

/** Nomes que aparecem em mais de uma correção da mesma prova. */
fun nomesRepetidos(lista: List<Registro>): Set<String> =
    lista.mapNotNull { it.nome?.let(::chaveDoNome) }.groupingBy { it }.eachCount().filterValues { it > 1 }.keys

/**
 * Planilha das notas de uma prova (CSV com ";" e vírgula decimal, como o Excel e o
 * Google Planilhas em português abrem direto).
 */
fun planilhaDeNotas(lista: List<Registro>): String {
    val dataHora = SimpleDateFormat("dd/MM/yyyy HH:mm", BR)
    fun campo(v: String) = if (v.any { it == ';' || it == '"' || it == '\n' }) "\"" + v.replace("\"", "\"\"") + "\"" else v
    fun num(v: Double) = "%.2f".format(BR, v)
    val linhas = mutableListOf(
        listOf("Aluno", "Turma", "Versão", "Nota", "Nota máxima", "Linhas certas", "Linhas", "Abertas sem nota", "Ajuste manual", "Corrigida em"),
    )
    for (r in emOrdemDeNome(lista)) {
        val res = r.resultado
        linhas += listOf(
            r.nome ?: "(sem nome)", r.dados.turma ?: "", r.dados.versao.toString(), num(res.nota), num(r.dados.notaMaxima),
            res.acertos.toString(), r.dados.questoes.toString(), if (res.abertasPendentes) "sim" else "não",
            if (Historico.ajustes[r.id].isNullOrEmpty()) "não" else "sim", dataHora.format(Date(r.quando)),
        )
    }
    return linhas.joinToString("\r\n") { l -> l.joinToString(";") { campo(it) } } + "\r\n"
}

/** Grava a planilha e abre o "Compartilhar" do Android (e-mail, Drive, WhatsApp…). */
fun compartilharNotas(contexto: Context, nomeProva: String, lista: List<Registro>) =
    compartilharPlanilha(contexto, "notas", "Notas", nomeProva, planilhaDeNotas(lista))

/** Planilha com o desempenho da turma em cada questão (numeração original). */
fun planilhaDeQuestoes(estat: List<EstatisticaQuestao>): String {
    fun num(v: Double) = "%.2f".format(BR, v)
    val linhas = mutableListOf(
        listOf("Questão", "Tipo", "Peso", "Anulada", "Folhas", "Acerto (%)", "Certas", "Em parte", "Erradas", "Em branco", "Duas marcadas", "Discriminação", "Para conferir"),
    )
    for (q in estat) {
        linhas += listOf(
            q.original.toString(), if (q.aberta) "aberta" else "fechada", num(q.peso), if (q.anulada) "sim" else "não",
            q.folhas.toString(), if (q.folhas == 0) "" else num(q.acerto * 100), q.certas.toString(), q.parciais.toString(),
            q.erradas.toString(), q.brancos.toString(), q.duplas.toString(), q.discriminacao?.let { num(it) } ?: "",
            q.alertas.joinToString(" / ") { it.texto },
        )
    }
    return linhas.joinToString("\r\n") { l -> l.joinToString(";") } + "\r\n"
}

fun compartilharQuestoes(contexto: Context, nomeProva: String, estat: List<EstatisticaQuestao>) =
    compartilharPlanilha(contexto, "questoes", "Questões", nomeProva, planilhaDeQuestoes(estat))

private fun compartilharPlanilha(contexto: Context, prefixo: String, titulo: String, nomeProva: String, csv: String) {
    val pasta = File(contexto.cacheDir, "planilhas").apply { mkdirs() }
    val base = Normalizer.normalize(nomeProva, Normalizer.Form.NFD).replace(Regex("\\p{M}"), "")
        .replace(Regex("[^A-Za-z0-9]+"), "-").trim('-').take(60).ifEmpty { "prova" }
    val arquivo = File(pasta, "$prefixo-$base.csv")
    // BOM: o Excel só reconhece os acentos com ele
    arquivo.writeBytes(byteArrayOf(0xEF.toByte(), 0xBB.toByte(), 0xBF.toByte()) + csv.toByteArray(Charsets.UTF_8))
    val uri = FileProvider.getUriForFile(contexto, "${contexto.packageName}.arquivos", arquivo)
    val envio = Intent(Intent.ACTION_SEND).apply {
        type = "text/csv"
        putExtra(Intent.EXTRA_STREAM, uri)
        putExtra(Intent.EXTRA_SUBJECT, "$titulo — $nomeProva")
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
    contexto.startActivity(Intent.createChooser(envio, "Enviar planilha"))
}
