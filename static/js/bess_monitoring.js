/* =========================================
   CHART CREATION
========================================= */

function createChart(id, color) {
    return new Chart(document.getElementById(id), {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                data: [],
                borderColor: color,
                borderWidth: 2,
                tension: 0.3,
                pointRadius: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            aspectRatio: 3,
            plugins: { legend: { display: false }},
            scales: {
                x: { display: false },
                y: { grid: { color: 'rgba(255,255,255,0.05)' }}
            }
        }
    });
}

const voltageChart = createChart('voltageChart', '#00d4aa');
const currentChart = createChart('currentChart', '#74b9ff');
const tempChart = createChart('tempChart', '#ff7675');


/* =========================================
   MAP INITIALIZATION
========================================= */

const map = L.map('map').setView([37.7749, -122.4194], 15);

L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png')
.addTo(map);


/* =========================================
   CUSTOM ICONS
========================================= */

const startIcon = L.icon({
    iconUrl: 'https://cdn-icons-png.flaticon.com/512/684/684908.png',
    iconSize: [32, 32],
    iconAnchor: [16, 32]
});

const destIcon = L.icon({
    iconUrl: 'https://cdn-icons-png.flaticon.com/512/149/149059.png',
    iconSize: [32, 32],
    iconAnchor: [16, 32]
});

const robotIcon = L.icon({
    iconUrl: 'https://cdn-icons-png.flaticon.com/512/4712/4712027.png',
    iconSize: [38, 38],
    iconAnchor: [19, 38]
});

let startMarker = null;
let destMarker = null;
let movingMarker = null;
let pathLine = null;


/* =========================================
   SELECTORS
========================================= */

let selectedHealthBattery = "left";
let selectedChartBattery = "control";

document.addEventListener("DOMContentLoaded", function () {

    const healthSelector = document.getElementById("batterySelector");
    const chartSelector = document.getElementById("chartBatterySelector");

    if (healthSelector) {
        healthSelector.onchange = function () {
            selectedHealthBattery = this.value;
            console.log("Health battery:", selectedHealthBattery);
        };
    }

    if (chartSelector) {
        chartSelector.onchange = function () {
            selectedChartBattery = this.value;
            console.log("Chart battery:", selectedChartBattery);
        };
    }
});


/* =========================================
   CHART PUSH FUNCTION
========================================= */

function push(chart, value) {
    const max = 20;

    chart.data.labels.push('');
    chart.data.datasets[0].data.push(value);

    if (chart.data.labels.length > max) {
        chart.data.labels.shift();
        chart.data.datasets[0].data.shift();
    }

    chart.update();
}


/* =========================================
   MAIN UPDATE LOOP
========================================= */

async function update() {

    try {

        const res = await fetch('/api/bess/live');
        const data = await res.json();

        /* ------------------------
           UPDATE CHARTS
        ------------------------- */

        if (data.batteries && data.batteries[selectedChartBattery]) {

            const chartBattery = data.batteries[selectedChartBattery];

            push(voltageChart, chartBattery.voltage);
            push(currentChart, chartBattery.current);
            push(tempChart, chartBattery.temperature);
        }

        /* ------------------------
           UPDATE MISSION PANEL
        ------------------------- */

        document.getElementById('latValue').innerText =
            data.latitude.toFixed(6);

        document.getElementById('lonValue').innerText =
            data.longitude.toFixed(6);

        document.getElementById('batteryTime').innerText =
            data.battery_time;

        document.getElementById('missionTime').innerText =
            data.mission_time;

        const statusElement = document.getElementById('missionStatus');

        if (data.mission_possible) {
            statusElement.innerText = "POSSIBLE";
            statusElement.style.color = "#00d4aa";
        } else {
            statusElement.innerText = "RETURN REQUIRED";
            statusElement.style.color = "#ff4757";
        }

        /* ------------------------
           UPDATE BATTERY HEALTH PANEL
        ------------------------- */

        if (data.batteries && data.batteries[selectedHealthBattery]) {

            const battery = data.batteries[selectedHealthBattery];

            document.getElementById("batterySoc").innerText = battery.soc;
            document.getElementById("batterySoh").innerText = battery.soh;
            document.getElementById("batterySoe").innerText = battery.soe;
        }

        document.getElementById("robotState").innerText = data.robot_state;

        /* ------------------------
           INITIALIZE MAP MARKERS ONCE
        ------------------------- */

        if (!startMarker) {

            startMarker = L.marker(
                [data.start_lat, data.start_lon],
                { icon: startIcon }
            ).addTo(map);

            destMarker = L.marker(
                [data.dest_lat, data.dest_lon],
                { icon: destIcon }
            ).addTo(map);

            movingMarker = L.marker(
                [data.latitude, data.longitude],
                { icon: robotIcon }
            ).addTo(map);

            pathLine = L.polyline([
                [data.start_lat, data.start_lon],
                [data.dest_lat, data.dest_lon]
            ], {
                color: '#00d4aa',
                weight: 3,
                dashArray: '6'
            }).addTo(map);
        }

        /* ------------------------
           UPDATE ROBOT POSITION
        ------------------------- */

        movingMarker.setLatLng([data.latitude, data.longitude]);

    } catch (error) {
        console.error("Mission update error:", error);
    }

    
}


/* =========================================
   AUTO UPDATE
========================================= */

setInterval(update, 2000);

async function sendRobotCommand(command) {
    await fetch(`/api/robot/control/${command}`, {
        method: "POST"
    });
}

document.getElementById("stopBtn").onclick = () => sendRobotCommand("stop");
document.getElementById("returnBtn").onclick = () => sendRobotCommand("return");
document.getElementById("continueBtn").onclick = () => sendRobotCommand("continue");