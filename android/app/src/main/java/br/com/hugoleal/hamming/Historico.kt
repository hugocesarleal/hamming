// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.os.Handler
import android.os.Looper
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import br.com.hugoleal.hamming.nucleo.Correcao
import br.com.hugoleal.hamming.nucleo.DadosFolha
import br.com.hugoleal.hamming.nucleo.EstatisticaQuestao
import br.com.hugoleal.hamming.nucleo.Estatisticas
import br.com.hugoleal.hamming.nucleo.FolhaCorrigidaDaProva
import br.com.hugoleal.hamming.nucleo.Json
import br.com.hugoleal.hamming.nucleo.Resultado
import br.com.hugoleal.hamming.nucleo.leitura.Ponto
import java.io.File
import java.security.MessageDigest
import org.json.JSONArray
import org.json.JSONObject

/** Uma folha corrigida, guardada no histórico. */
class Registro(
    /** Identifica a folha corrigida ([Historico.idDaFolha]): corrigir de novo a mesma substitui. */
    val id: String,
    val quando: Long,
    /** `prova_id` em hexadecimal. */
    val prova: String,
    val dados: DadosFolha,
    val respostas: String,
    val duvidosas: List<Int>,
    val escalaPrevia: Double,
    val bolhas: List<BolhaNaFoto>,
) {
    /** Nota com as correções à mão e as abertas já lançadas (estado do Compose: atualiza a tela). */
    val resultado: Resultado get() = Historico.resultado(id, prova, dados, respostas)

    /** Nome digitado pelo professor ou o que veio no QR. */
    val nome: String? get() = Historico.nomeDoAluno(id, dados.nome)
}

/**
 * Histórico de correções, no armazenamento privado do app:
 * `historico/historico.json` (registros e nomes das provas) e uma prévia em JPEG por folha.
 *
 * Guarda o gabarito decifrado de cada folha (para mostrar a correção depois sem pedir a
 * chave de novo). Nada sai do celular.
 */
object Historico {
    /** Mais recente primeiro. Só mexer na thread principal. */
    val registros = mutableStateListOf<Registro>()

    /** Nome que o professor deu a cada prova (`prova_id` → nome). */
    val nomesDasProvas = mutableStateMapOf<String, String>()

    /**
     * Nota de cada questão aberta, por folha (id da folha → fração de 0 a 1 por questão;
     * `null` = ainda sem nota). Fica separada do registro: ler a folha de novo não apaga.
     */
    val notasAbertas = mutableStateMapOf<String, List<Double?>>()

    /**
     * Respostas corrigidas à mão pelo professor (id da folha → linha → resposta), por cima
     * do que o leitor viu. Ficam mesmo se a folha for lida de novo: o papel é o mesmo.
     */
    val ajustes = mutableStateMapOf<String, Map<Int, Char>>()

    /** Nome do aluno digitado pelo professor (folhas sem nome no QR ou nome a corrigir). */
    val nomesDosAlunos = mutableStateMapOf<String, String>()

    /**
     * Questões anuladas depois da impressão (`prova_id` → números originais). Contam como
     * certas em todas as folhas da prova, inclusive nas corrigidas depois.
     */
    val anuladas = mutableStateMapOf<String, Set<Int>>()

    private var pasta: File? = null
    private val principal = Handler(Looper.getMainLooper())

    fun iniciar(contexto: Context) {
        if (pasta != null) return
        val p = File(contexto.filesDir, "historico").apply { mkdirs() }
        pasta = p
        val arquivo = File(p, "historico.json")
        if (!arquivo.exists()) return
        try {
            lerRaiz(JSONObject(arquivo.readText()), mesclar = false)
        } catch (e: Exception) {
            android.util.Log.e("Hamming", "histórico ilegível", e)
            // a próxima gravação sobrescreveria o arquivo: guarda uma cópia para não perder nada
            arquivo.copyTo(File(p, "historico-ilegivel-${System.currentTimeMillis()}.json"), overwrite = true)
        }
    }

