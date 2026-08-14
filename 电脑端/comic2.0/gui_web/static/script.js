// ========== WebSocket ==========
const socket = io();

// ========== 全局状态 ==========
let currentPage = 'download';
let activeTaskId = null;

// ========== DOM 元素 ==========
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

const idInput = $('#idInput');
const btnStart = $('#btnStart');
const taskList = $('#taskList');
const logBox = $('#logBox');
const statusDot = $('#statusDot');
const statusText = $('#statusText');
const progressOverlay = $('#progressOverlay');
const progressBar = $('#progressBar');
const progressPercent = $('#progressPercent');
const progressDetail = $('#progressDetail');
const progressTitle = $('#progressTitle');
const progressSpeed = $('#progressSpeed');

// ========== 导航 ==========
$$('.nav-item').forEach(item => {
    item.addEventListener('click', (e) => {
        e.preventDefault();
        const page = item.dataset.page;
        switchPage(page);
    });
});

function switchPage(page) {
    currentPage = page;
    $$('.nav-item').forEach(i => i.classList.remove('active'));
    $(`.nav-item[data-page="${page}"]`).classList.add('active');
    $$('.page').forEach(p => p.classList.remove('active'));
    $(`#page-${page}`).classList.add('active');

    if (page === 'files') loadFiles();
    if (page === 'settings') loadSystemInfo();
    if (page === 'history') loadHistory();
}

// ========== 开始下载 ==========
btnStart.addEventListener('click', startDownload);
idInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') startDownload();
});

async function startDownload() {
    const ids = idInput.value.trim();
    if (!ids) return alert('请输入 JM ID');

    btnStart.disabled = true;
    btnStart.textContent = '⏳ 启动中...';

    try {
        const res = await fetch('/api/start', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                ids: ids,
                id_type: $('#idType').value,
                download_dir: $('#downloadDir').value.trim(),
                config_path: $('#configPath').value.trim(),
            })
        });

        const data = await res.json();
        if (data.success) {
            activeTaskId = data.task_id;
            idInput.value = '';
            showProgress(true);
            logBox.innerHTML = '';
        } else {
            alert('启动失败: ' + data.error);
        }
    } catch (err) {
        alert('网络错误: ' + err.message);
    } finally {
        btnStart.disabled = false;
        btnStart.textContent = '🚀 开始下载';
        refreshTasks();
    }
}

function showProgress(visible) {
    progressOverlay.style.display = visible ? 'block' : 'none';
}

// ========== Socket 事件 ==========
socket.on('connect', () => {
    updateStatus('connected', '已连接');
});

socket.on('task_update', (task) => {
    updateTaskUI(task);

    // 更新右下角进度
    if (task.status === 'running') {
        showProgress(true);
        progressBar.style.width = task.progress + '%';
        progressPercent.textContent = task.progress + '%';
        progressDetail.textContent = task.detail || task.message;
        progressTitle.textContent = task.album_name || '下载中...';
        progressSpeed.textContent = task.speed || '';
    } else if (task.status === 'completed') {
        progressBar.style.width = '100%';
        progressPercent.textContent = '100%';
        progressTitle.textContent = '✅ 完成';
        progressSpeed.textContent = task.speed || '';
        updateStatus('ready', '就绪');
        btnStart.disabled = false;
        setTimeout(() => showProgress(false), 3000);
    } else if (task.status === 'failed') {
        progressTitle.textContent = '❌ 失败';
        progressDetail.textContent = task.message;
        updateStatus('error', '失败');
        btnStart.disabled = false;
        setTimeout(() => showProgress(false), 5000);
    } else if (task.status === 'cancelled') {
        progressTitle.textContent = '⏹️ 已取消';
        updateStatus('ready', '就绪');
        btnStart.disabled = false;
        setTimeout(() => showProgress(false), 2000);
    }
});

socket.on('log', (data) => {
    addLog(data.message, data.level);
});

socket.on('disconnect', () => {
    updateStatus('error', '断开连接');
});

// ========== 日志 ==========
function addLog(message, level = 'info') {
    const div = document.createElement('div');
    div.className = 'log-entry ' + level;
    div.textContent = message;
    logBox.appendChild(div);
    logBox.scrollTop = logBox.scrollHeight;

    // 限制日志条数
    if (logBox.children.length > 200 && logBox.firstChild) {
        logBox.removeChild(logBox.firstChild);
    }

    // 移除空状态提示
    const empty = logBox.querySelector('.log-empty');
    if (empty) empty.remove();
}

$('#btnClearLog').addEventListener('click', () => {
    logBox.innerHTML = '<div class="log-empty">日志已清空</div>';
});

// ========== 状态更新 ==========
function updateStatus(state, text) {
    statusDot.className = 'status-dot';
    if (state === 'running') statusDot.classList.add('running');
    else if (state === 'error') statusDot.classList.add('error');
    statusText.textContent = text;
}

