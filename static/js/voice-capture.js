/**
 * Voice Capture — Handles microphone recording, waveform visualization, and audio streaming.
 */
class VoiceCapture {
    constructor() {
        this.isRecording = false;
        this.mediaRecorder = null;
        this.audioContext = null;
        this.analyser = null;
        this.stream = null;
        this.chunks = [];
        this.animationId = null;
        this.canvas = document.getElementById('waveformCanvas');
        this.ctx = this.canvas ? this.canvas.getContext('2d') : null;

        this._setupUI();
    }

    _setupUI() {
        const orb = document.getElementById('voiceOrb');
        if (orb) {
            orb.addEventListener('click', () => this.toggle());
        }
    }

    async toggle() {
        if (this.isRecording) {
            this.stop();
        } else {
            await this.start();
        }
    }

    async start() {
        try {
            this.stream = await navigator.mediaDevices.getUserMedia({
                audio: { sampleRate: 16000, channelCount: 1, echoCancellation: true, noiseSuppression: true }
            });
        } catch (err) {
            console.error('Microphone access denied:', err);
            window.app?.toast('Microphone access denied. Please allow mic permissions.', 'error');
            return;
        }

        this.isRecording = true;
        this.chunks = [];

        // Setup AudioContext for visualization
        this.audioContext = new (window.AudioContext || window.webkitAudioContext)();
        const source = this.audioContext.createMediaStreamSource(this.stream);
        this.analyser = this.audioContext.createAnalyser();
        this.analyser.fftSize = 256;
        source.connect(this.analyser);

        // Setup MediaRecorder
        const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
            ? 'audio/webm;codecs=opus'
            : 'audio/webm';

        this.mediaRecorder = new MediaRecorder(this.stream, { mimeType });

        this.mediaRecorder.ondataavailable = (e) => {
            if (e.data.size > 0) this.chunks.push(e.data);
        };

        this.mediaRecorder.onstop = () => this._onRecordingComplete();

        this.mediaRecorder.start(250); // Collect data every 250ms

        // Notify server
        window.wsManager.send({ type: 'voice_start', sampleRate: 16000 });

        // Update UI
        this._setUI('recording');
        this._startVisualization();
    }

    stop() {
        if (!this.isRecording) return;
        this.isRecording = false;

        if (this.mediaRecorder && this.mediaRecorder.state !== 'inactive') {
            this.mediaRecorder.stop();
        }

        if (this.stream) {
            this.stream.getTracks().forEach(t => t.stop());
            this.stream = null;
        }

        this._stopVisualization();
        this._setUI('processing');
    }

    async _onRecordingComplete() {
        const blob = new Blob(this.chunks, { type: 'audio/webm' });
        this.chunks = [];

        // Convert to WAV for the backend
        try {
            const audioBuffer = await this._blobToAudioBuffer(blob);
            const wavBuffer = this._audioBufferToWav(audioBuffer);
            const base64 = this._arrayBufferToBase64(wavBuffer);

            // Send via WebSocket
            window.wsManager.send({ type: 'voice_chunk', data: base64 });
            window.wsManager.send({ type: 'voice_end' });
        } catch (err) {
            console.error('Audio conversion failed:', err);
            // Fallback: send raw blob
            const reader = new FileReader();
            reader.onloadend = () => {
                const base64 = reader.result.split(',')[1];
                window.wsManager.send({ type: 'voice_chunk', data: base64 });
                window.wsManager.send({ type: 'voice_end' });
            };
            reader.readAsDataURL(blob);
        }

        if (this.audioContext) {
            this.audioContext.close();
            this.audioContext = null;
        }

        // UI will be reset when response comes back
    }

    async _blobToAudioBuffer(blob) {
        const arrayBuffer = await blob.arrayBuffer();
        const ctx = new (window.AudioContext || window.webkitAudioContext)();
        const audioBuffer = await ctx.decodeAudioData(arrayBuffer);
        ctx.close();
        return audioBuffer;
    }