    /** Lê o JSON do histórico. Com [mesclar], só acrescenta o que falta (importação). */
    private fun lerRaiz(raiz: JSONObject, mesclar: Boolean): Int {
        fun <V> por(mapa: MutableMap<String, V>, k: String, v: V) { if (!mesclar || k !in mapa) mapa[k] = v }
        raiz.optJSONObject("provas")?.let { provas ->
            for (k in provas.keys()) por(nomesDasProvas, k, provas.getString(k))
        }
        raiz.optJSONObject("ajustes")?.let { aj ->
            for (k in aj.keys()) {
                val o = aj.getJSONObject(k)
                por(ajustes, k, o.keys().asSequence().associate { it.toInt() to o.getString(it)[0] })
            }
        }
        raiz.optJSONObject("anuladas")?.let { an ->
            for (k in an.keys()) {
                val a = an.getJSONArray(k)
                por(anuladas, k, (0 until a.length()).map { a.getInt(it) }.toSet())
            }
        }
        raiz.optJSONObject("alunos")?.let { alunos ->
            for (k in alunos.keys()) por(nomesDosAlunos, k, alunos.getString(k))
        }
        raiz.optJSONObject("abertas")?.let { abertas ->
            for (k in abertas.keys()) {
                val a = abertas.getJSONArray(k)
                por(notasAbertas, k, (0 until a.length()).map { if (a.isNull(it)) null else a.getDouble(it) })
            }
        }
        val lista = raiz.optJSONArray("registros") ?: JSONArray()
        var novos = 0
        for (i in 0 until lista.length()) {
            val r = lerRegistro(lista.getJSONObject(i)) ?: continue
            if (!mesclar) { registros.add(r); continue }
            val atual = registros.firstOrNull { it.id == r.id }
            if (atual == null || atual.quando < r.quando) {
                registros.removeAll { it.id == r.id }
                registros.add(r)
                if (atual == null) novos++
            }
        }
        if (mesclar) registros.sortByDescending { it.quando }
        return novos
    }

    /**
     * Arquivo para levar o histórico a outro celular: as correções, as fotos das folhas e os
     * códigos das provas já digitados (`hamming-historico/1`, um JSON).
     */
    fun exportar(): String {
        val p = pasta ?: return "{}"
        val imagens = JSONObject()
        for (r in registros) {
            for (nome in listOf("${r.id}.jpg", "${r.id}-nome.jpg")) {
                val f = File(p, nome)
                if (f.isFile) imagens.put(nome, android.util.Base64.encodeToString(f.readBytes(), android.util.Base64.NO_WRAP))
            }
        }
        return JSONObject().apply {
            put("formato", FORMATO_EXPORTACAO)
            put("exportado_em", System.currentTimeMillis())
            put("historico", raizJson())
            put("imagens", imagens)
            put("chaves", JSONObject(Chaves.todas()))
        }.toString()
    }

    /** Traz um arquivo de [exportar]: acrescenta o que falta, sem duplicar. Na thread principal. */
    fun importar(texto: String): Int {
        val p = pasta ?: return 0
        val raiz = try { JSONObject(texto) } catch (e: Exception) { throw IllegalArgumentException("O arquivo não é um histórico do Hamming.") }
        if (raiz.optString("formato") != FORMATO_EXPORTACAO) throw IllegalArgumentException("O arquivo não é um histórico do Hamming.")
        raiz.optJSONObject("imagens")?.let { imgs ->
            for (nome in imgs.keys()) {
                if (!Regex("[0-9a-f]+(-nome)?\\.jpg").matches(nome)) continue // só nomes do próprio Hamming
                val f = File(p, nome)
                if (!f.exists()) runCatching { f.writeBytes(android.util.Base64.decode(imgs.getString(nome), android.util.Base64.NO_WRAP)) }
            }
        }
        raiz.optJSONObject("chaves")?.let { c -> Chaves.importar(c.keys().asSequence().associateWith { c.getString(it) }) }
        val novos = lerRaiz(raiz.optJSONObject("historico") ?: JSONObject(), mesclar = true)
        salvar()
        return novos
    }

    const val FORMATO_EXPORTACAO = "hamming-historico/1"

    /**
     * Folha com o nome do aluno impresso é única: o id vem do QR e corrigir de novo substitui.
     * Sem nome, todas as cópias de uma versão têm o mesmo QR: o id vem também da foto, e só a
     * mesma foto corrigida de novo substitui.
     */
    fun idDaFolha(textoQr: String, dados: DadosFolha, pixels: ByteArray): String {
        val md = MessageDigest.getInstance("SHA-256")
        md.update(textoQr.toByteArray())
        if (dados.nome.isNullOrBlank()) md.update(pixels)
        return md.digest().take(12).joinToString("") { "%02x".format(it) }
    }