// ========== 任务UI ==========
function updateTaskUI(task) {
    // 查找或创建任务项
    let el = document.querySelector(`[data-task-id="${task.id}"]`);
    if (!el) {
        el = document.createElement('div');
        el.className = 'task-item';
        el.dataset.taskId = task.id;
        taskList.appendChild(el);

        // 移除空状态
        const empty = taskList.querySelector('.empty-state');
        if (empty) empty.remove();
    }

    const statusClass = 'status-' + task.status;
    const fillClass = task.status === 'completed' ? 'completed' :
                     task.status === 'failed' ? 'failed' : '';

    el.innerHTML = `
        <div class="task-header">
            <span class="task-id">#${task.id}</span>
            <span class="task-status ${statusClass}">${statusLabel(task.status)}</span>
        </div>
        <div class="task-progress-bar">
            <div class="task-progress-fill ${fillClass}" style="width:${task.progress}%"></div>
        </div>
        <div class="task-info">
            <span>${task.message || ''}</span>
            <span>${task.progress || 0}%</span>
        </div>
        ${task.photo_completed ? `<div style="font-size:11px;color:var(--text-secondary);margin-top:4px">
            章节: ${task.photo_completed}/${task.photo_total} | 速度: ${task.speed || '-'}
        </div>` : ''}
        ${task.status === 'running' ? `
        <div class="task-actions">
            <button class="btn btn-sm" onclick="cancelTask('${task.id}')">取消</button>
        </div>` : ''}
    `;
}

function statusLabel(status) {
    const map = { running: '下载中', completed: '已完成', failed: '失败', cancelled: '已取消', pending: '等待中' };
    return map[status] || status;
}

async function cancelTask(taskId) {
    await fetch(`/api/cancel/${taskId}`, { method: 'POST' });
    refreshTasks();
}

// ========== 任务列表 ==========
async function refreshTasks() {
    try {
        const res = await fetch('/api/tasks');
        const data = await res.json();
        if (data.tasks && data.tasks.length > 0) {
            taskList.innerHTML = '';
            data.tasks.forEach(updateTaskUI);
        } else {
            taskList.innerHTML = '<div class="empty-state">暂无下载任务</div>';
        }
    } catch (err) {
        console.error('刷新任务失败:', err);
    }
}

// ========== 文件浏览 ==========
async function loadFiles() {
    const container = $('#fileList');
    container.innerHTML = '<div class="empty-state">加载中...</div>';

    try {
        const res = await fetch('/api/browse');
        const data = await res.json();

        if (data.files && data.files.length > 0) {
            container.innerHTML = data.files.map(f => `
                <div class="file-item">
                    <span class="file-icon">${f.type === 'folder' ? '📁' : '📄'}</span>
                    <span class="file-name">${f.name}</span>
                    <span class="file-info">${f.files !== undefined ? f.files + ' 个文件' : ''}</span>
                </div>
            `).join('');
        } else {
            container.innerHTML = `<div class="empty-state">
                ${data.dir ? '下载目录为空' : data.error || '无法访问下载目录'}
                ${data.dir ? `<br><small>${data.dir}</small>` : ''}
            </div>`;
        }
    } catch (err) {
        container.innerHTML = '<div class="empty-state">加载失败</div>';
    }
}

$('#btnRefreshFiles')?.addEventListener('click', loadFiles);
$('#btnOpenFolder')?.addEventListener('click', async () => {
    await fetch('/api/open_folder');
});

// ========== 系统信息 ==========
async function loadSystemInfo() {
    const container = $('#sysInfo');
    try {
        const res = await fetch('/api/info');
        const info = await res.json();
        container.innerHTML = `
            <div class="info-grid">
                <div class="info-item"><div class="label">版本</div>${info.version}</div>
                <div class="info-item"><div class="label">Python</div>${info.python}</div>
                <div class="info-item"><div class="label">系统</div>${info.os}</div>
                <div class="info-item"><div class="label">活动任务</div>${info.active_tasks}</div>
            </div>
            <div style="margin-top:12px;font-size:12px;color:var(--text-secondary)">
                下载目录: ${info.download_dir || '默认'}
            </div>
        `;
    } catch (err) {
        container.innerHTML = '<div class="empty-state">加载失败</div>';
    }
}

// ========== 历史记录（保存在 localStorage） ==========
function loadHistory() {
    const container = $('#historyContent');
    const history = JSON.parse(localStorage.getItem('jmcomic_history') || '[]');

    if (history.length === 0) {
        container.innerHTML = '<div class="empty-state">暂无下载记录</div>';
        return;
    }

    container.innerHTML = history.slice(0, 20).map((h, i) => `
        <div class="task-item">
            <div class="task-header">
                <span class="task-id">${h.ids}</span>
                <span class="task-status status-completed">${h.time}</span>
            </div>
            <div class="task-info">
                <span>状态: ${h.status}</span>
                <span>${h.album_name || ''}</span>
            </div>
        </div>
    `).join('');
}

// 监听任务完成，记录到历史
socket.on('task_update', (task) => {
    if (task.status === 'completed' || task.status === 'failed') {
        const history = JSON.parse(localStorage.getItem('jmcomic_history') || '[]');
        history.unshift({
            ids: task.ids || '',
            status: task.status,
            time: new Date().toLocaleString(),
            album_name: task.album_name || '',
        });
        // 只保留50条
        if (history.length > 50) history.length = 50;
        localStorage.setItem('jmcomic_history', JSON.stringify(history));
    }
});

// ========== 初始化 ==========
refreshTasks();
