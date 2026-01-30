// 初始化页面
document.addEventListener('DOMContentLoaded', function() {
    const chatForm = document.getElementById('chat-form');
    const userInput = document.getElementById('user-input');
    const chatContainer = document.getElementById('chat-container');

    // 监听输入框高度变化
    userInput.addEventListener('input', function() {
        this.style.height = 'auto';
        this.style.height = Math.min(this.scrollHeight, 120) + 'px';
    });

    // 监听表单提交
    chatForm.addEventListener('submit', function(e) {
        e.preventDefault();
        const message = userInput.value.trim();
        if (message) {
            addMessage('user', message);
            userInput.value = '';
            userInput.style.height = 'auto';
            sendMessage(message);
        }
    });

    // ✅ 修改：返回 <div> 元素，以便后续更新文本
    function addMessage(type, content) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${type}-message`;

        const avatar =
            type === 'user' ? '👤' :
            type === 'ai'   ? '🤖' :
            '📢';

        // 创建 <div> 并保留引用
        const contentP = document.createElement('div');
        contentP.innerHTML = content || '';

        messageDiv.innerHTML = `<div class="message-avatar">${avatar}</div>`;
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        contentDiv.appendChild(contentP);
        messageDiv.appendChild(contentDiv);

        chatContainer.appendChild(messageDiv);
        chatContainer.scrollTop = chatContainer.scrollHeight;

        return contentP; // 👈 关键：返回可更新的 <div>
    }

    // 添加图表容器
    function addChartContainer() {
        const chartDiv = document.createElement('div');
        chartDiv.className = 'message ai-message';
        // 给外层容器加一个类名，方便CSS控制
        chartDiv.classList.add('chart-message-wrapper');

        const chartId = 'echarts-container-' + Date.now();

        chartDiv.innerHTML = `
            <div class="message-avatar">🤖</div>
            <div class="message-content chart-content-wrapper">
                <div id="${chartId}" class="echarts-chart-box"></div>
            </div>
        `;

        chatContainer.appendChild(chartDiv);
        // 强制触发重排，确保容器尺寸计算完成
        chartDiv.offsetHeight;
        chatContainer.scrollTop = chatContainer.scrollHeight;

        return chartId;
    }

    // 2. 重构 renderChart：强制宽度 + 延迟初始化
    function renderChart(echartsJson) {
        try {
            const chartConfig = JSON.parse(echartsJson);
            const chartId = addChartContainer();
            const chartDom = document.getElementById(chartId);

            // 第一步：强制设置容器样式（优先级最高）
            Object.assign(chartDom.style, {
                width: '100% !important',
                height: '500px !important',
                minWidth: '300px', // 兜底最小宽度
                boxSizing: 'border-box'
            });

            // 第二步：延迟初始化（等 DOM 完全渲染）
            setTimeout(() => {
                // 再次确认容器尺寸
                chartDom.style.width = `${chartDom.parentElement.clientWidth}px`;

                // 初始化 ECharts
                const myChart = echarts.init(chartDom);
                myChart.setOption(chartConfig);

                // 第三步：立即 resize 并绑定响应式
                myChart.resize();
                window.addEventListener('resize', () => {
                    myChart.resize();
                });

                console.log('[前端] 图表渲染成功，容器宽度:', chartDom.clientWidth);
            }, 100); // 100ms 延迟确保布局完成

        } catch (error) {
            console.error('[前端] 图表渲染失败:', error);
            addMessage('ai', '❌ 图表渲染失败：' + error.message);
        }
    }

    // 显示加载状态
    function showLoading() {
        const loadingDiv = document.createElement('div');
        loadingDiv.className = 'message ai-message';
        loadingDiv.id = 'loading-indicator';

        loadingDiv.innerHTML = `
            <div class="message-avatar">🤖</div>
            <div class="message-content">
                <div class="loading">
                    <span>正在分析...</span>
                    <div class="loading-dots">
                        <div class="loading-dot"></div>
                        <div class="loading-dot"></div>
                        <div class="loading-dot"></div>
                    </div>
                </div>
            </div>
        `;

        chatContainer.appendChild(loadingDiv);
        chatContainer.scrollTop = chatContainer.scrollHeight;
    }

    // 隐藏加载状态
    function hideLoading() {
        const loadingDiv = document.getElementById('loading-indicator');
        if (loadingDiv) {
            loadingDiv.remove();
        }
    }

    // 显示人工干预对话框
    function showInterventionDialog(payload) {
        const intervention = payload.intervention || {};
        const title = intervention.title || '人工干预';
        const message = intervention.message || '需要你进行选择后才能继续。';
        const items = Array.isArray(intervention.items) ? intervention.items : [];

        // 创建对话框容器
        const dialog = document.createElement('div');
        dialog.className = 'intervention-dialog';
        dialog.id = 'intervention-dialog';

        // 构建对话框内容
        let content = `
            <div class="intervention-dialog-content">
                <h3>${title}</h3>
                <p>${message}</p>
                <form id="intervention-form">
                    <input type="hidden" id="chat-session-id" value="${payload.chat_session_id}">
        `;

        // 添加每个干预项的选择（统一协议）
        items.forEach((item, index) => {
            const label = item.label || `选项 ${index + 1}`;
            content += `
                <div class="intervention-item">
                    <h4>${label}</h4>
                    <p>请选择：</p>
                    <select name="intervention_${index}" id="intervention_${index}" required>
                        <option value="">-- 请选择 --</option>
            `;

            const options = Array.isArray(item.options) ? item.options : [];
            options.forEach(option => {
                const value = (option && option.value) ? option.value : '';
                const optLabel = (option && option.label) ? option.label : value;
                content += `<option value="${value}">${optLabel}</option>`;
            });

            content += `
                    </select>
                    <input type="hidden" name="key_${index}" value="${item.key || ''}">
                </div>
            `;
        });

        // 添加提交和取消按钮
        content += `
                    <div class="intervention-actions">
                        <button type="submit" class="btn btn-primary">确认</button>
                        <button type="button" class="btn btn-cancel" onclick="closeInterventionDialog()">取消</button>
                    </div>
                </form>
            </div>
        `;

        dialog.innerHTML = content;
        document.body.appendChild(dialog);

        // 绑定表单提交事件
        const form = document.getElementById('intervention-form');
        form.addEventListener('submit', function(e) {
            e.preventDefault();
            submitIntervention(payload);
        });
    }

    // 关闭人工干预对话框
    window.closeInterventionDialog = function() {
        const dialog = document.getElementById('intervention-dialog');
        if (dialog) {
            dialog.remove();
        }
    }

    // 提交人工干预数据
    function submitIntervention(payload) {
        const chatSessionId = document.getElementById('chat-session-id').value;
        const intervention = payload.intervention || {};
        const items = Array.isArray(intervention.items) ? intervention.items : [];

        // 收集用户选择
        const interventionData = {};
        items.forEach((item, index) => {
            const selectElement = document.getElementById(`intervention_${index}`);
            const selectedValue = selectElement.value;
            const key = item.key || document.querySelector(`input[name="key_${index}"]`).value;
            interventionData[key] = selectedValue;
        });

        // 关闭对话框
        closeInterventionDialog();

        // 显示加载状态
        showLoading();

        // 发送干预请求（统一走 /api/chat）
        streamChat({ chat_session_id: chatSessionId, intervention_data: interventionData }, { showAiMessage: true });
    }

    // 统一的流式请求入口（/api/chat）
    async function streamChat(payload, options = {}) {
        const { showAiMessage = true } = options;
        try {
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });

            if (!response.ok) throw new Error('网络响应错误');

            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = '';

            let aiMessageContent = null;
            let fullResponse = '';
            if (showAiMessage) {
                aiMessageContent = addMessage('ai', '');
            }

            function handleEvent(eventData) {
                if (eventData.type === 'stream') {
                    fullResponse += eventData.token;
                    if (aiMessageContent) aiMessageContent.innerHTML = fullResponse;
                } else if (eventData.type === 'echarts') {
                    renderChart(eventData.echarts_json);
                } else if (eventData.type === 'intervention_request') {
                    hideLoading();
                    showInterventionDialog(eventData);
                } else if (eventData.type === 'error') {
                    hideLoading();
                    addMessage('ai', '❌ ' + (eventData.message || '发生错误'));
                } else if (eventData.type === 'done') {
                    hideLoading();
                }
            }

            function processStream({ done, value }) {
                if (done) {
                    hideLoading();
                    return;
                }

                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split('\n\n');
                buffer = lines.pop() || '';

                for (const line of lines) {
                    if (!line.startsWith('data: ')) continue;
                    const data = line.substring(6);
                    try {
                        handleEvent(JSON.parse(data));
                    } catch (e) {
                        console.error('解析 SSE 数据失败:', e);
                    }
                }

                return reader.read().then(processStream);
            }

            return reader.read().then(processStream);
        } catch (error) {
            hideLoading();
            console.error('请求失败:', error);
            addMessage('ai', '❌ 请求失败：' + error.message);
        }
    }

    // 发送用户消息到后端
    async function sendMessage(message) {
        // 显示加载状态
        showLoading();

        try {
            await streamChat({ user_question: message, history: {} }, { showAiMessage: true });
        } catch (error) {
            hideLoading();
            console.error('发送消息失败:', error);
            addMessage('ai', '❌ 发送消息失败：' + error.message);
        }
    }
});