    /** Guarda uma correção (pode ser chamado fora da thread principal). */
    fun registrar(folha: FolhaCorrigida) {
        val p = pasta ?: return
        val r = Registro(
            folha.idFolha, System.currentTimeMillis(), folha.prova, folha.dados,
            folha.respostas, folha.duvidosas, folha.escalaPrevia, folha.bolhas,
        )
        File(p, "${r.id}.jpg").outputStream().use { folha.previa.compress(Bitmap.CompressFormat.JPEG, 80, it) }
        // foto só do bloco: mantém o recorte do nome de uma leitura anterior, se houver
        folha.fotoNome?.let { b -> File(p, "${r.id}-nome.jpg").outputStream().use { b.compress(Bitmap.CompressFormat.JPEG, 85, it) } }
        principal.post {
            registros.removeAll { it.id == r.id }
            registros.add(0, r)
            salvar()
        }
    }

    /** Respostas da folha com as correções à mão aplicadas. */
    fun respostas(id: String, lidas: String): String {
        val aj = ajustes[id] ?: return lidas
        val c = lidas.toCharArray()
        for ((i, v) in aj) if (i in c.indices) c[i] = v
        return String(c)
    }

    /** Corrige à mão a resposta da linha `i` (ou desfaz, se for igual à lida). Thread principal. */
    fun ajustar(id: String, lidas: String, i: Int, resposta: Char) {
        val atual = (ajustes[id] ?: emptyMap()).toMutableMap()
        if (lidas.getOrNull(i) == resposta) atual.remove(i) else atual[i] = resposta
        if (atual.isEmpty()) ajustes.remove(id) else ajustes[id] = atual
        salvar()
    }

    fun nomeDoAluno(id: String, doQr: String?): String? = nomesDosAlunos[id] ?: doQr

    fun renomearAluno(id: String, nome: String) {
        if (nome.isBlank()) nomesDosAlunos.remove(id) else nomesDosAlunos[id] = nome.trim()
        salvar()
    }

    fun fotoDoNome(id: String): Bitmap? =
        pasta?.let { File(it, "$id-nome.jpg") }?.takeIf { it.exists() }?.let { BitmapFactory.decodeFile(it.path) }

    /** Nota da folha, com as correções à mão e as abertas já lançadas (sem nota contam 0). */
    fun resultado(id: String, prova: String, dados: DadosFolha, lidas: String): Resultado {
        val respostas = respostas(id, lidas)
        val anuladas = anuladas[prova].orEmpty()
        val n = dados.abertas?.size ?: 0
        val notas = notasAbertas[id]
        if (n == 0 || notas == null || notas.size != n) return Correcao.corrigir(dados, respostas, anuladas)
        val r = Correcao.corrigir(dados, respostas, anuladas, notas.map { it ?: 0.0 })
        return if (notas.any { it == null }) r.copy(abertasPendentes = true) else r
    }

    /** Anula (ou desfaz a anulação de) uma questão fechada da prova. Thread principal. */
    fun anular(prova: String, original: Int, anular: Boolean) {
        val atual = anuladas[prova].orEmpty()
        val novo = if (anular) atual + original else atual - original
        if (novo.isEmpty()) anuladas.remove(prova) else anuladas[prova] = novo
        salvar()
    }

    /** Estatísticas por questão das folhas corrigidas de uma prova. */
    fun estatisticas(prova: String, lista: List<Registro>): List<EstatisticaQuestao> =
        Estatisticas.porQuestao(
            lista.map { FolhaCorrigidaDaProva(it.dados, it.resultado, notasAbertas[it.id]) },
            anuladas[prova].orEmpty(),
        )

    /** Lança (ou limpa, com `null`) a nota da questão aberta `j` da folha. Thread principal. */
    fun lancarAberta(id: String, quantas: Int, j: Int, fracao: Double?) {
        val atual = (notasAbertas[id]?.takeIf { it.size == quantas } ?: List(quantas) { null }).toMutableList()
        atual[j] = fracao
        notasAbertas[id] = atual
        salvar()
    }

    fun apagar(r: Registro) {
        notasAbertas.remove(r.id)
        ajustes.remove(r.id)
        nomesDosAlunos.remove(r.id)
        registros.removeAll { it.id == r.id }
        pasta?.let { File(it, "${r.id}.jpg").delete(); File(it, "${r.id}-nome.jpg").delete() }
        salvar()
    }

