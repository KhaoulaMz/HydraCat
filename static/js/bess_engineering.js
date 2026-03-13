let selectedBattery = "control";
let charts = {};

function initErrorChart(id, label, color) {
    charts[id] = new Chart(document.getElementById(id), {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: label,
                data: [],
                borderColor: color,
                borderWidth: 2,
                tension: 0.3,
                pointRadius: 0
            }]
        },
        options: {
            responsive: true,
            plugins: {
                legend: { display: false },
                title: { display: true, text: label + " Over Time" }
            }
        }
    });
}

function pushErrorValue(id, value) {
    const chart = charts[id];
    const maxPoints = 30;

    chart.data.labels.push("");
    chart.data.datasets[0].data.push(value);

    if (chart.data.labels.length > maxPoints) {
        chart.data.labels.shift();
        chart.data.datasets[0].data.shift();
    }

    chart.update();
}

function createPredictionChart(id, data, title) {

    if (charts[id]) charts[id].destroy();

    const upper = data.pred.map((v,i)=>v + data.uncertainty[i]);
    const lower = data.pred.map((v,i)=>v - data.uncertainty[i]);

    charts[id] = new Chart(document.getElementById(id), {
        type: 'line',
        data: {
            labels: data.x,
            datasets: [

                // REAL LINE
                {
                    label: "Real",
                    data: data.real,
                    borderColor: "#00d4aa",
                    borderWidth: 2,
                    tension: 0.3,
                    pointRadius: 0
                },

                // PREDICTED LINE
                {
                    label: "Predicted",
                    data: data.pred,
                    borderColor: "#ff7675",
                    borderWidth: 2,
                    tension: 0.3,
                    pointRadius: 0
                },

                // LOWER BOUND (hidden from legend)
                {
                    data: lower,
                    borderColor: "rgba(0,212,170,0.15)",
                    backgroundColor: "rgba(0,212,170,0.15)",
                    pointRadius: 0,
                    fill: false,
                    borderWidth: 0,
                    label: "Lower Bound",
                    hidden: true
                },

                // UPPER BOUND (creates shaded area)
                {
                    data: upper,
                    borderColor: "rgba(0,212,170,0.15)",
                    backgroundColor: "rgba(0,212,170,0.2)",
                    pointRadius: 0,
                    fill: '-1',
                    borderWidth: 0,
                    label: "Upper Bound",
                    hidden: true
                }

            ]
        },
        options: {
            responsive: true,
            plugins: {
                legend: {
                    labels: {
                        usePointStyle: true,
                        pointStyle: 'line',   // thin line legend
                        filter: function(item) {
                            return item.text === "Real" || item.text === "Predicted";
                        }
                    }
                },
                title: {
                    display: true,
                    text: title
                }
            },
            scales: {
                x: {
                    title: { display: true, text: "Time Step" }
                },
                y: {
                    title: { display: true, text: title }
                }
            }
        }
    });
}

function createShapBarChart(id, shapData, title) {

    if (!shapData || !shapData.values) return;

    if (charts[id]) charts[id].destroy();

    const values = shapData.values;
    const featureCount = shapData.feature_names.length;

    const meanValues = [];

    for (let j = 0; j < featureCount; j++) {
        let sum = 0;
        for (let i = 0; i < values.length; i++) {
            sum += Math.abs(values[i][j]);
        }
        meanValues.push(sum / values.length);
    }

    charts[id] = new Chart(document.getElementById(id), {
        type: 'bar',
        data: {
            labels: shapData.feature_names,
            datasets: [{
                data: meanValues,
                backgroundColor: meanValues.map(v =>
                    `rgba(${Math.min(255, v*500)}, 100, 200, 0.7)`
                )
            }]
        },
        options: {
            responsive: true,
            indexAxis: 'y',
            plugins: {
                legend: { display: false },
                title: { display: true, text: title }
            },
            scales: {
                x: {
                    title: { display: true, text: "Mean |SHAP Value|" }
                }
            }
        }
    });
}
function renderShapSummary(id, shapData){
    document.getElementById(id).src =
        "data:image/png;base64," + shapData.summary_image;
}

async function loadData(){
    const res = await fetch(`/api/bess/engineering/${selectedBattery}`);
    const data = await res.json();

    pushErrorValue("rmseChart", data.errors.rmse);
    pushErrorValue("maeChart", data.errors.mae);
    pushErrorValue("r2Chart", data.errors.r2);

    createPredictionChart("socChart", data.soc.prediction, "SOC Prediction");
    createPredictionChart("sohChart", data.soh.prediction, "SOH Prediction");
    createPredictionChart("soeChart", data.soe.prediction, "SOE Prediction");

    createShapBarChart("socShap", data.soc.shap, "SOC SHAP Importance");
    createShapBarChart("sohShap", data.soh.shap, "SOH SHAP Importance");
    createShapBarChart("soeShap", data.soe.shap, "SOE SHAP Importance");

    renderShapSummary("socShapSummary", data.soc.shap);
    renderShapSummary("sohShapSummary", data.soh.shap);
    renderShapSummary("soeShapSummary", data.soe.shap);
}

function populateSelectors(){
    ["left","right","control"].forEach(b=>{
        document.querySelectorAll(".batterySelector").forEach(sel=>{
            const opt=document.createElement("option");
            opt.value=b;
            opt.textContent=b;
            sel.appendChild(opt);
        });
    });

    document.querySelectorAll(".batterySelector").forEach(sel=>{
        sel.value=selectedBattery;
        sel.addEventListener("change",function(){
            selectedBattery=this.value;
            loadData();
        });
    });
}

window.onload=()=>{
    populateSelectors();
    initErrorChart("rmseChart","RMSE","#ff7675");
    initErrorChart("maeChart","MAE","#74b9ff");
    initErrorChart("r2Chart","R²","#00d4aa");
    loadData();
    setInterval(loadData,4000);
};