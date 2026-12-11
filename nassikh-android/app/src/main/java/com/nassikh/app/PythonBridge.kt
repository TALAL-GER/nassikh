package com.nassikh.app

import android.content.Context
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File

object PythonBridge {
    fun init(context: Context) {
        if (!Python.isStarted()) {
            Python.start(AndroidPlatform(context))
        }
    }

    private fun getDbPath(context: Context): String {
        return File(context.filesDir, "knowledge.db").absolutePath
    }

    fun getFolders(context: Context): List<Map<String, Any>> {
        val py = Python.getInstance()
        val dbModule = py.getModule("core.db")
        val db = dbModule.callAttr("open_db", getDbPath(context))
        
        val folders = dbModule.callAttr("list_folders", db).asList()
        return folders.map { obj ->
            val map = obj.asMap()
            mapOf(
                "id" to (map[PyObject.fromJava("id")]?.toInt() ?: 0),
                "name" to (map[PyObject.fromJava("name")]?.toString() ?: "")
            )
        }
    }

    fun addFolder(context: Context, name: String): Boolean {
        val py = Python.getInstance()
        val dbModule = py.getModule("core.db")
        val db = dbModule.callAttr("open_db", getDbPath(context))
        val result = dbModule.callAttr("create_folder", db, name)
        return result != null && result.toString() != "None"
    }

    fun addText(context: Context, text: String, folderId: Int, source: String = "android"): Boolean {
        val py = Python.getInstance()
        val dbModule = py.getModule("core.db")
        val db = dbModule.callAttr("open_db", getDbPath(context))
        val result = dbModule.callAttr("add_document", db, folderId, text, source)
        return result != null && result.toString() != "None"
    }

    fun search(context: Context, query: String): List<Map<String, String>> {
        val py = Python.getInstance()
        val dbModule = py.getModule("core.db")
        val db = dbModule.callAttr("open_db", getDbPath(context))
        
        val hybridModule = py.getModule("core.hybrid")
        val results = hybridModule.callAttr("search_hybrid", db, query).asList()
        
        return results.map { obj ->
            val map = obj.asMap()
            mapOf(
                "id" to (map[PyObject.fromJava("id")]?.toString() ?: ""),
                "title" to (map[PyObject.fromJava("title")]?.toString() ?: ""),
                "snippet" to (map[PyObject.fromJava("snippet")]?.toString() ?: "")
            )
        }
    }

    // دالة جديدة: جلب النص كاملاً
    fun getFullDocument(context: Context, docId: String): Map<String, String> {
        val py = Python.getInstance()
        val dbModule = py.getModule("core.db")
        val apiModule = py.getModule("core.api")
        val db = dbModule.callAttr("open_db", getDbPath(context))
        
        val result = apiModule.callAttr("get_full_document", db, docId.toInt())
        if (result == null || result.toString() == "None") return emptyMap()
        
        val map = result.asMap()
        return mapOf(
            "title" to (map[PyObject.fromJava("title")]?.toString() ?: ""),
            "content" to (map[PyObject.fromJava("content")]?.toString() ?: ""),
            "folder_name" to (map[PyObject.fromJava("folder_name")]?.toString() ?: "")
        )
    }

    // دالة جديدة: استخراج النص من ملف
    fun extractTextFromFile(context: Context, filePath: String): String {
        val py = Python.getInstance()
        val ingestModule = py.getModule("core.ingest")
        val result = ingestModule.callAttr("from_any", filePath)
        return result?.toString() ?: ""
    }
}
