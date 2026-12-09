package com.nassikh.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        PythonBridge.init(applicationContext)
        setContent {
            MaterialTheme {
                Surface(Modifier.fillMaxSize()) { Screen() }
            }
        }
    }
}

@Composable
fun Screen() {
    var result by remember { mutableStateOf("جارٍ الاختبار...") }
    var input by remember { mutableStateOf("") }
    var echo by remember { mutableStateOf("") }

    LaunchedEffect(Unit) {
        result = withContext(Dispatchers.IO) {
            runCatching { PythonBridge.ping() }.getOrElse { "خطأ: ${it.message}" }
        }
    }

    Column(
        Modifier.fillMaxSize().padding(24.dp).verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Text("ناسخ — اختبار النواة", style = MaterialTheme.typography.headlineSmall)
        Text("حالة بايثون:", style = MaterialTheme.typography.titleMedium)
        Text(result, style = MaterialTheme.typography.bodyLarge)

        Spacer(Modifier.height(24.dp))
        Text("اختبار echo:", style = MaterialTheme.typography.titleMedium)
        OutlinedTextField(
            value = input,
            onValueChange = { input = it },
            label = { Text("اكتب نصًا") },
            modifier = Modifier.fillMaxWidth(),
        )
        Button(onClick = {
            echo = runCatching { PythonBridge.echo(input) }.getOrElse { "خطأ: ${it.message}" }
        }) { Text("أرسل إلى بايثون") }
        if (echo.isNotEmpty()) Text(echo)
    }
}
