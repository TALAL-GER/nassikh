package com.nassikh.app

import android.content.Context
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File

object PythonBridge {
    fun init(context: Context) { if (!Python.isStarted()) Python.start(AndroidPlatform(context)) }
    private fun db(context: Context): PyObject = Python.getInstance().getModule("core.db").callAttr("open_db", File(context.filesDir, "knowledge.db").absolutePath)
    private fun value(map: Map<PyObject, PyObject>, key: String): String = map[PyObject.fromJava(key)]?.toString() ?: ""

    fun getFolders(context: Context): List<Map<String, Any>> {
        val rows = Python.getInstance().getModule("core.db").callAttr("list_folders", db(context)).asList()
        return rows.map { row -> val m=row.asMap(); mapOf("id" to (m[PyObject.fromJava("id")]?.toInt() ?: 0), "name" to value(m,"name")) }
    }
    fun addFolder(context: Context, name: String): Boolean = Python.getInstance().getModule("core.db").callAttr("create_folder", db(context), name).toString() != "None"
    fun addText(context: Context, text: String, folderId: Int, source: String = "manual"): String = Python.getInstance().getModule("core.api").callAttr("add_text", db(context), folderId, text, source).toString()
    fun search(context: Context, query: String): List<Map<String, String>> {
        val rows = Python.getInstance().getModule("core.api").callAttr("search_hybrid", db(context), query).asList()
        return rows.map { row -> val m=row.asMap(); mapOf("id" to value(m,"id"), "title" to value(m,"title"), "snippet" to value(m,"snippet"), "folder_name" to value(m,"folder_name")) }
    }
    fun getFullDocument(context: Context, docId: String): Map<String, String> {
        val result = Python.getInstance().getModule("core.api").callAttr("get_full_document", db(context), docId.toInt())
        if (result.toString() == "None") return emptyMap()
        val m=result.asMap(); return mapOf("id" to value(m,"id"), "title" to value(m,"title"), "content" to value(m,"content"), "folder_name" to value(m,"folder_name"))
    }
    fun updateDocument(context: Context, docId: String, text: String, title: String): String = Python.getInstance().getModule("core.api").callAttr("update_text", db(context), docId.toInt(), text, title).toString()
    fun deleteDocument(context: Context, docId: String): Boolean = Python.getInstance().getModule("core.api").callAttr("remove_document", db(context), docId.toInt()).toString() == "True"
    fun exportLibrary(context: Context): String = Python.getInstance().getModule("core.api").callAttr("export_library", db(context)).toString()

    fun importLibrary(context: Context, backupText: String): String {
        val result = Python.getInstance().getModule("core.api").callAttr("import_library", db(context), backupText)
        return result.toString()
    }

    fun extractTextFromFile(context: Context, filePath: String): String = Python.getInstance().getModule("core.ingest").callAttr("from_any", filePath).toString()
}
