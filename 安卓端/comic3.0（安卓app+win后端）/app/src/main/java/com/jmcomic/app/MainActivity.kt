package com.jmcomic.app

import android.content.Context
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.core.content.edit
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.jmcomic.app.api.BackendApi
import com.jmcomic.app.api.DownloadSettings
import com.jmcomic.app.ui.FilesScreen
import com.jmcomic.app.ui.SearchScreen
import com.jmcomic.app.ui.SettingsScreen
import com.jmcomic.app.ui.TasksScreen
import org.json.JSONObject

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                AppRoot()
            }
        }
    }
}

@Composable
fun AppRoot() {
    val context = LocalContext.current
    val prefs = remember(context) {
        context.getSharedPreferences("jmcomic", Context.MODE_PRIVATE)
    }
    var baseUrl by remember {
        mutableStateOf(prefs.getString("base_url", "http://192.168.1.189:5000") ?: "")
    }
    var api by remember { mutableStateOf(BackendApi(baseUrl)) }
    var tab by remember { mutableIntStateOf(0) }

    // 下载设置（持久化保存）
    var settings by remember {
        mutableStateOf(
            prefs.getString("settings", null)
                ?.let { runCatching { DownloadSettings.fromJson(JSONObject(it)) }.getOrNull() }
                ?: DownloadSettings()
        )
    }
    fun saveSettings(s: DownloadSettings) {
        settings = s
        prefs.edit { putString("settings", s.toJson().toString()) }
    }

    Scaffold(
        bottomBar = {
            NavigationBar {
                NavigationBarItem(
                    selected = tab == 0,
                    onClick = { tab = 0 },
                    icon = { Icon(Icons.Default.Search, null) },
                    label = { Text("搜索") }
                )
                NavigationBarItem(
                    selected = tab == 1,
                    onClick = { tab = 1 },
                    icon = { Icon(Icons.AutoMirrored.Filled.List, null) },
                    label = { Text("任务") }
                )
                NavigationBarItem(
                    selected = tab == 2,
                    onClick = { tab = 2 },
                    icon = { Icon(Icons.Default.Folder, null) },
                    label = { Text("文件") }
                )
                NavigationBarItem(
                    selected = tab == 3,
                    onClick = { tab = 3 },
                    icon = { Icon(Icons.Default.Settings, null) },
                    label = { Text("设置") }
                )
            }
        }
    ) { padding ->
        Column(Modifier.padding(padding).fillMaxSize()) {
            if (tab != 3) {
                Row(
                    Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    OutlinedTextField(
                        value = baseUrl,
                        onValueChange = {
                            baseUrl = it
                            prefs.edit { putString("base_url", it) }
                            api = BackendApi(it)
                        },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("电脑后端地址（如 http://192.168.1.189:5000）") },
                        singleLine = true
                    )
                }
            }
            when (tab) {
                0 -> SearchScreen(api, settings)
                1 -> TasksScreen(api)
                2 -> FilesScreen(api)
                3 -> SettingsScreen(settings, ::saveSettings)
            }
        }
    }
}
