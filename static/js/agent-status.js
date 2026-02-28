/**
 * Agent Status — Reasoning display, tool list, memory stats, TTS playback.
 */
class AgentStatus {
    constructor() {
        this.reasoningLog = document.getElementById('reasoningLog');
        this.toolsList = document.getElementById('toolsList');
        this.clearBtn = document.getElementById('clearReasoning');

        if (this.clearBtn) {
            this.clearBtn.addEventListener('click', () => this.clearReasoning());
        }
    }

    addReasoningStep(data) {
        if (!this.reasoningLog) return;

        // Remove empty state
        const empty = this.reasoningLog.querySelector('.reasoning-empty');
        if (empty) empty.remove();

        const step = document.createElement('div');
        step.className = 'reasoning-step';

        const state = data.state || 'thinking';
        const stateEmoji = {
            observing: '👁️', thinking: '🤔', planning: '📋',
            acting: '⚡', reflecting: '🔍', responding: '💬',
            error: '❌', completed: '✅'
        }[state] || '•';

        let html = `<span class="reasoning-state ${state}">${stateEmoji} ${state}</span>`;
        html += `<span class="reasoning-thought">${this._escapeHtml(data.step || '')}</span>`;

        if (data.action) {
            html += `<div class="reasoning-action">→ Tool: <code>${this._escapeHtml(data.action)}</code></div>`;
        }

        step.innerHTML = html;
        this.reasoningLog.appendChild(step);
        this.reasoningLog.scrollTop = this.reasoningLog.scrollHeight;
    }

    clearReasoning() {
        if (this.reasoningLog) {
            this.reasoningLog.innerHTML = '<div class="reasoning-empty">Agent reasoning will appear here during processing...</div>';
        }
    }

    updateTools(tools) {
        if (!this.toolsList) return;
        this.toolsList.innerHTML = '';

        if (Array.isArray(tools)) {
            tools.forEach(tool => {
                const name = typeof tool === 'string' ? tool : tool.name;
                const desc = typeof tool === 'object' ? tool.description : '';
                const badge = document.createElement('span');
                badge.className = 'tool-badge';
                badge.textContent = name;
                badge.title = desc;
                this.toolsList.appendChild(badge);
            });
        }
    }

    updateMemory(memory) {
        if (!memory) return;
        const convEl = document.getElementById('memConvCount');
        const ltEl = document.getElementById('memLtCount');
        const toolEl = document.getElementById('memToolCount');

        if (convEl) convEl.textContent = memory.conversation_count || 0;
        if (ltEl) ltEl.textContent = memory.long_term_count || 0;
    }

    updateToolCount(count) {
        const el = document.getElementById('memToolCount');
        if (el) el.textContent = count || 0;
    }

    playTTSAudio(base64Data, format = 'wav') {
        try {
            const bytes = atob(base64Data);
            const buffer = new Uint8Array(bytes.length);
            for (let i = 0; i < bytes.length; i++) buffer[i] = bytes.charCodeAt(i);
            const blob = new Blob([buffer], { type: `audio/${format}` });
            const url = URL.createObjectURL(blob);
            const audio = new Audio(url);
            audio.play().catch(err => console.warn('TTS playback failed:', err));
            audio.onended = () => URL.revokeObjectURL(url);
        } catch (err) {
            console.error('TTS audio error:', err);
        }
    }

    _escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Global instance
window.agentStatus = new AgentStatus();
