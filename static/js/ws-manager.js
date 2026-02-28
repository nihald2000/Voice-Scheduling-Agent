/**
 * WebSocket Manager — Handles connection lifecycle, reconnection, heartbeat.
 */
class WSManager {
    constructor() {
        this.ws = null;
        this.url = this._buildURL();
        this.handlers = {};
        this.reconnectDelay = 1000;
        this.maxReconnectDelay = 30000;
        this.heartbeatInterval = null;
        this.connectionId = null;
        this.isConnected = false;
        this._reconnectTimer = null;
    }

    _buildURL() {
        const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
        return `${proto}//${location.host}/ws`;
    }

    connect() {
        if (this.ws && (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING)) {
            return;
        }

        this._setStatus('reconnecting');

        try {
            this.ws = new WebSocket(this.url);
        } catch (e) {
            console.error('WS creation failed:', e);
            this._scheduleReconnect();
            return;
        }

        this.ws.onopen = () => {
            console.log('WS connected');
            this.isConnected = true;
            this.reconnectDelay = 1000;
            this._setStatus('connected');
            this._startHeartbeat();
        };

        this.ws.onmessage = (event) => {
            try {
                const msg = JSON.parse(event.data);
                this._dispatch(msg);
            } catch (e) {
                console.error('WS parse error:', e);
            }
        };

        this.ws.onclose = (event) => {
            console.log('WS closed:', event.code, event.reason);
            this.isConnected = false;
            this._stopHeartbeat();
            this._setStatus('disconnected');
            this._scheduleReconnect();
        };

        this.ws.onerror = (error) => {
            console.error('WS error:', error);
        };
    }

    send(data) {
        if (this.ws && this.ws.readyState === WebSocket.OPEN) {
            this.ws.send(JSON.stringify(data));
            return true;
        }
        console.warn('WS not open, cannot send');
        return false;
    }

    on(type, handler) {
        if (!this.handlers[type]) this.handlers[type] = [];
        this.handlers[type].push(handler);
    }

    off(type, handler) {
        if (this.handlers[type]) {
            this.handlers[type] = this.handlers[type].filter(h => h !== handler);
        }
    }

    _dispatch(msg) {
        const type = msg.type;
        if (type === 'pong') return;

        if (type === 'connected') {
            this.connectionId = msg.id;
        }

        const handlers = this.handlers[type] || [];
        handlers.forEach(h => {
            try { h(msg); } catch (e) { console.error(`Handler error [${type}]:`, e); }
        });

        // Also dispatch to wildcard handlers
        (this.handlers['*'] || []).forEach(h => {
            try { h(msg); } catch (e) { console.error('Wildcard handler error:', e); }
        });
    }

    _setStatus(status) {
        const el = document.getElementById('connectionStatus');
        if (el) {
            el.className = 'connection-status ' + status;
            const text = el.querySelector('.status-text');
            if (text) {
                const labels = { connected: 'Connected', disconnected: 'Disconnected', reconnecting: 'Reconnecting...' };
                text.textContent = labels[status] || status;
            }
        }
        this._dispatch({ type: 'connection_status', status });
    }

    _startHeartbeat() {
        this._stopHeartbeat();
        this.heartbeatInterval = setInterval(() => {
            this.send({ type: 'ping' });
        }, 30000);
    }

    _stopHeartbeat() {
        if (this.heartbeatInterval) {
            clearInterval(this.heartbeatInterval);
            this.heartbeatInterval = null;
        }
    }

    _scheduleReconnect() {
        if (this._reconnectTimer) return;
        console.log(`Reconnecting in ${this.reconnectDelay}ms...`);
        this._setStatus('reconnecting');
        this._reconnectTimer = setTimeout(() => {
            this._reconnectTimer = null;
            this.connect();
        }, this.reconnectDelay);
        this.reconnectDelay = Math.min(this.reconnectDelay * 2, this.maxReconnectDelay);
    }

    disconnect() {
        if (this._reconnectTimer) {
            clearTimeout(this._reconnectTimer);
            this._reconnectTimer = null;
        }
        this._stopHeartbeat();
        if (this.ws) {
            this.ws.onclose = null;
            this.ws.close();
            this.ws = null;
        }
        this.isConnected = false;
        this._setStatus('disconnected');
    }
}

// Global instance
window.wsManager = new WSManager();
