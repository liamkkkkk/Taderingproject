/**
 * SSE (Server-Sent Events) client for streaming document generation.
 * Handles real-time updates and interactive controls.
 */

const API_BASE_URL = 'http://localhost:8000';

// State management
let currentSessionId = null;
let eventSource = null;
let totalChapters = 0;
let completedChapters = 0;
let startTime = null;
let isPaused = false;

// Chapter descriptions mapping
const chapterDescriptions = {
    'project_background': '项目背景与需求分析',
    'technical_requirements': '技术规格要求',
    'business_terms': '商务条款',
    'evaluation_criteria': '评标标准',
    'contract_terms': '合同条款'
};

// DOM elements
const projectForm = document.getElementById('projectForm');
const generateBtn = document.getElementById('generateBtn');
const controlPanel = document.getElementById('controlPanel');
const pauseBtn = document.getElementById('pauseBtn');
const resumeBtn = document.getElementById('resumeBtn');
const interruptBtn = document.getElementById('interruptBtn');
const resultPanel = document.getElementById('resultPanel');
const resultContent = document.getElementById('resultContent');
const logContainer = document.getElementById('logContainer');
const progressFill = document.getElementById('progressFill');
const progressText = document.getElementById('progressText');
const chapterProgress = document.getElementById('chapterProgress');
const totalChaptersEl = document.getElementById('totalChapters');
const completedChaptersEl = document.getElementById('completedChapters');
const executionTimeEl = document.getElementById('executionTime');

// Initialize chapter cards
function initChapterCards() {
    const chapters = Object.keys(chapterDescriptions);
    chapterProgress.innerHTML = '';
    
    chapters.forEach(chapter => {
        const card = document.createElement('div');
        card.className = 'chapter-card';
        card.id = `chapter-${chapter}`;
        card.innerHTML = `
            <div class="chapter-title">${chapterDescriptions[chapter]}</div>
            <div class="chapter-status" id="status-${chapter}">等待中</div>
        `;
        chapterProgress.appendChild(card);
    });
}

// Add log entry
function addLog(message, type = 'info') {
    const timestamp = new Date().toLocaleTimeString();
    const entry = document.createElement('div');
    entry.className = `log-entry ${type}`;
    entry.textContent = `[${timestamp}] ${message}`;
    logContainer.appendChild(entry);
    logContainer.scrollTop = logContainer.scrollHeight;
}

// Update progress
function updateProgress(completed, total) {
    const percentage = total > 0 ? Math.round((completed / total) * 100) : 0;
    progressFill.style.width = `${percentage}%`;
    progressFill.textContent = `${percentage}%`;
    totalChaptersEl.textContent = total;
    completedChaptersEl.textContent = completed;
    
    if (completed === total) {
        progressText.textContent = '生成完成！';
    } else {
        progressText.textContent = `正在生成... (${completed}/${total})`;
    }
}

// Update execution time
function updateExecutionTime() {
    if (startTime) {
        const elapsed = Math.floor((Date.now() - startTime) / 1000);
        executionTimeEl.textContent = `${elapsed}s`;
    }
}

// Update chapter status
function updateChapterStatus(chapter, status, details = '') {
    const card = document.getElementById(`chapter-${chapter}`);
    const statusEl = document.getElementById(`status-${chapter}`);
    
    if (!card || !statusEl) return;
    
    // Remove all status classes
    card.classList.remove('active', 'completed', 'failed');
    
    switch (status) {
        case 'active':
            card.classList.add('active');
            statusEl.textContent = '生成中...';
            break;
        case 'completed':
            card.classList.add('completed');
            statusEl.textContent = '已完成';
            if (details) {
                statusEl.textContent += ` (${details}s)`;
            }
            break;
        case 'failed':
            card.classList.add('failed');
            statusEl.textContent = `失败: ${details}`;
            break;
        default:
            statusEl.textContent = details || '等待中';
    }
}

// Handle SSE events
function handleSSEEvent(event, data) {
    switch (event) {
        case 'generation_started':
            addLog('文档生成已开始', 'success');
            totalChapters = data.task_count;
            completedChapters = 0;
            startTime = Date.now();
            updateProgress(0, totalChapters);
            
            // Start execution time timer
            setInterval(updateExecutionTime, 1000);
            break;
            
        case 'chapter_started':
            addLog(`开始生成: ${data.description}`, 'info');
            updateChapterStatus(data.chapter, 'active');
            break;
            
        case 'rag_retrieving':
            addLog('正在检索相关历史文档...', 'info');
            break;
            
        case 'rag_retrieved':
            addLog(`检索到 ${data.count} 条相关文档`, 'success');
            break;
            
        case 'mcp_checking':
            addLog('正在进行合规性校验...', 'info');
            break;
            
        case 'mcp_checked':
            const status = data.compliant ? '通过' : '未通过';
            const logType = data.compliant ? 'success' : 'warning';
            addLog(`合规性校验${status}: ${data.summary}`, logType);
            break;
            
        case 'chapter_completed':
            completedChapters++;
            addLog(`${data.description} 生成完成！`, 'success');
            updateChapterStatus(data.chapter, 'completed', data.execution_time.toFixed(1));
            updateProgress(completedChapters, totalChapters);
            break;
            
        case 'chapter_failed':
            addLog(`${data.description} 生成失败: ${data.error}`, 'error');
            updateChapterStatus(data.chapter, 'failed', data.error);
            break;
            
        case 'generation_completed':
            addLog(`所有章节生成完成！成功: ${data.completed}/${data.total}`, 'success');
            progressText.textContent = '生成完成！';
            controlPanel.style.display = 'none';
            resultPanel.style.display = 'block';
            break;
            
        case 'generation_interrupted':
            addLog('生成过程已中断', 'warning');
            progressText.textContent = '已中断';
            controlPanel.style.display = 'none';
            break;
            
        case 'generation_error':
            addLog(`生成过程出错: ${data.error}`, 'error');
            progressText.textContent = '出错';
            controlPanel.style.display = 'none';
            break;
            
        case 'heartbeat':
            // Ignore heartbeat events
            break;
            
        default:
            addLog(`未知事件: ${event}`, 'warning');
    }
}

