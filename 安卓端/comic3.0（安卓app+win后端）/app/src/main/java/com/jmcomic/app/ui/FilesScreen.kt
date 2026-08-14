package com.jmcomic.app.ui

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.jmcomic.app.api.BackendApi
import com.jmcomic.app.api.FileInfo
import java.util.Locale

@Composable
fun FilesScreen(api: BackendApi) {
    var files by remember { mutableStateOf<List<FileInfo>>(emptyList()) }
    var loaded by remember { mutableStateOf(false) }
    val context = LocalContext.current

    LaunchedEffect(api) {
        files = api.getFiles()
        loaded = true
    }

    Column(Modifier.fillMaxSize().padding(horizontal = 12.dp)) {
        Text("📁 已下载文件（点击用浏览器打开）",
            style = MaterialTheme.typography.titleMedium,
            modifier = Modifier.padding(vertical = 8.dp))
        if (!loaded) {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                CircularProgressIndicator()
            }
        } else if (files.isEmpty()) {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Text("还没有已下载的文件", style = MaterialTheme.typography.bodyMedium)
            }
        } else {
            LazyColumn {
                items(files) { f ->
                    Row(
                        Modifier.fillMaxWidth()
                            .clickable {
                                try {
                                    val intent = Intent(
                                        Intent.ACTION_VIEW,
                                        Uri.parse(api.fileUrl(f.path))
                                    )
                                    context.startActivity(intent)
                                } catch (e: Exception) {
                                    // 忽略打开失败
                                }
                            }
                            .padding(vertical = 10.dp)
                    ) {
                        Column(Modifier.weight(1f)) {
                            Text(
                                f.path,
                                style = MaterialTheme.typography.bodyMedium,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                            Text(
                                formatSize(f.size),
                                style = MaterialTheme.typography.bodySmall
                            )
                        }
                    }
                }
            }
        }
    }
}

private fun formatSize(size: Long): String {
    if (size <= 0) return "-"
    val kb = size / 1024.0
    if (kb < 1024) return String.format(Locale.CHINA, "%.0f KB", kb)
    val mb = kb / 1024.0
    if (mb < 1024) return String.format(Locale.CHINA, "%.1f MB", mb)
    val gb = mb / 1024.0
    return String.format(Locale.CHINA, "%.2f GB", gb)
}
