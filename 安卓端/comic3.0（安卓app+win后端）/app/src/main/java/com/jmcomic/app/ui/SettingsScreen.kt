package com.jmcomic.app.ui

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Slider
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.ui.unit.dp
import com.jmcomic.app.api.DownloadSettings

/**
 * 设置界面：与电脑版的功能对齐（下载/代理/路径/PDF/ZIP/封面/跳过/登录）
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SettingsScreen(
    settings: DownloadSettings,
    onUpdate: (DownloadSettings) -> Unit,
) {
    LazyColumn(Modifier.fillMaxSize().padding(horizontal = 12.dp)) {
        item { SectionTitle("下载设置") }

        item { SliderSetting("图片并发数: ${settings.imageThreads}", settings.imageThreads, 1..32) {
            onUpdate(settings.copy(imageThreads = it))
        } }
        item { SliderSetting("章节并发数: ${settings.photoThreads}", settings.photoThreads, 1..8) {
            onUpdate(settings.copy(photoThreads = it))
        } }
        item { ToggleSetting("解密图片（禁漫图片已加密）", settings.decode) {
            onUpdate(settings.copy(decode = it))
        } }
        item { ToggleSetting("启用缓存（跳过已下载）", settings.cache) {
            onUpdate(settings.copy(cache = it))
        } }

        item { SectionTitle("客户端与网络") }
        item {
            DropdownSetting("客户端类型", settings.clientType, DownloadSettings.CLIENT_TYPES) {
                onUpdate(settings.copy(clientType = it))
            }
        }
        item { SliderSetting("重试次数: ${settings.retryTimes}", settings.retryTimes, 0..20) {
            onUpdate(settings.copy(retryTimes = it))
        } }
        item {
            OutlinedTextField(
                value = settings.proxy,
                onValueChange = { onUpdate(settings.copy(proxy = it)) },
                label = { Text("HTTP 代理（留空不代理）") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )
        }

        item { SectionTitle("保存路径规则") }
        item {
            DropdownSetting(
                "路径规则",
                settings.rule,
                DownloadSettings.RULES,
                labelFor = { DownloadSettings.RULES_LABEL[settings.rule] ?: settings.rule },
                onSelect = { onUpdate(settings.copy(rule = it)) }
            )
        }

        item { SectionTitle("转 PDF") }
        item { ToggleSetting("下载后自动转为 PDF", settings.pdf) {
            onUpdate(settings.copy(pdf = it))
        } }
        if (settings.pdf) {
            item {
                OutlinedTextField(
                    value = settings.pdfPassword,
                    onValueChange = { onUpdate(settings.copy(pdfPassword = it)) },
                    label = { Text("PDF 密码（留空不加密）") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
            }
            item { ToggleSetting("转换后删除原图片", settings.pdfDelete) {
                onUpdate(settings.copy(pdfDelete = it))
            } }
            item {
                OutlinedTextField(
                    value = settings.pdfRule,
                    onValueChange = { onUpdate(settings.copy(pdfRule = it)) },
                    label = { Text("文件名规则（{Aid}=本子ID {Pname}=章节名）") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
            }
        }

        item { SectionTitle("压缩 ZIP") }
        item { ToggleSetting("下载后压缩为 ZIP", settings.zip) {
            onUpdate(settings.copy(zip = it))
        } }
        if (settings.zip) {
            item {
                DropdownSetting("压缩格式", settings.zipFormat, DownloadSettings.ZIP_FORMATS) {
                    onUpdate(settings.copy(zipFormat = it))
                }
            }
            item {
                DropdownSetting("压缩级别", settings.zipLevel, DownloadSettings.ZIP_LEVELS) {
                    onUpdate(settings.copy(zipLevel = it))
                }
            }
            item {
                OutlinedTextField(
                    value = settings.zipPassword,
                    onValueChange = { onUpdate(settings.copy(zipPassword = it)) },
                    label = { Text("压缩密码（7z/加密需填写）") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
            }
            item { ToggleSetting("压缩后删除原文件", settings.zipDelete) {
                onUpdate(settings.copy(zipDelete = it))
            } }
        }

        item { SectionTitle("其他") }
        item { ToggleSetting("下载封面图", settings.cover) {
            onUpdate(settings.copy(cover = it))
        } }
        item { ToggleSetting("跳过图片过少的章节", settings.skipFew) {
            onUpdate(settings.copy(skipFew = it))
        } }
        if (settings.skipFew) {
            item { SliderSetting("最少图片数: ${settings.skipFewCount}", settings.skipFewCount, 1..50) {
                onUpdate(settings.copy(skipFewCount = it))
            } }
        }

        item { SectionTitle("账号登录") }
        item { ToggleSetting("启用登录（下载前登录）", settings.login) {
            onUpdate(settings.copy(login = it))
        } }
        if (settings.login) {
            item {
                OutlinedTextField(
                    value = settings.username,
                    onValueChange = { onUpdate(settings.copy(username = it)) },
                    label = { Text("用户名") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
            }
            item {
                OutlinedTextField(
                    value = settings.password,
                    onValueChange = { onUpdate(settings.copy(password = it)) },
                    label = { Text("密码") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
            }
        }
        item { Spacer(Modifier.height(24.dp)) }
    }
}

@Composable
private fun SectionTitle(text: String) {
    Text(
        text,
        style = MaterialTheme.typography.titleSmall,
        color = MaterialTheme.colorScheme.primary,
        modifier = Modifier.padding(top = 14.dp, bottom = 4.dp)
    )
}

@Composable
private fun ToggleSetting(text: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(vertical = 2.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(text, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
        Switch(checked = checked, onCheckedChange = onChange)
    }
}

@Composable
private fun SliderSetting(
    label: String,
    value: Int,
    range: IntRange,
    onChange: (Int) -> Unit,
) {
    Column(Modifier.fillMaxWidth().padding(vertical = 2.dp)) {
        Text(label, style = MaterialTheme.typography.bodyMedium)
        Slider(
            value = value.toFloat(),
            onValueChange = { onChange(it.toInt()) },
            valueRange = range.first.toFloat()..range.last.toFloat(),
            steps = (range.last - range.first - 1).coerceAtLeast(0)
        )
    }
}

@Composable
@OptIn(ExperimentalMaterial3Api::class)
private fun DropdownSetting(
    label: String,
    selected: String,
    options: List<String>,
    labelFor: (() -> String)? = null,
    onSelect: (String) -> Unit,
) {
    var expanded by remember { mutableStateOf(false) }
    ExposedDropdownMenuBox(expanded = expanded, onExpandedChange = { expanded = it }) {
        OutlinedTextField(
            value = labelFor?.invoke() ?: selected,
            onValueChange = {},
            readOnly = true,
            label = { Text(label) },
            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded) },
            modifier = Modifier.menuAnchor().fillMaxWidth(),
            singleLine = true
        )
        ExposedDropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
            options.forEach { opt ->
                DropdownMenuItem(
                    text = { Text(labelFor?.invoke() ?: opt) },
                    onClick = { onSelect(opt); expanded = false }
                )
            }
        }
    }
}
