package com.nassikh.app

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Share
import androidx.compose.material.icons.filled.UploadFile
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        PythonBridge.init(applicationContext)
        setContent {
            MaterialTheme {
                MainScreen()
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MainScreen() {
    var selectedTab by remember { mutableIntStateOf(0) }
    
    Scaffold(
        topBar = { TopAppBar(title = { Text("ناسخ - قاعدة المعرفة") }) },
        bottomBar = {
            NavigationBar {
                NavigationBarItem(selected = selectedTab == 0, onClick = { selectedTab = 0 }, icon = { Icon(Icons.Default.Search, contentDescription = null) }, label = { Text("البحث") })
                NavigationBarItem(selected = selectedTab == 1, onClick = { selectedTab = 1 }, icon = { Icon(Icons.Default.Add, contentDescription = null) }, label = { Text("إضافة") })
                NavigationBarItem(selected = selectedTab == 2, onClick = { selectedTab = 2 }, icon = { Icon(Icons.Default.Settings, contentDescription = null) }, label = { Text("الضبط") })
            }
        }
    ) { padding ->
        Box(Modifier.padding(padding)) {
            when (selectedTab) {
                0 -> SearchScreen()
                1 -> AddScreen()
                2 -> SettingsScreen()
            }
        }
    }
}

// ═══════════════════════════ شاشة البحث ═══════════════════════════
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SearchScreen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var query by remember { mutableStateOf("") }
    var results by remember { mutableStateOf<List<Map<String, String>>>(emptyList()) }
    var isLoading by remember { mutableStateOf(false) }
    
    // حالة نافذة العرض الكامل
    var selectedDoc by remember { mutableStateOf<Map<String, String>?>(null) }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        OutlinedTextField(
            value = query,
            onValueChange = {
                query = it
                if (it.length > 2) {
                    isLoading = true
                    scope.launch {
                        results = withContext(Dispatchers.IO) { PythonBridge.search(context, it) }
                        isLoading = false
                    }
                } else { results = emptyList() }
            },
            label = { Text("ابحث في قاعدة المعرفة...") },
            modifier = Modifier.fillMaxWidth()
        )
        
        Spacer(Modifier.height(16.dp))
        
        if (isLoading) {
            CircularProgressIndicator(Modifier.align(Alignment.CenterHorizontally))
        } else {
            LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                items(results) { res ->
                    Card(
                        Modifier.fillMaxWidth().clickable {
                            // عند الضغط، نجلب النص كاملاً
                            scope.launch {
                                val fullDoc = withContext(Dispatchers.IO) {
                                    PythonBridge.getFullDocument(context, res["id"] ?: "")
                                }
                                if (fullDoc.isNotEmpty()) {
                                    selectedDoc = fullDoc
                                }
                            }
                        }
                    ) {
                        Column(Modifier.padding(12.dp)) {
                            Text(res["title"] ?: "", style = MaterialTheme.typography.titleMedium)
                            Spacer(Modifier.height(4.dp))
                            Text(res["snippet"] ?: "", style = MaterialTheme.typography.bodyMedium, maxLines = 3, overflow = TextOverflow.Ellipsis)
                        }
                    }
                }
            }
        }
    }

    // النافذة المنبثقة لعرض النص الكامل
    if (selectedDoc != null) {
        ModalBottomSheet(onDismissRequest = { selectedDoc = null }) {
            Column(Modifier.padding(16.dp).fillMaxHeight(0.8f)) {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text(selectedDoc!!["title"] ?: "", style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                    IconButton(onClick = {
                        val sendIntent = Intent().apply {
                            action = Intent.ACTION_SEND
                            putExtra(Intent.EXTRA_TEXT, selectedDoc!!["content"])
                            type = "text/plain"
                        }
                        context.startActivity(Intent.createChooser(sendIntent, "مشاركة النص"))
                    }) {
                        Icon(Icons.Default.Share, contentDescription = "مشاركة")
                    }
                }
                Text("المجلد: ${selectedDoc!!["folder_name"]}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                Spacer(Modifier.height(16.dp))
                LazyColumn {
                    item {
                        Text(selectedDoc!!["content"] ?: "", style = MaterialTheme.typography.bodyLarge)
                    }
                }
            }
        }
    }
}

