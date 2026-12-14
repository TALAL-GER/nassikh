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

private const val MAX_UPLOAD_BYTES = 10L * 1024L * 1024L
private const val FILE_TOO_LARGE = "__NASSIKH_FILE_TOO_LARGE__"

class MainActivity : ComponentActivity() {
    private val sharedTextState = mutableStateOf<String?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        sharedTextState.value = textFromIntent(intent)
        PythonBridge.init(applicationContext)
        setContent {
            MaterialTheme {
                MainScreen(sharedText = sharedTextState.value)
            }
        }
    }

    override fun onNewIntent(intent: Intent?) {
        super.onNewIntent(intent)
        setIntent(intent)
        sharedTextState.value = textFromIntent(intent)
    }

    private fun textFromIntent(intent: Intent?): String? {
        if (intent?.action != Intent.ACTION_SEND || intent.type?.startsWith("text/") != true) return null
        return intent.getCharSequenceExtra(Intent.EXTRA_TEXT)?.toString()?.takeIf { it.isNotBlank() }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MainScreen(sharedText: String? = null) {
    var selectedTab by remember { mutableIntStateOf(if (sharedText != null) 1 else 0) }
    LaunchedEffect(sharedText) {
        if (!sharedText.isNullOrBlank()) selectedTab = 1
    }
    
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
                1 -> AddScreen(sharedText)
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
    var selectedDoc by remember { mutableStateOf<Map<String, String>?>(null) }
    var editing by remember { mutableStateOf(false) }
    var editTitle by remember { mutableStateOf("") }
    var editContent by remember { mutableStateOf("") }
    var confirmDelete by remember { mutableStateOf(false) }

    fun reload() {
        if (query.length > 2) scope.launch {
            isLoading = true
            results = withContext(Dispatchers.IO) { PythonBridge.search(context, query) }
            isLoading = false
        }
    }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        OutlinedTextField(value = query, onValueChange = { query = it; results = emptyList(); reload() },
            label = { Text("ابحث في قاعدة المعرفة...") }, modifier = Modifier.fillMaxWidth())
        Spacer(Modifier.height(16.dp))
        if (isLoading) CircularProgressIndicator(Modifier.align(Alignment.CenterHorizontally))
        else LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(results) { res ->
                Card(Modifier.fillMaxWidth().clickable {
                    scope.launch {
                        val doc = withContext(Dispatchers.IO) { PythonBridge.getFullDocument(context, res["id"] ?: "") }
                        if (doc.isNotEmpty()) { selectedDoc = doc; editTitle = doc["title"] ?: ""; editContent = doc["content"] ?: ""; editing = false }
                    }
                }) {
                    Column(Modifier.padding(12.dp)) {
                        Text(res["title"] ?: "", style = MaterialTheme.typography.titleMedium)
                        Text("${res["folder_name"] ?: ""}  •  ${res["snippet"] ?: ""}", maxLines = 3, overflow = TextOverflow.Ellipsis)
                    }
                }
            }
        }
    }

    if (selectedDoc != null) {
        ModalBottomSheet(onDismissRequest = { selectedDoc = null; editing = false }) {
            Column(Modifier.padding(16.dp).fillMaxHeight(0.85f)) {
                if (editing) {
                    OutlinedTextField(editTitle, { editTitle = it }, label = { Text("العنوان") }, modifier = Modifier.fillMaxWidth())
                    Spacer(Modifier.height(8.dp))
                    OutlinedTextField(editContent, { editContent = it }, label = { Text("النص") }, modifier = Modifier.fillMaxWidth().weight(1f))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(onClick = {
                            scope.launch {
                                val result = withContext(Dispatchers.IO) { PythonBridge.updateDocument(context, selectedDoc!!["id"] ?: "", editContent, editTitle) }
                                if (result == "ok") { selectedDoc = PythonBridge.getFullDocument(context, selectedDoc!!["id"] ?: ""); editing = false; reload() }
                            }
                        }, modifier = Modifier.weight(1f)) { Text("حفظ التعديل") }
                        OutlinedButton(onClick = { editing = false }, modifier = Modifier.weight(1f)) { Text("إلغاء") }
                    }
                } else {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(selectedDoc!!["title"] ?: "", style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                        TextButton(onClick = { editing = true }) { Text("تعديل") }
                        TextButton(onClick = { confirmDelete = true }) { Text("حذف") }
                    }
                    Text("التصنيف: ${selectedDoc!!["folder_name"]}", color = MaterialTheme.colorScheme.primary)
                    Spacer(Modifier.height(12.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(onClick = {
                            val sendIntent = Intent(Intent.ACTION_SEND).apply { putExtra(Intent.EXTRA_TEXT, selectedDoc!!["content"]); type = "text/plain" }
                            context.startActivity(Intent.createChooser(sendIntent, "مشاركة النص"))
                        }) { Text("مشاركة") }
                        OutlinedButton(onClick = { context.getSystemService(android.content.ClipboardManager::class.java).setPrimaryClip(android.content.ClipData.newPlainText("ناسخ", selectedDoc!!["content"])) }) { Text("نسخ") }
                    }
                    Spacer(Modifier.height(12.dp))
                    LazyColumn { item { Text(selectedDoc!!["content"] ?: "", style = MaterialTheme.typography.bodyLarge) } }
                }
            }
        }
    }
    if (confirmDelete && selectedDoc != null) {
        AlertDialog(onDismissRequest = { confirmDelete = false }, title = { Text("حذف النص؟") }, text = { Text("سيُحذف النص من قاعدة المعرفة المحلية.") },
            confirmButton = { TextButton(onClick = { scope.launch { PythonBridge.deleteDocument(context, selectedDoc!!["id"] ?: ""); selectedDoc = null; confirmDelete = false; reload() } }) { Text("حذف") } },
            dismissButton = { TextButton(onClick = { confirmDelete = false }) { Text("إلغاء") } })
    }
}