    _audioBufferToWav(audioBuffer) {
        const numChannels = 1;
        const sampleRate = audioBuffer.sampleRate;
        const data = audioBuffer.getChannelData(0);
        const length = data.length;

        const buffer = new ArrayBuffer(44 + length * 2);
        const view = new DataView(buffer);

        // WAV header
        const writeString = (offset, str) => {
            for (let i = 0; i < str.length; i++) view.setUint8(offset + i, str.charCodeAt(i));
        };

        writeString(0, 'RIFF');
        view.setUint32(4, 36 + length * 2, true);
        writeString(8, 'WAVE');
        writeString(12, 'fmt ');
        view.setUint32(16, 16, true);
        view.setUint16(20, 1, true); // PCM
        view.setUint16(22, numChannels, true);
        view.setUint32(24, sampleRate, true);
        view.setUint32(28, sampleRate * numChannels * 2, true);
        view.setUint16(32, numChannels * 2, true);
        view.setUint16(34, 16, true);
        writeString(36, 'data');
        view.setUint32(40, length * 2, true);

        // Write audio data
        let offset = 44;
        for (let i = 0; i < length; i++) {
            const sample = Math.max(-1, Math.min(1, data[i]));
            view.setInt16(offset, sample < 0 ? sample * 0x8000 : sample * 0x7FFF, true);
            offset += 2;
        }

        return buffer;
    }

    _arrayBufferToBase64(buffer) {
        const bytes = new Uint8Array(buffer);
        let binary = '';
        for (let i = 0; i < bytes.length; i++) {
            binary += String.fromCharCode(bytes[i]);
        }
        return btoa(binary);
    }

    _setUI(state) {
        const orb = document.getElementById('voiceOrb');
        const label = document.getElementById('voiceLabel');
        const micIcon = document.getElementById('micIcon');
        const stopIcon = document.getElementById('stopIcon');

        if (!orb) return;

        orb.classList.remove('recording', 'processing');
        label.classList.remove('recording', 'processing');

        switch (state) {
            case 'recording':
                orb.classList.add('recording');
                label.classList.add('recording');
                label.textContent = '🔴 Recording... Click to stop';
                micIcon.classList.add('hidden');
                stopIcon.classList.remove('hidden');
                break;
            case 'processing':
                orb.classList.add('processing');
                label.classList.add('processing');
                label.textContent = '⏳ Processing...';
                micIcon.classList.remove('hidden');
                stopIcon.classList.add('hidden');
                break;
            default:
                label.textContent = 'Click to speak';
                micIcon.classList.remove('hidden');
                stopIcon.classList.add('hidden');
        }
    }

    resetUI() {
        this._setUI('idle');
        this._clearWaveform();
    }

    _startVisualization() {
        if (!this.ctx || !this.analyser) return;

        const bufferLength = this.analyser.frequencyBinCount;
        const dataArray = new Uint8Array(bufferLength);

        const draw = () => {
            if (!this.isRecording) return;
            this.animationId = requestAnimationFrame(draw);

            this.analyser.getByteTimeDomainData(dataArray);

            const w = this.canvas.width;
            const h = this.canvas.height;

            this.ctx.fillStyle = '#161625';
            this.ctx.fillRect(0, 0, w, h);

            this.ctx.lineWidth = 2;
            this.ctx.strokeStyle = this.isRecording ? '#ef4444' : '#6366f1';
            this.ctx.beginPath();

            const sliceWidth = w / bufferLength;
            let x = 0;

            for (let i = 0; i < bufferLength; i++) {
                const v = dataArray[i] / 128.0;
                const y = (v * h) / 2;
                if (i === 0) this.ctx.moveTo(x, y);
                else this.ctx.lineTo(x, y);
                x += sliceWidth;
            }

            this.ctx.lineTo(w, h / 2);
            this.ctx.stroke();

            // Glow effect
            this.ctx.strokeStyle = this.isRecording ? 'rgba(239,68,68,0.3)' : 'rgba(99,102,241,0.3)';
            this.ctx.lineWidth = 6;
            this.ctx.stroke();
        };

        draw();
    }

    _stopVisualization() {
        if (this.animationId) {
            cancelAnimationFrame(this.animationId);
            this.animationId = null;
        }
    }

    _clearWaveform() {
        if (this.ctx && this.canvas) {
            const w = this.canvas.width;
            const h = this.canvas.height;
            this.ctx.fillStyle = '#161625';
            this.ctx.fillRect(0, 0, w, h);
            // Draw center line
            this.ctx.strokeStyle = 'rgba(99,102,241,0.15)';
            this.ctx.lineWidth = 1;
            this.ctx.beginPath();
            this.ctx.moveTo(0, h / 2);
            this.ctx.lineTo(w, h / 2);
            this.ctx.stroke();
        }
    }
}

// Global instance
window.voiceCapture = new VoiceCapture();
