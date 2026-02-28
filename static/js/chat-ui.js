/**
 * Chat UI — Manages the chat interface, message rendering, and streaming.
 */
class ChatUI {
    constructor() {
        this.messagesEl = document.getElementById('chatMessages');
        this.inputEl = document.getElementById('chatInput');
        this.sendBtn = document.getElementById('sendBtn');
        this.typingEl = document.getElementById('typingIndicator');
        this.currentStreamEl = null;
        this.isStreaming = false;

        this._setupEvents();
        this._setupQuickActions();
    }

    _setupEvents() {
        // Send button
        if (this.sendBtn) {
            this.sendBtn.addEventListener('click', () => this.sendMessage());
        }

        // Enter key
        if (this.inputEl) {
            this.inputEl.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    this.sendMessage();
                }
            });

            // Auto-resize textarea
            this.inputEl.addEventListener('input', () => {
                this.inputEl.style.height = 'auto';
                this.inputEl.style.height = Math.min(this.inputEl.scrollHeight, 120) + 'px';
            });
        }
    }

    _setupQuickActions() {
        document.querySelectorAll('.quick-action-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                const message = btn.dataset.message;
                if (message) {
                    this.inputEl.value = message;
                    this.sendMessage();
                }
            });
        });
    }

    sendMessage() {
        const text = this.inputEl?.value.trim();
        if (!text || this.isStreaming) return;

        // Remove welcome message
        const welcome = this.messagesEl?.querySelector('.welcome-message');
        if (welcome) welcome.remove();

        // Add user bubble
        this.addMessage('user', text);

        // Send via WebSocket
        window.wsManager.send({ type: 'text_message', content: text });

        // Clear input
        this.inputEl.value = '';
        this.inputEl.style.height = 'auto';

        // Show typing
        this.showTyping(true);
        this.isStreaming = true;
    }

    addMessage(role, text, isVoice = false) {
        const bubble = document.createElement('div');
        bubble.className = `chat-bubble ${role}`;

        const avatar = document.createElement('div');
        avatar.className = 'chat-avatar';
        avatar.textContent = role === 'user' ? '👤' : '🤖';

        const content = document.createElement('div');
        content.className = 'chat-content';

        if (role === 'assistant') {
            content.innerHTML = this._formatMarkdown(text);
        } else {
            content.textContent = text;
        }

        const time = document.createElement('div');
        time.className = 'chat-timestamp';
        time.textContent = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

        const wrapper = document.createElement('div');
        wrapper.appendChild(content);
        wrapper.appendChild(time);

        bubble.appendChild(avatar);
        bubble.appendChild(wrapper);

        this.messagesEl?.appendChild(bubble);
        this._scrollToBottom();

        return content;
    }

    startStreaming() {
        // Remove welcome
        const welcome = this.messagesEl?.querySelector('.welcome-message');
        if (welcome) welcome.remove();

        const bubble = document.createElement('div');
        bubble.className = 'chat-bubble assistant';

        const avatar = document.createElement('div');
        avatar.className = 'chat-avatar';
        avatar.textContent = '🤖';

        const content = document.createElement('div');
        content.className = 'chat-content';
        content.innerHTML = '<span class="streaming-cursor"></span>';

        const time = document.createElement('div');
        time.className = 'chat-timestamp';
        time.textContent = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

        const wrapper = document.createElement('div');
        wrapper.appendChild(content);
        wrapper.appendChild(time);

        bubble.appendChild(avatar);
        bubble.appendChild(wrapper);

        this.messagesEl?.appendChild(bubble);
        this.currentStreamEl = content;
        this.currentStreamText = '';
        this.isStreaming = true;
        this._scrollToBottom();
    }

    appendStreamChunk(text) {
        if (!this.currentStreamEl) {
            this.startStreaming();
        }

        this.currentStreamText = (this.currentStreamText || '') + text;

        // Remove cursor, set content, re-add cursor
        this.currentStreamEl.innerHTML = this._formatMarkdown(this.currentStreamText) + '<span class="streaming-cursor"></span>';
        this._scrollToBottom();
    }

    endStreaming() {
        if (this.currentStreamEl) {
            // Remove cursor
            const cursor = this.currentStreamEl.querySelector('.streaming-cursor');
            if (cursor) cursor.remove();

            // Finalize markdown
            this.currentStreamEl.innerHTML = this._formatMarkdown(this.currentStreamText || '');
        }

        this.currentStreamEl = null;
        this.currentStreamText = '';
        this.isStreaming = false;
        this.showTyping(false);
    }

    showTyping(show) {
        if (this.typingEl) {
            this.typingEl.classList.toggle('hidden', !show);
        }
    }

    addTranscription(text) {
        const box = document.getElementById('transcriptBox');
        if (box) {
            box.innerHTML = `<strong>You said:</strong> "${text}"`;
        }

        // Also add as user message in chat
        const welcome = this.messagesEl?.querySelector('.welcome-message');
        if (welcome) welcome.remove();
        this.addMessage('user', `🎤 ${text}`, true);
    }

    _formatMarkdown(text) {
        if (!text) return '';

        return text
            // Bold
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            // Italic
            .replace(/\*(.*?)\*/g, '<em>$1</em>')
            // Code
            .replace(/`(.*?)`/g, '<code>$1</code>')
            // Links
            .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank">$1</a>')
            // Headers
            .replace(/^### (.*$)/gm, '<strong style="font-size:14px">$1</strong>')
            .replace(/^## (.*$)/gm, '<strong style="font-size:15px">$1</strong>')
            // Lists
            .replace(/^- (.*$)/gm, '• $1')
            .replace(/^\d+\. (.*$)/gm, '$&')
            // Line breaks
            .replace(/\n/g, '<br>');
    }

    _scrollToBottom() {
        if (this.messagesEl) {
            requestAnimationFrame(() => {
                this.messagesEl.scrollTop = this.messagesEl.scrollHeight;
            });
        }
    }
}

// Global instance
window.chatUI = new ChatUI();
