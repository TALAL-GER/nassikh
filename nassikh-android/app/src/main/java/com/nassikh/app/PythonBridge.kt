package com.nassikh.app

import android.content.Context
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File

object PythonBridge {
    fun init(context: Context) { if (!Python.isStarted()) Python.start(AndroidPlatform(context)) }

    private fun <T> withDb(context: Context, action: (PyObject) -> T): T {
        val dbModule = Python.getInstance().getModule("core.db")
        val connection = dbModule.callAttr("open_db", File(context.filesDir, "knowledge.db").absolutePath)
        return try {
            action(connection)
        } finally {
            dbModule.callAttr("close_db", connection)
        }
    }

    private fun value(map: Map<PyObject, PyObject>, key: String): String =
        map[PyObject.fromJava(key)]?.toString() ?: ""

    fun getFolders(context: Context): List<Map<String, Any>> = withDb(context) { connection ->
        val rows = Python.getInstance().getModule("core.db")
            .callAttr("list_folders", connection).asList()
        rows.map { row ->
            val map = row.asMap()
            mapOf("id" to (map[PyObject.fromJava("id")]?.toInt() ?: 0), "name" to value(map, "name"))
        }
    }

    fun addFolder(context: Context, name: String): Boolean = withDb(context) { connection ->
        Python.getInstance().getModule("core.db")
            .callAttr("create_folder", connection, name).toString() != "None"
    }

    fun addText(context: Context, text: String, folderId: Int, source: String = "manual"): String =
        withDb(context) { connection ->
            Python.getInstance().getModule("core.api")
                .callAttr("add_text", connection, folderId, text, source).toString()
        }

    fun search(context: Context, query: String): List<Map<String, String>> = withDb(context) { connection ->
        val rows = Python.getInstance().getModule("core.api")
            .callAttr("search_hybrid", connection, query).asList()
        rows.map { row ->
            val map = row.asMap()
            mapOf(
                "id" to value(map, "id"),
                "title" to value(map, "title"),
                "snippet" to value(map, "snippet"),
                "folder_name" to value(map, "folder_name")
            )
        }
    }

    fun getFullDocument(context: Context, docId: String): Map<String, String> = withDb(context) { connection ->
        val result = Python.getInstance().getModule("core.api")
            .callAttr("get_full_document", connection, docId.toInt())
        if (result.toString() == "None") return@withDb emptyMap()
        val map = result.asMap()
        mapOf(
            "id" to value(map, "id"),
            "title" to value(map, "title"),
            "content" to value(map, "content"),
            "folder_name" to value(map, "folder_name")
        )
    }

    fun updateDocument(context: Context, docId: String, text: String, title: String): String =
        withDb(context) { connection ->
            Python.getInstance().getModule("core.api")
                .callAttr("update_text", connection, docId.toInt(), text, title).toString()
        }

    fun deleteDocument(context: Context, docId: String): Boolean = withDb(context) { connection ->
        Python.getInstance().getModule("core.api")
            .callAttr("remove_document", connection, docId.toInt()).toString() == "True"
    }

    fun exportLibrary(context: Context): String = withDb(context) { connection ->
        Python.getInstance().getModule("core.api")
            .callAttr("export_library", connection).toString()
    }

    fun exportFolder(context: Context, folderId: Int, format: String): String = withDb(context) { connection ->
        Python.getInstance().getModule("core.api")
            .callAttr("export_folder", connection, folderId, format).toString()
    }

    fun importLibrary(context: Context, backupText: String): String = withDb(context) { connection ->
        Python.getInstance().getModule("core.api")
            .callAttr("import_library", connection, backupText).toString()
    }

    fun extractTextFromFile(context: Context, filePath: String): String =
        Python.getInstance().getModule("core.ingest").callAttr("from_any", filePath).toString()
}
