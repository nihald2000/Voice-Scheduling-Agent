/**
 * Calendar UI — Mini calendar grid, events list, calendar management.
 */
class CalendarUI {
    constructor() {
        this.currentDate = new Date();
        this.events = [];
        this.eventDates = new Set();

        this._setupNav();
        this.render();
        this.loadEvents();
    }

    _setupNav() {
        const prev = document.getElementById('calPrev');
        const next = document.getElementById('calNext');
        const refresh = document.getElementById('refreshCalendar');

        if (prev) prev.addEventListener('click', () => { this.currentDate.setMonth(this.currentDate.getMonth() - 1); this.render(); });
        if (next) next.addEventListener('click', () => { this.currentDate.setMonth(this.currentDate.getMonth() + 1); this.render(); });
        if (refresh) refresh.addEventListener('click', () => this.loadEvents());
    }

    render() {
        const monthEl = document.getElementById('calMonth');
        const gridEl = document.querySelector('.cal-grid');
        if (!gridEl) return;

        const year = this.currentDate.getFullYear();
        const month = this.currentDate.getMonth();

        if (monthEl) {
            monthEl.textContent = new Date(year, month).toLocaleDateString('en-US', { month: 'long', year: 'numeric' });
        }

        // Clear day cells (keep headers)
        const headers = gridEl.querySelectorAll('.cal-day-header');
        gridEl.innerHTML = '';
        headers.forEach(h => gridEl.appendChild(h));

        // First day of month
        const firstDay = new Date(year, month, 1).getDay();
        const daysInMonth = new Date(year, month + 1, 0).getDate();
        const daysInPrev = new Date(year, month, 0).getDate();
        const today = new Date();

        // Previous month fill
        for (let i = firstDay - 1; i >= 0; i--) {
            gridEl.appendChild(this._createDayEl(daysInPrev - i, true));
        }

        // Current month
        for (let d = 1; d <= daysInMonth; d++) {
            const isToday = d === today.getDate() && month === today.getMonth() && year === today.getFullYear();
            const dateStr = `${year}-${String(month + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
            const hasEvent = this.eventDates.has(dateStr);
            gridEl.appendChild(this._createDayEl(d, false, isToday, hasEvent));
        }

        // Next month fill
        const totalCells = firstDay + daysInMonth;
        const remaining = totalCells % 7 === 0 ? 0 : 7 - (totalCells % 7);
        for (let d = 1; d <= remaining; d++) {
            gridEl.appendChild(this._createDayEl(d, true));
        }
    }

    _createDayEl(day, otherMonth = false, isToday = false, hasEvent = false) {
        const el = document.createElement('div');
        el.className = 'cal-day';
        if (otherMonth) el.classList.add('other-month');
        if (isToday) el.classList.add('today');
        if (hasEvent) el.classList.add('has-event');
        el.textContent = day;
        return el;
    }

    async loadEvents() {
        const listEl = document.getElementById('eventsList');
        if (listEl) listEl.innerHTML = '<div class="events-loading">Loading events...</div>';

        try {
            const res = await fetch('/api/events?days=14');
            const data = await res.json();
            this.events = data.events || [];
            this._updateEventDates();
            this.render();
            this.renderEvents();
        } catch (err) {
            console.error('Failed to load events:', err);
            if (listEl) listEl.innerHTML = '<div class="events-empty">Could not load events</div>';
        }
    }

    updateEvents(events) {
        if (Array.isArray(events)) {
            this.events = events;
            this._updateEventDates();
            this.render();
            this.renderEvents();
        }
    }

    _updateEventDates() {
        this.eventDates.clear();
        this.events.forEach(e => {
            const start = e.start || e.start_datetime;
            if (start) {
                try {
                    const d = new Date(start);
                    this.eventDates.add(d.toISOString().slice(0, 10));
                } catch (_) {}
            }
        });
    }

    renderEvents() {
        const listEl = document.getElementById('eventsList');
        if (!listEl) return;

        if (!this.events.length) {
            listEl.innerHTML = '<div class="events-empty">📭 No upcoming events</div>';
            return;
        }

        listEl.innerHTML = '';

        // Sort by start time
        const sorted = [...this.events].sort((a, b) => {
            const ta = new Date(a.start || a.start_datetime || 0);
            const tb = new Date(b.start || b.start_datetime || 0);
            return ta - tb;
        });

        sorted.forEach(event => {
            const card = document.createElement('div');
            card.className = 'event-card';

            const title = event.title || event.summary || 'Untitled Event';
            const start = event.start || event.start_datetime;
            const location = event.location;

            let timeStr = '';
            if (start) {
                try {
                    const d = new Date(start);
                    timeStr = d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })
                        + ' · ' + d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
                } catch (_) {
                    timeStr = start;
                }
            }

            card.innerHTML = `
                <div class="event-title">${this._escapeHtml(title)}</div>
                <div class="event-time">${timeStr}</div>
                ${location ? `<div class="event-location">📍 ${this._escapeHtml(location)}</div>` : ''}
            `;

            listEl.appendChild(card);
        });
    }

    _escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Global instance
window.calendarUI = new CalendarUI();