// ═══════════════════════════ شاشة الإضافة ═══════════════════════════
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AddScreen(sharedText: String? = null) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var text by remember(sharedText) { mutableStateOf(sharedText.orEmpty()) }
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
                        var tempFile: File? = null
                        try {
                            val declaredSize = context.contentResolver.openAssetFileDescriptor(uri, "r")?.use { it.length } ?: -1L
                            if (declaredSize > MAX_UPLOAD_BYTES) return@withContext FILE_TOO_LARGE
                            val ext = when (context.contentResolver.getType(uri)) {
                                "application/vnd.openxmlformats-officedocument.wordprocessingml.document" -> "docx"
                                "text/html" -> "html"
                                "text/markdown" -> "md"
                                else -> "txt"
                            }
                            val createdTempFile = File.createTempFile("nassikh-upload-", ".$ext", context.cacheDir)
                            tempFile = createdTempFile
                            val inputStream = context.contentResolver.openInputStream(uri)
                                ?: return@withContext ""
                            inputStream.use { input ->
                                createdTempFile.outputStream().use { output ->
                                    val buffer = ByteArray(64 * 1024)
                                    var copied = 0L
                                    while (true) {
                                        val count = input.read(buffer)
                                        if (count < 0) break
                                        copied += count
                                        if (copied > MAX_UPLOAD_BYTES) return@withContext FILE_TOO_LARGE
                                        output.write(buffer, 0, count)
                                    }
                                }
                            }
                            val result = PythonBridge.extractTextFromFile(context, createdTempFile.absolutePath)
                            result
                        } catch (e: Exception) { "" }
                        finally { tempFile?.delete() }
                    }
                if (extractedText == FILE_TOO_LARGE) {
                    status = "✗ الملف أكبر من الحد المسموح (10 ميغابايت)"
                } else if (extractedText.isNotEmpty()) {
                    text = extractedText
                    status = "✓ تم استخراج النص"
                } else {
                    status = "✗ فشل استخراج النص (جرب ملف نصي أو Word)"
                }
            }
        }
    }

    LaunchedEffect(sharedText) {
        if (!sharedText.isNullOrBlank()) status = "تم استلام النص. راجعه قبل الحفظ"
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
    var status by remember { mutableStateOf("") }
    var pendingExport by remember { mutableStateOf("") }
    var pendingExportName by remember { mutableStateOf("") }

    fun writePendingExport(uri: Uri?) {
        if (uri == null) return
        scope.launch {
            val written = withContext(Dispatchers.IO) {
                context.contentResolver.openOutputStream(uri)?.use { output ->
                    output.write(pendingExport.toByteArray(Charsets.UTF_8))
                } != null
            }
            status = if (written) "✓ تم تصدير التصنيف" else "✗ تعذر إنشاء ملف التصدير"
            pendingExport = ""
            pendingExportName = ""
        }
    }

    val saveBackup = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/json")) { uri: Uri? ->
        if (uri != null) scope.launch { withContext(Dispatchers.IO) { context.contentResolver.openOutputStream(uri)?.use { it.write(PythonBridge.exportLibrary(context).toByteArray(Charsets.UTF_8)) } }; status = "✓ تم حفظ النسخة الاحتياطية" }
    }
    val saveMarkdown = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("text/markdown")) { uri ->
        writePendingExport(uri)
    }
    val saveJsonl = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/json")) { uri ->
        writePendingExport(uri)
    }

    fun requestFolderExport(folder: Map<String, Any>, format: String) {
        val folderId = folder["id"] as? Int ?: return
        val safeName = folder["name"].toString().replace(Regex("[\\\\/:*?\"<>|]"), "_")
        scope.launch {
            pendingExport = withContext(Dispatchers.IO) { PythonBridge.exportFolder(context, folderId, format) }
            pendingExportName = "nassikh-$safeName.${if (format == "md") "md" else "jsonl"}"
            if (pendingExport.isBlank()) {
                status = "✗ التصنيف غير موجود أو فارغ"
            } else if (format == "md") {
                saveMarkdown.launch(pendingExportName)
            } else {
                saveJsonl.launch(pendingExportName)
            }
        }
    }

    val openBackup = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri: Uri? ->
        if (uri != null) scope.launch {
            val text = withContext(Dispatchers.IO) { context.contentResolver.openInputStream(uri)?.bufferedReader()?.use { it.readText() } ?: "" }
            val result = withContext(Dispatchers.IO) { PythonBridge.importLibrary(context, text) }
            status = if (result.contains("status=ok")) "✓ تمت الاستعادة" else "✗ ملف النسخة غير صالح"
            folders = withContext(Dispatchers.IO) { PythonBridge.getFolders(context) }
        }
    }
    fun loadFolders() { scope.launch { folders = withContext(Dispatchers.IO) { PythonBridge.getFolders(context) } } }
    LaunchedEffect(Unit) { loadFolders() }
    Column(Modifier.fillMaxSize().padding(16.dp)) {
        Text("التصنيفات", style = MaterialTheme.typography.titleLarge)
        Spacer(Modifier.height(8.dp))
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            OutlinedTextField(newFolderName, { newFolderName = it }, label = { Text("تصنيف جديد") }, modifier = Modifier.weight(1f))
            Spacer(Modifier.width(8.dp))
            Button(onClick = { if (newFolderName.isNotBlank()) { scope.launch { withContext(Dispatchers.IO) { PythonBridge.addFolder(context, newFolderName) }; newFolderName = ""; loadFolders() } } }) { Text("إضافة") }
        }
        Spacer(Modifier.height(16.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { saveBackup.launch("nassikh-backup.json") }) { Text("نسخ احتياطي") }
            OutlinedButton(onClick = { openBackup.launch(arrayOf("application/json", "text/plain")) }) { Text("استعادة") }
        }
        Text(status, color = MaterialTheme.colorScheme.primary, modifier = Modifier.padding(top = 8.dp))
        Spacer(Modifier.height(8.dp))
        LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(folders) { folder ->
                Card(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(12.dp)) {
                        Text(folder["name"].toString(), style = MaterialTheme.typography.titleMedium)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            TextButton(onClick = { requestFolderExport(folder, "md") }) { Text("تصدير MD") }
                            TextButton(onClick = { requestFolderExport(folder, "jsonl") }) { Text("تصدير JSONL") }
                        }
                    }
                }
            }
        }
    }
}
