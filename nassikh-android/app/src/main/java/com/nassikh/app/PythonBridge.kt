package com.nassikh.app

import android.content.Context
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform

object PythonBridge {
    fun init(context: Context) {
        if (!Python.isStarted()) {
            Python.start(AndroidPlatform(context))
        }
    }

    fun ping(): String {
        val py = Python.getInstance()
        return py.getModule("core.bridge")
            .callAttr("ping")
            .toString()
    }

    fun echo(text: String): String {
        val py = Python.getInstance()
        return py.getModule("core.bridge")
            .callAttr("echo", text)
            .toString()
    }
}
