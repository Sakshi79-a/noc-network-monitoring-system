
async function loadSummary() {
    const response = await fetch("/api/summary");
    const data = await response.json();

    document.getElementById("total-cells").textContent = data.total_cells;
    document.getElementById("clean-readings").textContent =
        data.clean_readings.toLocaleString();

    document.getElementById("mean-prb").textContent =
        data.mean_prb + "%";

    document.getElementById("total-traffic").textContent =
        data.total_traffic_gb + " GB";

    document.getElementById("incident-count").textContent =
        data.unplanned_incidents;

    document.getElementById("sleeping-count").textContent =
        data.sleeping_cells;
}


async function loadIncidents() {
    const response = await fetch("/api/incidents");
    const data = await response.json();

    const table = document.getElementById("incident-table");
    table.innerHTML = "";

    data.incidents.forEach(incident => {
        const row = document.createElement("tr");

        row.innerHTML = `
            <td>${incident.site_id}</td>
            <td>${incident.start}</td>
            <td>${incident.end}</td>
            <td>${incident.cells.join(", ")}</td>
            <td>${incident.planned ? "Planned" : "Unplanned"}</td>
        `;

        table.appendChild(row);
    });
}


async function loadSleepingCells() {
    const response = await fetch("/api/sleeping-cells");
    const data = await response.json();

    const table = document.getElementById("sleeping-table");
    table.innerHTML = "";

    data.suspects.forEach(cell => {
        const row = document.createElement("tr");

        row.innerHTML = `
            <td>${cell.cell_id}</td>
            <td>${cell.start}</td>
            <td>${cell.end}</td>
            <td>${cell.zero_traffic_intervals}</td>
            <td>${cell.evidence}</td>
        `;

        table.appendChild(row);
    });
}


async function loadHeatmap() {
    const response = await fetch("/api/heatmap");
    const data = await response.json();

    const container = document.getElementById("heatmap-container");
    container.innerHTML = "";

    data.cells.forEach(cell => {
        const row = document.createElement("div");
        row.className = "heatmap-row";

        const label = document.createElement("span");
        label.className = "cell-label";
        label.textContent = cell.cell_id;

        const timeline = document.createElement("div");
        timeline.className = "timeline";

        cell.readings.forEach((status, index) => {
            const block = document.createElement("span");
            block.className = `heat-block ${status}`;

            block.title = `${cell.cell_id} | ${data.timestamps[index]} | ${status}`;

            timeline.appendChild(block);
        });

        row.appendChild(label);
        row.appendChild(timeline);
        container.appendChild(row);
    });
}


async function loadDashboard() {
    try {
        await Promise.all([
            loadSummary(),
            loadIncidents(),
            loadSleepingCells(),
            loadHeatmap()
        ]);
    } catch (error) {
        console.error("Dashboard loading failed:", error);
    }
}

loadDashboard();