// ═══════════════════════════ شاشة الإضافة ═══════════════════════════
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AddScreen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var text by remember { mutableStateOf("") }
    var folders by remember { mutableStateOf<List<Map<String, Any>>>(emptyList()) }
    var selectedFolderId by remember { mutableStateOf<Int?>(null) }
    var expanded by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("") }
    val clipboard = LocalClipboardManager.current

    // منتقي الملفات
    val filePicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri: Uri? ->
        if (uri != null) {
            status = "جارٍ استخراج النص..."
            scope.launch {
                val extractedText = withContext(Dispatchers.IO) {
                    try {
                        val inputStream = context.contentResolver.openInputStream(uri)
                        val ext = when (context.contentResolver.getType(uri)) {
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document" -> "docx"
                            "text/html" -> "html"
                            "text/markdown" -> "md"
                            else -> "txt"
                        }
                        val tempFile = File(context.cacheDir, "upload.$ext")
                        tempFile.outputStream().use { inputStream?.copyTo(it) }
                        val result = PythonBridge.extractTextFromFile(context, tempFile.absolutePath)
                        tempFile.delete()
                        result
                    } catch (e: Exception) { "" }
                }
                if (extractedText.isNotEmpty()) {
                    text = extractedText
                    status = "✓ تم استخراج النص"
                } else {
                    status = "✗ فشل استخراج النص (جرب ملف نصي أو Word)"
                }
            }
        }
    }

    LaunchedEffect(Unit) {
        folders = withContext(Dispatchers.IO) { PythonBridge.getFolders(context) }
    }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        // أزرار الرفع واللصق
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { filePicker.launch(arrayOf("text/plain", "text/markdown", "text/html", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")) }, modifier = Modifier.weight(1f)) {
                Icon(Icons.Default.UploadFile, contentDescription = null)
                Spacer(Modifier.width(4.dp))
                Text("رفع ملف")
            }
            Button(onClick = {
                val clip = clipboard.getText()
                if (clip != null) text = clip.text
            }, modifier = Modifier.weight(1f)) {
                Text("لصق من الحافظة")
            }
        }

        Spacer(Modifier.height(16.dp))

        OutlinedTextField(
            value = text,
            onValueChange = { text = it },
            label = { Text("النص هنا...") },
            modifier = Modifier.fillMaxWidth().weight(1f)
        )
        
        Spacer(Modifier.height(16.dp))
        
        ExposedDropdownMenuBox(expanded = expanded, onExpandedChange = { expanded = it }) {
            OutlinedTextField(
                value = folders.find { it["id"] == selectedFolderId }?.get("name")?.toString() ?: "اختر مجلداً",
                onValueChange = {},
                readOnly = true,
                label = { Text("المجلد") },
                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded) },
                modifier = Modifier.fillMaxWidth().menuAnchor()
            )
            ExposedDropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
                folders.forEach { folder ->
                    DropdownMenuItem(
                        text = { Text(folder["name"].toString()) },
                        onClick = { selectedFolderId = folder["id"] as Int; expanded = false }
                    )
                }
            }
        }
        
        Spacer(Modifier.height(16.dp))
        
        Button(
            onClick = {
                if (text.isNotBlank() && selectedFolderId != null) {
                    scope.launch {
                        val result = withContext(Dispatchers.IO) { PythonBridge.addText(context, text, selectedFolderId!!) }
                        when (result) {
                            "duplicate" -> status = "النص موجود مسبقاً في هذا التصنيف"
                            "empty" -> status = "لا يمكن حفظ نص فارغ"
                            else -> { status = if (result.toLongOrNull() != null) "✓ تم الحفظ" else "✗ تعذر الحفظ"; if (result.toLongOrNull() != null) text = "" }
                        }
                    }
                } else { status = "أدخل نصاً واختر مجلداً" }
            },
            modifier = Modifier.fillMaxWidth()
        ) { Text("حفظ في قاعدة البيانات") }
        
        Text(status, Modifier.align(Alignment.CenterHorizontally).padding(top = 8.dp), color = MaterialTheme.colorScheme.primary)
    }
}

// ═══════════════════════════ شاشة الضبط ═══════════════════════════
@Composable
fun SettingsScreen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var folders by remember { mutableStateOf<List<Map<String, Any>>>(emptyList()) }
    var newFolderName by remember { mutableStateOf("") }

    fun loadFolders() { scope.launch { folders = withContext(Dispatchers.IO) { PythonBridge.getFolders(context) } } }
    LaunchedEffect(Unit) { loadFolders() }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            OutlinedTextField(value = newFolderName, onValueChange = { newFolderName = it }, label = { Text("مجلد جديد") }, modifier = Modifier.weight(1f))
            Spacer(Modifier.width(8.dp))
            Button(onClick = {
                if (newFolderName.isNotBlank()) {
                    scope.launch {
                        withContext(Dispatchers.IO) { PythonBridge.addFolder(context, newFolderName) }
                        newFolderName = ""; loadFolders()
                    }
                }
            }) { Text("إضافة") }
        }
        Spacer(Modifier.height(16.dp))
        LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(folders) { folder -> Card(Modifier.fillMaxWidth()) { Text(folder["name"].toString(), Modifier.padding(16.dp)) } }
        }
    }
}