// Start streaming
async function startStreaming(sessionId) {
    currentSessionId = sessionId;
    
    // Initialize UI
    initChapterCards();
    generateBtn.disabled = true;
    generateBtn.textContent = '生成中...';
    controlPanel.style.display = 'block';
    resultPanel.style.display = 'none';
    
    // Create EventSource for SSE
    eventSource = new EventSource(`${API_BASE_URL}/api/stream/${sessionId}`);
    
    eventSource.onopen = () => {
        addLog('已连接到服务器', 'success');
    };
    
    eventSource.addEventListener('generation_started', (e) => {
        const data = JSON.parse(e.data);
        handleSSEEvent('generation_started', data);
    });
    
    eventSource.addEventListener('chapter_started', (e) => {
        const data = JSON.parse(e.data);
        handleSSEEvent('chapter_started', data);
    });
    
    eventSource.addEventListener('rag_retrieving', (e) => {
        const data = JSON.parse(e.data);
        handleSSEEvent('rag_retrieving', data);
    });
    
    eventSource.addEventListener('rag_retrieved', (e) => {
        const data = JSON.parse(e.data);
        handleSSEEvent('rag_retrieved', data);
    });
    
    eventSource.addEventListener('mcp_checking', (e) => {
        const data = JSON.parse(e.data);
        handleSSEEvent('mcp_checking', data);
    });
    
    eventSource.addEventListener('mcp_checked', (e) => {
        const data = JSON.parse(e.data);
        handleSSEEvent('mcp_checked', data);
    });
    
    eventSource.addEventListener('chapter_completed', (e) => {
        const data = JSON.parse(e.data);
        handleSSEEvent('chapter_completed', data);
    });
    
    eventSource.addEventListener('chapter_failed', (e) => {
        const data = JSON.parse(e.data);
        handleSSEEvent('chapter_failed', data);
    });
    
    eventSource.addEventListener('generation_completed', (e) => {
        const data = JSON.parse(e.data);
        handleSSEEvent('generation_completed', data);
        eventSource.close();
    });
    
    eventSource.addEventListener('generation_interrupted', (e) => {
        const data = JSON.parse(e.data);
        handleSSEEvent('generation_interrupted', data);
        eventSource.close();
    });
    
    eventSource.addEventListener('generation_error', (e) => {
        const data = JSON.parse(e.data);
        handleSSEEvent('generation_error', data);
        eventSource.close();
    });
    
    eventSource.onerror = (error) => {
        addLog('连接错误', 'error');
        console.error('EventSource error:', error);
    };
}

// Control session
async function controlSession(action) {
    if (!currentSessionId) return;
    
    try {
        const response = await fetch(`${API_BASE_URL}/api/control/${currentSessionId}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ action })
        });
        
        if (response.ok) {
            addLog(`操作成功: ${action}`, 'success');
            
            if (action === 'pause') {
                isPaused = true;
                pauseBtn.style.display = 'none';
                resumeBtn.style.display = 'inline-block';
            } else if (action === 'resume') {
                isPaused = false;
                pauseBtn.style.display = 'inline-block';
                resumeBtn.style.display = 'none';
            } else if (action === 'interrupt') {
                if (eventSource) {
                    eventSource.close();
                }
                generateBtn.disabled = false;
                generateBtn.textContent = '开始生成';
                controlPanel.style.display = 'none';
            }
        } else {
            addLog('操作失败', 'error');
        }
    } catch (error) {
        addLog(`操作错误: ${error.message}`, 'error');
    }
}

// Form submission handler
projectForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    
    // Collect form data
    const projectInfo = {
        project_name: document.getElementById('projectName').value,
        description: document.getElementById('description').value,
        requirements: document.getElementById('requirements').value,
        tech_domain: document.getElementById('techDomain').value,
        budget: document.getElementById('budget').value,
        contract_type: document.getElementById('contractType').value,
        streaming: true
    };
    
    try {
        addLog('正在提交生成请求...', 'info');
        
        const response = await fetch(`${API_BASE_URL}/api/generate`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(projectInfo)
        });
        
        if (response.ok) {
            const data = await response.json();
            addLog(`生成请求已提交，会话ID: ${data.session_id}`, 'success');
            startStreaming(data.session_id);
        } else {
            const error = await response.json();
            addLog(`提交失败: ${error.detail}`, 'error');
        }
    } catch (error) {
        addLog(`提交错误: ${error.message}`, 'error');
    }
});

// Control button handlers
pauseBtn.addEventListener('click', () => controlSession('pause'));
resumeBtn.addEventListener('click', () => controlSession('resume'));
interruptBtn.addEventListener('click', () => controlSession('interrupt'));

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    addLog('系统已就绪，等待输入...', 'success');
    initChapterCards();
});
