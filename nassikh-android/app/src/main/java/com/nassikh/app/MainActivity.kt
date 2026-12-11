package com.nassikh.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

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
                NavigationBarItem(
                    selected = selectedTab == 0,
                    onClick = { selectedTab = 0 },
                    icon = { Icon(Icons.Default.Search, contentDescription = null) },
                    label = { Text("البحث") }
                )
                NavigationBarItem(
                    selected = selectedTab == 1,
                    onClick = { selectedTab = 1 },
                    icon = { Icon(Icons.Default.Add, contentDescription = null) },
                    label = { Text("إضافة") }
                )
                NavigationBarItem(
                    selected = selectedTab == 2,
                    onClick = { selectedTab = 2 },
                    icon = { Icon(Icons.Default.Settings, contentDescription = null) },
                    label = { Text("الضبط") }
                )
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
@Composable
fun SearchScreen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var query by remember { mutableStateOf("") }
    var results by remember { mutableStateOf<List<Map<String, String>>>(emptyList()) }
    var isLoading by remember { mutableStateOf(false) }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        OutlinedTextField(
            value = query,
            onValueChange = {
                query = it
                if (it.length > 2) {
                    isLoading = true
                    scope.launch {
                        results = withContext(Dispatchers.IO) {
                            PythonBridge.search(context, it)
                        }
                        isLoading = false
                    }
                } else {
                    results = emptyList()
                }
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
                    Card(Modifier.fillMaxWidth()) {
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

    LaunchedEffect(Unit) {
        folders = withContext(Dispatchers.IO) { PythonBridge.getFolders(context) }
    }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        OutlinedTextField(
            value = text,
            onValueChange = { text = it },
            label = { Text("الصق النص هنا...") },
            modifier = Modifier.fillMaxWidth().height(200.dp)
        )
        
        Spacer(Modifier.height(16.dp))
        
        ExposedDropdownMenuBox(expanded = expanded, onExpandedChange = { expanded = it }) {
            OutlinedTextField(
                value = folders.find { it["id"] == selectedFolderId }?.get("name")?.toString() ?: "اختر مجلداً",
                onValueChange = {},
                readOnly = true,
                label = { Text("المجلد") },
                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded) },
                modifier = Modifier.fillMaxWidth().menuAnchor(MenuAnchorType.PrimaryNotEditable)
            )
            ExposedDropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
                folders.forEach { folder ->
                    DropdownMenuItem(
                        text = { Text(folder["name"].toString()) },
                        onClick = {
                            selectedFolderId = folder["id"] as Int
                            expanded = false
                        }
                    )
                }
            }
        }
        
        Spacer(Modifier.height(16.dp))
        
        Button(
            onClick = {
                if (text.isNotBlank() && selectedFolderId != null) {
                    scope.launch {
                        val ok = withContext(Dispatchers.IO) {
                            PythonBridge.addText(context, text, selectedFolderId!!)
                        }
                        if (ok) {
                            status = "✓ تم الحفظ"
                            text = ""
                        } else {
                            status = "✗ فشل الحفظ"
                        }
                    }
                } else {
                    status = "أدخل نصاً واختر مجلداً"
                }
            },
            modifier = Modifier.fillMaxWidth()
        ) { Text("حفظ في قاعدة البيانات") }
        
        Text(status, Modifier.align(Alignment.CenterHorizontally).padding(top = 8.dp))
    }
}

// ═══════════════════════════ شاشة الضبط ═══════════════════════════
@Composable
fun SettingsScreen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var folders by remember { mutableStateOf<List<Map<String, Any>>>(emptyList()) }
    var newFolderName by remember { mutableStateOf("") }

    fun loadFolders() {
        scope.launch {
            folders = withContext(Dispatchers.IO) { PythonBridge.getFolders(context) }
        }
    }

    LaunchedEffect(Unit) { loadFolders() }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            OutlinedTextField(
                value = newFolderName,
                onValueChange = { newFolderName = it },
                label = { Text("اسم مجلد جديد") },
                modifier = Modifier.weight(1f)
            )
            Spacer(Modifier.width(8.dp))
            Button(onClick = {
                if (newFolderName.isNotBlank()) {
                    scope.launch {
                        withContext(Dispatchers.IO) { PythonBridge.addFolder(context, newFolderName) }
                        newFolderName = ""
                        loadFolders()
                    }
                }
            }) { Text("إضافة") }
        }
        
        Spacer(Modifier.height(16.dp))
        
        LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(folders) { folder ->
                Card(Modifier.fillMaxWidth()) {
                    Text(folder["name"].toString(), Modifier.padding(16.dp))
                }
            }
        }
    }
}
