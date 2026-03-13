/**
 * Marine Surveillance Dashboard JavaScript (Upgraded - Backward Compatible)
 */

class MarineDashboard {
    constructor() {
        this.updateInterval = 3000;
        this.timeInterval = 1000;
        this.isUpdating = true;

        this.modules = {
            stats: true,
            detections: true,
            activity: true,
            cameras: true,
            bess: false // future expansion
        };

        this.init();
    }

    init() {
        console.log('🌊 Initializing HydraCat Digital Twin Dashboard...');

        this.updateTime();
        this.updateAllData();
        this.startUpdateIntervals();
        this.setupEventListeners();

        console.log('✅ Dashboard initialized successfully');
    }

    /* =============================
       INTERVAL MANAGEMENT
    ============================== */

    startUpdateIntervals() {
        setInterval(() => this.updateTime(), this.timeInterval);

        setInterval(() => {
            if (this.isUpdating) this.updateAllData();
        }, this.updateInterval);
    }

    /* =============================
       TIME
    ============================== */

    updateTime() {
        const element = document.getElementById('current-time');
        if (!element) return;

        element.textContent = new Date().toLocaleTimeString();
    }

    /* =============================
       MASTER UPDATE
    ============================== */

    async updateAllData() {
        try {
            await Promise.all([
                this.modules.stats && this.updateSystemStats(),
                this.modules.detections && this.updateDetections(),
                this.modules.activity && this.updateActivity(),
                this.modules.cameras && this.updateCameraStats()
            ]);
        } catch (error) {
            console.error('Dashboard update error:', error);
        }
    }

    /* =============================
       SYSTEM STATS
    ============================== */

    async updateSystemStats() {
        const response = await fetch('/api/stats');
        if (!response.ok) return;

        const stats = await response.json();

        this.updateElement('total-today', stats.total_detections_today);
        this.updateElement('session-count', stats.session_detections);
        this.updateElement('alert-count', stats.active_alerts);
        this.updateElement('uptime', stats.system_uptime + '%');

        this.animateCounters();
    }

    /* =============================
       DETECTIONS
    ============================== */

    async updateDetections() {
        const tbody = document.getElementById('detection-tbody');
        if (!tbody) return;

        const response = await fetch('/api/detections');
        if (!response.ok) return;

        const detections = await response.json();
        tbody.innerHTML = '';

        detections.forEach(d => {
            const row = document.createElement('tr');
            row.innerHTML = `
                <td>${d.source}</td>
                <td>${d.type}</td>
                <td>${d.distance}</td>
                <td>
                    <span style="color:${this.getStatusColor(d.status)};font-weight:500;">
                        ${d.status}
                    </span>
                </td>
            `;
            tbody.appendChild(row);
        });
    }

    /* =============================
       ACTIVITY
    ============================== */

    async updateActivity() {
        const feed = document.getElementById('activity-feed');
        if (!feed) return;

        const response = await fetch('/api/activity');
        if (!response.ok) return;

        const activities = await response.json();
        feed.innerHTML = '';

        activities.slice(0, 8).forEach((a, i) => {
            const item = document.createElement('div');
            item.className = 'activity-item';
            item.innerHTML = `
                <div class="activity-time">${a.time}</div>
                <div class="activity-icon ${a.type}">
                    <i class="fas fa-${a.icon}"></i>
                </div>
                <div class="activity-content">
                    <strong>${a.title}</strong>
                    <small>${a.description}</small>
                </div>
            `;
            feed.appendChild(item);
        });
    }

    /* =============================
       CAMERA STATS
    ============================== */

    async updateCameraStats() {
        await this.updateSingleCamera(1, 'pc');
        await this.updateSingleCamera(2, 'underwater');
    }

    async updateSingleCamera(id, prefix) {
        const response = await fetch(`/api/camera/${id}/stats`);
        if (!response.ok) return;

        const stats = await response.json();

        this.updateElement(`${prefix}-objects`, stats.active_objects);
        this.updateElement(`${prefix}-accuracy`,
            stats.connected ? stats.accuracy + '%' : 'Offline');
    }

    /* =============================
       UTILITIES
    ============================== */

    updateElement(id, value) {
        const element = document.getElementById(id);
        if (!element) return;

        if (element.textContent !== String(value)) {
            element.textContent = value;
            element.style.transform = 'scale(1.1)';
            setTimeout(() => element.style.transform = 'scale(1)', 200);
        }
    }

    getStatusColor(status) {
        const colors = {
            Active: '#00d4aa',
            Tracking: '#74b9ff',
            Monitoring: '#fdcb6e',
            Warning: '#ff4757',
            Alert: '#ff4757'
        };
        return colors[status] || '#ffffff';
    }

    animateCounters() {
        ['total-today','session-count','alert-count'].forEach(id => {
            const el = document.getElementById(id);
            if (!el) return;
            el.style.textShadow = '0 0 15px rgba(0,212,170,0.8)';
            setTimeout(() =>
                el.style.textShadow = '0 0 10px rgba(0,212,170,0.5)'
            , 300);
        });
    }

    /* =============================
       CONTROLS
    ============================== */

    toggleUpdates() {
        this.isUpdating = !this.isUpdating;
        this.showNotification(
            this.isUpdating ? 'Auto-updates enabled' : 'Auto-updates paused',
            this.isUpdating ? 'success' : 'warning'
        );
    }

    refreshData() {
        this.showNotification('Refreshing data...', 'info');
        this.updateAllData();
    }

    showNotification(message, type='info') {
        const notification = document.createElement('div');
        notification.style.cssText = `
            position:fixed;
            top:20px;
            right:20px;
            padding:1rem;
            background:rgba(26,26,46,0.95);
            border-left:4px solid ${this.getNotificationColor(type)};
            border-radius:8px;
            z-index:9999;
        `;
        notification.textContent = message;
        document.body.appendChild(notification);

        setTimeout(() => document.body.removeChild(notification), 3000);
    }

    getNotificationColor(type) {
        return {
            success:'#00b894',
            error:'#ff4757',
            warning:'#fdcb6e',
            info:'#74b9ff'
        }[type] || '#74b9ff';
    }
}

/* =============================
   INITIALIZATION
============================= */

document.addEventListener('DOMContentLoaded', () => {
    window.marineDashboard = new MarineDashboard();
});