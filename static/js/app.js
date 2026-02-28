/**
 * App — Main application orchestrator.
 * Wires together WebSocket, Voice, Chat, Calendar, and Agent Status.
 */
class App {
    constructor() {
        this._setupWSHandlers();
        this._setupMobileNav();
        this._loadInitialState();

        // Connect WebSocket
        window.wsManager.connect();
    }

    // ─── WebSocket Event Handlers ───

    _setupWSHandlers() {
        const ws = window.wsManager;

        ws.on('connected', (msg) => {
            console.log('Connected as:', msg.id);
            this.toast('Connected to agent', 'success');

            // Update model badge
            const badge = document.getElementById('modelBadge');
            if (badge && msg.model) badge.textContent = msg.model;

            // Update tools
            if (msg.tools) {
                window.agentStatus.updateTools(msg.tools);
                window.agentStatus.updateToolCount(msg.tools.length);
            }
        });

        ws.on('agent_thinking', (msg) => {
            window.agentStatus.addReasoningStep(msg);
            window.chatUI.showTyping(true);
        });

        ws.on('agent_response', (msg) => {
            if (msg.text) {
                window.chatUI.appendStreamChunk(msg.text);
            }
            if (msg.done) {
                window.chatUI.endStreaming();
                window.voiceCapture.resetUI();
                this._refreshStatus();
            }
        });

        ws.on('transcript_final', (msg) => {
            if (msg.text) {
                window.chatUI.addTranscription(msg.text);
            }
        });

        ws.on('tts_audio', (msg) => {
            if (msg.data) {
                window.agentStatus.playTTSAudio(msg.data, msg.format || 'wav');
            }
        });

        ws.on('calendar_update', (msg) => {
            if (msg.events) {
                window.calendarUI.updateEvents(msg.events);
            }
        });

        ws.on('voice_ack', () => {
            // Server acknowledged recording start
        });

        ws.on('error', (msg) => {
            console.error('Agent error:', msg.message);
            this.toast(msg.message || 'An error occurred', 'error');
            window.chatUI.endStreaming();
            window.voiceCapture.resetUI();
        });

        ws.on('connection_status', (msg) => {
            if (msg.status === 'disconnected') {
                this.toast('Connection lost. Reconnecting...', 'error');
            }
        });
    }

    // ─── Mobile Navigation ───

    _setupMobileNav() {
        document.querySelectorAll('.mobile-nav-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                const panelId = btn.dataset.panel;

                // Update nav buttons
                document.querySelectorAll('.mobile-nav-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');

                // Show/hide panels
                document.querySelectorAll('.panel').forEach(panel => {
                    if (panel.id === panelId) {
                        panel.classList.remove('hidden-mobile');
                    } else {
                        panel.classList.add('hidden-mobile');
                    }
                });
            });
        });

        // Default: show center panel on mobile
        if (window.innerWidth <= 768) {
            document.querySelectorAll('.panel').forEach(p => p.classList.add('hidden-mobile'));
            document.getElementById('panelCenter')?.classList.remove('hidden-mobile');
            document.querySelectorAll('.mobile-nav-btn').forEach(b => {
                b.classList.toggle('active', b.dataset.panel === 'panelCenter');
            });
        }
    }

    // ─── Load Initial State ───

    async _loadInitialState() {
        try {
            const res = await fetch('/api/agent/status');
            const data = await res.json();
            if (data.tools) {
                window.agentStatus.updateTools(data.tools);
                window.agentStatus.updateToolCount(data.tools.length);
            }
            if (data.memory) {
                window.agentStatus.updateMemory(data.memory);
            }
            if (data.model) {
                const badge = document.getElementById('modelBadge');
                if (badge) badge.textContent = data.model;
            }
        } catch (err) {
            console.warn('Could not load initial state:', err);
        }
    }

    async _refreshStatus() {
        try {
            const res = await fetch('/api/agent/status');
            const data = await res.json();
            if (data.memory) window.agentStatus.updateMemory(data.memory);
        } catch (_) {}
    }

    // ─── Toast Notifications ───

    toast(message, type = 'info') {
        const container = document.getElementById('toastContainer');
        if (!container) return;

        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.textContent = message;
        container.appendChild(toast);

        setTimeout(() => {
            if (toast.parentNode) toast.parentNode.removeChild(toast);
        }, 4000);
    }
}

// ─── Initialize App ───
document.addEventListener('DOMContentLoaded', () => {
    window.app = new App();
});
