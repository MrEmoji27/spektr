package dev.spektr

import android.content.Context
import android.graphics.Typeface
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.setValue
import androidx.core.provider.FontRequest
import androidx.core.provider.FontsContractCompat
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

/**
 * Free fonts from Google Fonts, fetched on the user's pick through Google Play services' font
 * provider (Android's own downloadable fonts), then kept as a file in the app's folder so the
 * stage draws them offline and at once. The list is assets/fonts/google-fonts.tsv, built by
 * tools/build_google_fonts.py from the google/fonts repository. Every family there is OFL,
 * Apache 2.0 or Ubuntu Font Licence: free to use. The app ships none of them; the user's device
 * asks Google for the one picked, by name, and nothing else.
 */
object GoogleFonts {
    class Family(val name: String, val category: String, val licence: String, val scripts: List<String>) {
        val key: String get() = PREFIX + name
        val mono: Boolean get() = category == "monospace"
    }

    const val PREFIX = "gf:"
    private const val PROVIDER = "com.google.android.gms.fonts"
    private const val PROVIDER_PACKAGE = "com.google.android.gms"

    @Volatile private var all: List<Family>? = null

    /** Bumped when a font is fetched or forgotten: the sheet reads it to list them again. */
    var tick by mutableIntStateOf(0)

    /** Every family offered, by name. Read once from the assets. */
    fun list(context: Context): List<Family> = all ?: synchronized(this) {
        all ?: context.assets.open("fonts/google-fonts.tsv").bufferedReader().useLines { lines ->
            lines.filter { it.isNotBlank() && !it.startsWith("#") }.mapNotNull { line ->
                val f = line.split('\t')
                if (f.size < 4) null else Family(f[0], f[1], f[2], f[3].split(',').filter { it.isNotEmpty() })
            }.toList()
        }.also { all = it }
    }

    private fun folder(context: Context) = File(context.filesDir, "fonts").apply { mkdirs() }

    /** The file a family is kept in once fetched; the name keeps only safe letters. */
    fun file(context: Context, name: String): File =
        File(folder(context), name.replace(Regex("[^A-Za-z0-9 _-]"), "_") + ".ttf")

    fun has(context: Context, name: String): Boolean = file(context, name).isFile

    /** The fetched families, by name, newest first. */
    fun fetched(context: Context): List<String> =
        (folder(context).listFiles { f -> f.extension == "ttf" } ?: emptyArray())
            .sortedByDescending { it.lastModified() }.map { it.nameWithoutExtension }

    /** The typeface for a fetched family; the default when the file is gone or broken. */
    fun typeface(context: Context, name: String): Typeface =
        runCatching { Typeface.createFromFile(file(context, name)) }.getOrDefault(Typeface.DEFAULT)

    /** Delete a fetched font. Every mode drawing in it goes back to its own default; the sheet lists again. */
    fun remove(context: Context, name: String) {
        val key = PREFIX + name
        EngineManager.dropStageFont(key)
        file(context, name).delete()
        tick++
    }

    /**
     * Ask the provider for [name] at its regular weight, copy the file it gives into the app's
     * folder. Null when it worked, else a short reason for the user. Blocks on the network: runs
     * on the IO dispatcher.
     */
    suspend fun fetch(context: Context, name: String): String? = withContext(Dispatchers.IO) {
        runCatching {
            val request = FontRequest(PROVIDER, PROVIDER_PACKAGE, "name=$name&weight=400&besteffort=true",
                R.array.com_google_android_gms_fonts_certs)
            val result = FontsContractCompat.fetchFonts(context, null, request)
            if (result.statusCode != FontsContractCompat.FontFamilyResult.STATUS_OK)
                return@runCatching "Google Play services could not be reached"
            val font = result.fonts.filter { it.resultCode == 0 }
                .minByOrNull { (if (it.isItalic) 1000 else 0) + kotlin.math.abs(it.weight - 400) }
                ?: return@runCatching "no such font at Google"
            val dest = file(context, name)
            val tmp = File(dest.path + ".part")
            context.contentResolver.openInputStream(font.uri)?.use { input ->
                tmp.outputStream().use { input.copyTo(it) }
            } ?: return@runCatching "the font file could not be read"
            if (runCatching { Typeface.createFromFile(tmp) }.getOrNull() == null || tmp.length() < 1000) {
                tmp.delete()
                return@runCatching "the font file is broken"
            }
            if (!tmp.renameTo(dest)) { tmp.delete(); return@runCatching "could not save the font" }
            null
        }.getOrElse { "no connection" }
    }
}