    fun renomearProva(prova: String, nome: String) {
        if (nome.isBlank()) nomesDasProvas.remove(prova) else nomesDasProvas[prova] = nome.trim()
        salvar()
    }

    fun previa(r: Registro): Bitmap? = pasta?.let { BitmapFactory.decodeFile(File(it, "${r.id}.jpg").path) }

    /** Monta de novo a folha corrigida, para mostrar com as mesmas telas da correção. */
    fun folha(r: Registro): FolhaCorrigida? {
        val bmp = previa(r) ?: return null
        return FolhaCorrigida(bmp, r.escalaPrevia, r.dados, r.respostas, r.duvidosas, r.resultado, r.bolhas, r.prova, r.id, fotoDoNome(r.id))
    }

    private fun salvar() {
        val p = pasta ?: return
        val tmp = File(p, "historico.json.tmp")
        tmp.writeText(raizJson().toString())
        tmp.renameTo(File(p, "historico.json"))
    }

    private fun raizJson(): JSONObject {
        val raiz = JSONObject()
        raiz.put("versao", 1)
        raiz.put("provas", JSONObject(nomesDasProvas.toMap()))
        raiz.put("ajustes", JSONObject().apply {
            for ((k, v) in ajustes) put(k, JSONObject().apply { for ((i, c) in v) put(i.toString(), c.toString()) })
        })
        raiz.put("alunos", JSONObject(nomesDosAlunos.toMap()))
        raiz.put("anuladas", JSONObject().apply { for ((k, v) in anuladas) put(k, JSONArray(v.sorted())) })
        raiz.put("abertas", JSONObject().apply {
            for ((k, v) in notasAbertas) put(k, JSONArray(v.map { it ?: JSONObject.NULL }))
        })
        raiz.put("registros", JSONArray(registros.map { escreverRegistro(it) }))
        return raiz
    }

    private fun escreverRegistro(r: Registro) = JSONObject().apply {
        put("id", r.id)
        put("quando", r.quando)
        put("prova", r.prova)
        put("dados", dadosParaJson(r.dados))
        put("respostas", r.respostas)
        put("duvidosas", JSONArray(r.duvidosas))
        put("escala", r.escalaPrevia)
        put("bolhas", JSONArray(r.bolhas.map { b -> JSONArray(listOf(b.centro.x, b.centro.y, b.raio, if (b.marcada) 1 else 0)) }))
    }

    private fun lerRegistro(o: JSONObject): Registro? = try {
        val bolhas = o.getJSONArray("bolhas")
        val duvidosas = o.getJSONArray("duvidosas")
        @Suppress("UNCHECKED_CAST")
        Registro(
            id = o.getString("id"),
            quando = o.getLong("quando"),
            prova = o.getString("prova"),
            dados = DadosFolha.deJson(Json.ler(o.getJSONObject("dados").toString()) as Map<String, Any?>),
            respostas = o.getString("respostas"),
            duvidosas = (0 until duvidosas.length()).map { duvidosas.getInt(it) },
            escalaPrevia = o.getDouble("escala"),
            bolhas = (0 until bolhas.length()).map {
                val b = bolhas.getJSONArray(it)
                BolhaNaFoto(Ponto(b.getDouble(0), b.getDouble(1)), b.getDouble(2), b.getInt(3) == 1)
            },
        )
    } catch (e: Exception) {
        android.util.Log.w("Hamming", "registro ilegível", e)
        null
    }

    /** O mesmo JSON do QR (spec/formato-qr.md), para ler de volta com [DadosFolha.deJson]. */
    private fun dadosParaJson(d: DadosFolha) = JSONObject().apply {
        put("v", d.versao)
        put("q", d.questoes)
        put("a", d.alternativas)
        put("g", d.gabarito)
        put("o", JSONArray(d.ordemOriginal))
        put("m", d.notaMaxima)
        d.pesos?.let { put("p", JSONArray(it)) }
        d.nome?.let { put("n", it) }
        d.turma?.let { put("t", it) }
        d.tiposLinha?.let { put("r", it) }
        d.linhasPorQuestao?.let { put("u", JSONArray(it)) }
        d.abertas?.let { put("d", JSONArray(it)) }
    }
}
