/**
 * Stream Companion Web Interface JavaScript
 * Handles real-time updates, user interactions, and API communication
 */

class StreamCompanionUI {
    constructor() {
        this.updateInterval = null;
        this.isUpdating = false;
        this.lastUpdate = null;
        
        this.init();
    }
    
    init() {
        console.log('Initializing Stream Companion UI...');
        
        // Setup event listeners
        this.setupEventListeners();
        
        // Setup tabs
        this.setupTabs();
        
        // Start auto-refresh
        this.startAutoRefresh();
        
        // Initial load
        this.updateDashboard();
        
        console.log('Stream Companion UI initialized');
    }
    
    setupEventListeners() {
        // Refresh button
        const refreshBtn = document.getElementById('refresh-btn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => this.updateDashboard());
        }
        
        // Test audio button
        const testAudioBtn = document.getElementById('test-audio-btn');
        if (testAudioBtn) {
            testAudioBtn.addEventListener('click', () => this.testAudio());
        }
        
        // Send message button
        const sendMessageBtn = document.getElementById('send-message-btn');
        if (sendMessageBtn) {
            sendMessageBtn.addEventListener('click', () => this.sendChatMessage());
        }
        
        // Generate AI response button
        const generateAIBtn = document.getElementById('generate-ai-btn');
        if (generateAIBtn) {
            generateAIBtn.addEventListener('click', () => this.generateAIResponse());
        }
        
        // Config save button
        const saveConfigBtn = document.getElementById('save-config-btn');
        if (saveConfigBtn) {
            saveConfigBtn.addEventListener('click', () => this.saveConfig());
        }
        
        // Message input enter key
        const messageInput = document.getElementById('message-input');
        if (messageInput) {
            messageInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter') {
                    this.sendChatMessage();
                }
            });
        }
    }
    
    setupTabs() {
        const tabs = document.querySelectorAll('.tab');
        tabs.forEach(tab => {
            tab.addEventListener('click', () => {
                const targetId = tab.dataset.tab;
                this.switchTab(targetId);
            });
        });
    }
    
    switchTab(tabId) {
        // Remove active class from all tabs and content
        document.querySelectorAll('.tab').forEach(tab => tab.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(content => content.classList.remove('active'));
        
        // Add active class to selected tab and content
        const selectedTab = document.querySelector(`[data-tab="${tabId}"]`);
        const selectedContent = document.getElementById(tabId);
        
        if (selectedTab && selectedContent) {
            selectedTab.classList.add('active');
            selectedContent.classList.add('active');
            
            // Load tab-specific data
            if (tabId === 'logs') {
                this.loadLogs();
            } else if (tabId === 'config') {
                this.loadConfig();
            } else if (tabId === 'stats') {
                this.loadStats();
            }
        }
    }
    
    startAutoRefresh() {
        this.updateInterval = setInterval(() => {
            if (!this.isUpdating) {
                this.updateDashboard();
            }
        }, 5000); // Update every 5 seconds
    }
    
    stopAutoRefresh() {
        if (this.updateInterval) {
            clearInterval(this.updateInterval);
            this.updateInterval = null;
        }
    }
    
    async updateDashboard() {
        if (this.isUpdating) return;
        
        this.isUpdating = true;
        this.showLoading();
        
        try {
            const response = await this.apiRequest('/api/status');
            if (response.success) {
                this.updateStatusDisplay(response.data);
                this.lastUpdate = new Date();
                this.updateLastRefreshTime();
            } else {
                this.showError('Failed to update status: ' + response.error);
            }
        } catch (error) {
            this.showError('Connection error: ' + error.message);
        } finally {
            this.isUpdating = false;
            this.hideLoading();
        }
    }
    
    updateStatusDisplay(status) {
        // Update overall status
        this.updateElement('app-status', 
            status.running ? 'Running' : 'Stopped',
            status.running ? 'online' : 'offline'
        );
        
        // Update audio status
        if (status.audio_status) {
            this.updateElement('audio-status',
                status.audio_status.initialized ? 'Ready' : 'Error',
                status.audio_status.initialized ? 'online' : 'offline'
            );
            
            this.updateElement('audio-recording',
                status.audio_status.recording ? 'Recording' : 'Idle'
            );
            
            this.updateElement('audio-last-transcript',
                status.audio_status.last_transcript || 'None'
            );
        }
        
        // Update chat status
        if (status.chat_status) {
            this.updateElement('chat-status',
                status.chat_status.connected ? 'Connected' : 'Disconnected',
                status.chat_status.connected ? 'online' : 'offline'
            );
            
            this.updateElement('chat-platform',
                status.chat_status.platform || 'None'
            );
            
            this.updateElement('chat-channel',
                status.chat_status.channel || 'None'
            );
            
            this.updateElement('viewer-count',
                status.chat_status.viewer_count || 0
            );
        }
        
        // Update AI status
        if (status.ai_status) {
            this.updateElement('ai-status',
                status.ai_status.api_available ? 'Available' : 'Unavailable',
                status.ai_status.api_available ? 'online' : 'offline'
            );
            
            this.updateElement('ai-response-count',
                status.ai_status.response_count || 0
            );
            
            this.updateElement('ai-sentiment',
                status.ai_status.current_sentiment || 'neutral'
            );
        }
        
        // Update context display
        if (status.context) {
            this.updateElement('current-transcript',
                status.context.audio_transcript || 'No recent audio'
            );
            
            this.updateChatMessages(status.context.chat_messages || []);
        }
    }
    
    updateChatMessages(messages) {
        const container = document.getElementById('recent-messages');
        if (!container) return;
        
        container.innerHTML = '';
        
        if (messages.length === 0) {
            container.innerHTML = '<div class="text-center">No recent messages</div>';
            return;
        }
        
        messages.slice(-5).forEach(msg => {
            const msgElement = document.createElement('div');
            msgElement.className = 'mb-10';
            msgElement.innerHTML = `
                <strong>${this.escapeHtml(msg.username || 'Unknown')}:</strong>
                ${this.escapeHtml(msg.content || '')}
            `;
            container.appendChild(msgElement);
        });
    }
    
    updateElement(id, content, statusClass = null) {
        const element = document.getElementById(id);
        if (element) {
            element.textContent = content;
            
            if (statusClass && element.classList.contains('status-indicator')) {
                element.className = `status-indicator ${statusClass}`;
            }
        }
    }
    
    async testAudio() {
        const button = document.getElementById('test-audio-btn');
        const originalText = button.textContent;
        
        button.textContent = 'Testing...';
        button.disabled = true;
        
        try {
            const response = await this.apiRequest('/api/audio/test');
            if (response.success) {
                this.showSuccess('Audio test completed');
            } else {
                this.showError('Audio test failed: ' + response.error);
            }
        } catch (error) {
            this.showError('Audio test error: ' + error.message);
        } finally {
            button.textContent = originalText;
            button.disabled = false;
        }
    }
    
    async sendChatMessage() {
        const input = document.getElementById('message-input');
        const button = document.getElementById('send-message-btn');
        
        if (!input || !input.value.trim()) {
            this.showError('Please enter a message');
            return;
        }
        
        const message = input.value.trim();
        const originalText = button.textContent;
        
        button.textContent = 'Sending...';
        button.disabled = true;
        
        try {
            const response = await this.apiRequest('/api/chat/send', {
                method: 'POST',
                body: JSON.stringify({ message })
            });
            
            if (response.success) {
                this.showSuccess('Message sent');
                input.value = '';
            } else {
                this.showError('Failed to send message: ' + response.error);
            }
        } catch (error) {
            this.showError('Send error: ' + error.message);
        } finally {
            button.textContent = originalText;
            button.disabled = false;
        }
    }
    
    async generateAIResponse() {
        const button = document.getElementById('generate-ai-btn');
        const originalText = button.textContent;
        
        button.textContent = 'Generating...';
        button.disabled = true;
        
        try {
            const response = await this.apiRequest('/api/ai/generate', {
                method: 'POST'
            });
            
            if (response.success) {
                this.showSuccess('AI response generated: ' + response.data.response);
            } else {
                this.showError('Failed to generate response: ' + response.error);
            }
        } catch (error) {
            this.showError('Generation error: ' + error.message);
        } finally {
            button.textContent = originalText;
            button.disabled = false;
        }
    }
    
    async loadLogs() {
        const container = document.getElementById('logs-container');
        if (!container) return;
        
        try {
            const response = await this.apiRequest('/api/logs');
            if (response.success) {
                container.innerHTML = '';
                
                response.data.forEach(line => {
                    const logElement = document.createElement('div');
                    logElement.className = 'log-line';
                    
                    // Add appropriate class based on log level
                    if (line.includes('ERROR')) {
                        logElement.classList.add('error');
                    } else if (line.includes('WARNING')) {
                        logElement.classList.add('warning');
                    } else {
                        logElement.classList.add('info');
                    }
                    
                    logElement.textContent = line;
                    container.appendChild(logElement);
                });
                
                // Scroll to bottom
                container.scrollTop = container.scrollHeight;
            }
        } catch (error) {
            console.error('Error loading logs:', error);
        }
    }
    
    async loadConfig() {
        try {
            const response = await this.apiRequest('/api/config');
            if (response.success) {
                const textarea = document.getElementById('config-editor');
                if (textarea) {
                    textarea.value = JSON.stringify(response.data, null, 2);
                }
            }
        } catch (error) {
            console.error('Error loading config:', error);
        }
    }
    
    async saveConfig() {
        const textarea = document.getElementById('config-editor');
        const button = document.getElementById('save-config-btn');
        
        if (!textarea) return;
        
        const originalText = button.textContent;
        button.textContent = 'Saving...';
        button.disabled = true;
        
        try {
            const config = JSON.parse(textarea.value);
            
            const response = await this.apiRequest('/api/config', {
                method: 'POST',
                body: JSON.stringify(config)
            });
            
            if (response.success) {
                this.showSuccess('Configuration saved successfully');
            } else {
                this.showError('Failed to save config: ' + response.error);
            }
        } catch (error) {
            if (error instanceof SyntaxError) {
                this.showError('Invalid JSON format');
            } else {
                this.showError('Save error: ' + error.message);
            }
        } finally {
            button.textContent = originalText;
            button.disabled = false;
        }
    }
    
    async loadStats() {
        try {
            const response = await this.apiRequest('/api/stats');
            if (response.success) {
                const stats = response.data;
                
                this.updateElement('total-transcripts', stats.total_transcripts || 0);
                this.updateElement('total-chat-messages', stats.total_chat_messages || 0);
                this.updateElement('total-ai-responses', stats.total_ai_responses || 0);
                this.updateElement('total-errors', stats.total_errors || 0);
            }
        } catch (error) {
            console.error('Error loading stats:', error);
        }
    }
    
    async apiRequest(url, options = {}) {
        const defaultOptions = {
            method: 'GET',
            headers: {
                'Content-Type': 'application/json',
            }
        };
        
        const response = await fetch(url, { ...defaultOptions, ...options });
        return await response.json();
    }
    
    showLoading() {
        const spinner = document.querySelector('.spinner');
        if (spinner) {
            spinner.style.display = 'inline-block';
        }
    }
    
    hideLoading() {
        const spinner = document.querySelector('.spinner');
        if (spinner) {
            spinner.style.display = 'none';
        }
    }
    
    showSuccess(message) {
        this.showNotification(message, 'success');
    }
    
    showError(message) {
        this.showNotification(message, 'error');
    }
    
    showNotification(message, type = 'info') {
        // Remove existing notifications
        const existing = document.querySelector('.notification');
        if (existing) {
            existing.remove();
        }
        
        // Create new notification
        const notification = document.createElement('div');
        notification.className = `alert alert-${type} notification`;
        notification.textContent = message;
        notification.style.position = 'fixed';
        notification.style.top = '20px';
        notification.style.right = '20px';
        notification.style.zIndex = '1000';
        notification.style.maxWidth = '400px';
        
        document.body.appendChild(notification);
        
        // Auto-remove after 5 seconds
        setTimeout(() => {
            if (notification.parentNode) {
                notification.remove();
            }
        }, 5000);
    }
    
    updateLastRefreshTime() {
        const element = document.getElementById('last-update');
        if (element && this.lastUpdate) {
            element.textContent = this.lastUpdate.toLocaleTimeString();
        }
    }
    
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Initialize the UI when the page loads
document.addEventListener('DOMContentLoaded', () => {
    window.streamCompanionUI = new StreamCompanionUI();
});
