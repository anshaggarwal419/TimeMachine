
// ========================================
// GLOBAL VARIABLES
// ========================================

let requests = [];
let selectedId = null;
let replayBusy = false;
let historyInFlight = null;
let savedReplays = [];
let liveUpdates = true;
let lastSessionReport = null;

const $ = (id) => document.getElementById(id);


// ========================================
// COMMON API HELPER
// ========================================

async function callAPI(url, options = {}) {

    const response = await fetch(url, options);
    const data = await response.json();

    if (!response.ok) {
        throw new Error(
            typeof data.detail === "string"
                ? data.detail
                : JSON.stringify(data.detail || data)
        );
    }

    return data;
}


function isSuccess(status) {
    return status >= 200 && status < 300;
}


// ========================================
// FETCH REQUEST HISTORY
// ========================================

function loadHistory() {

    if (!historyInFlight) {

        historyInFlight = fetchHistory().finally(() => {
            historyInFlight = null;
        });
    }

    return historyInFlight;
}


async function fetchHistory() {

    try {

        requests = await callAPI("/history");

        $("connection").textContent =
            "● Gateway connected";

        $("connection").className =
            "system-status green";

        updateStats();
        renderHistory();
        renderChart();
        updatePerformanceMetrics();

    } catch (error) {

        $("connection").textContent =
            "● Unable to update dashboard";

        $("connection").className =
            "system-status red";

        console.error(error);
    }
}


// ========================================
// DASHBOARD STATISTICS
// ========================================

function updateStats() {

    const total = requests.length;

    const success = requests.filter(
        r => isSuccess(r.status_code)
    ).length;

    const failed = total - success;

    const average = total
        ? requests.reduce(
            (sum, r) => sum + r.latency, 0
        ) / total
        : 0;

    $("totalRequests").textContent = total;

    $("successRate").textContent =
        total
            ? (success / total * 100).toFixed(1) + "%"
            : "N/A";

    $("failedRequests").textContent = failed;

    $("avgLatency").textContent =
        average.toFixed(2) + " ms";
}


// ========================================
// PERFORMANCE ANALYTICS
// ========================================

function percentile(sortedValues, p) {

    if (sortedValues.length === 0) {
        return 0;
    }

    const rank = Math.ceil(
        (p / 100) * sortedValues.length
    );

    return sortedValues[rank - 1];
}


function updatePerformanceMetrics() {

    const latencies = requests.map(
        r => r.latency
    ).filter(
        value => Number.isFinite(value) && value >= 0
    );

    latencies.sort((a, b) => a - b);

    if (latencies.length === 0) {

        $("p50Latency").textContent = "N/A";
        $("p95Latency").textContent = "N/A";
        $("p99Latency").textContent = "N/A";
        $("maxLatency").textContent = "N/A";

        return;
    }

    const p50 = percentile(latencies, 50);
    const p95 = percentile(latencies, 95);
    const p99 = percentile(latencies, 99);

    const maximum =
        latencies[latencies.length - 1];

    $("p50Latency").textContent =
        p50.toFixed(2) + " ms";

    $("p95Latency").textContent =
        p95.toFixed(2) + " ms";

    $("p99Latency").textContent =
        p99.toFixed(2) + " ms";

    $("maxLatency").textContent =
        maximum.toFixed(2) + " ms";
}


// ========================================
// HISTORY TABLE AND FILTERS
// ========================================

function renderHistory() {

    const search =
        $("searchInput").value.trim().toLowerCase();

    const method = $("methodFilter").value;
    const status = $("statusFilter").value;

    const filtered = requests.filter(r => {

        const matchesSearch =
            r.path.toLowerCase().includes(search) ||
            String(r.id).includes(search);

        const matchesMethod =
            method === "all" ||
            r.method === method;

        const matchesStatus =
            status === "all" ||
            (status === "success" &&
                isSuccess(r.status_code)) ||
            (status === "failed" &&
                !isSuccess(r.status_code));

        return matchesSearch &&
               matchesMethod &&
               matchesStatus;
    });

    const tbody = $("historyBody");

    tbody.replaceChildren();

    for (const r of filtered) {

        const row = document.createElement("tr");

        function addCell(value, className = "") {

            const cell = document.createElement("td");

            cell.textContent = value;
            cell.className = className;

            row.appendChild(cell);
        }

        addCell("#" + r.id);

        addCell(r.method, "method " + r.method);

        addCell(r.path);

        addCell(
            r.status_code,
            isSuccess(r.status_code)
                ? "green" : "red"
        );

        addCell(r.latency.toFixed(2) + " ms");

        const action = document.createElement("td");

        const button =
            document.createElement("button");

        button.textContent = "Inspect";

        button.addEventListener("click", () => {
            inspectRequest(r.id);
        });

        action.appendChild(button);
        row.appendChild(action);

        tbody.appendChild(row);
    }

    if (filtered.length === 0) {

        const row = document.createElement("tr");

        const cell = document.createElement("td");

        cell.colSpan = 6;

        cell.textContent =
            "No matching requests found.";

        row.appendChild(cell);
        tbody.appendChild(row);
    }
}


// ========================================
// LATENCY CHART
// ========================================

function renderChart() {

    const chart = $("latencyChart");

    chart.replaceChildren();

    const recent = requests.slice(0, 20).reverse();

    const maximum = Math.max(
        1,
        ...recent.map(r => r.latency)
    );

    $("chartScale").textContent =
        "Latest " + recent.length +
        " requests | Scale: 0–" +
        maximum.toFixed(0) + " ms";

    for (const r of recent) {

        const column =
            document.createElement("div");

        column.className = "bar-column";

        const bar =
            document.createElement("div");

        bar.className = isSuccess(r.status_code)
            ? "bar"
            : "bar failed";

        bar.style.height =
            (r.latency / maximum * 165) + "px";

        bar.title =
            "#" + r.id + " " +
            r.path + ": " +
            r.latency + " ms";

        const label =
            document.createElement("span");

        label.className = "bar-label";

        label.textContent = "#" + r.id;

        column.appendChild(bar);
        column.appendChild(label);

        chart.appendChild(column);
    }
}


// ========================================
// FORMAT JSON FOR DISPLAY
// ========================================

function formatJSON(body) {

    if (
        body === null ||
        body === undefined ||
        body === ""
    ) {
        return "No body";
    }

    try {

        return JSON.stringify(
            JSON.parse(body), null, 4
        );

    } catch {

        return String(body);
    }
}


// ========================================
// INSPECT HISTORICAL REQUEST
// ========================================

function inspectRequest(id) {

    if (replayBusy) return;

    const record = requests.find(
        r => r.id === id
    );

    if (!record) return;

    selectedId = id;

    $("selectedRequest").textContent =
        "#" + id + " | " +
        record.method + " " + record.path;

    $("requestBody").textContent =
        formatJSON(record.request_body);

    $("originalResponse").textContent =
        formatJSON(record.response_body);

    $("originalStatus").textContent =
        "HTTP " + record.status_code +
        " | " + record.latency + " ms";

    $("originalStatus").className =
        isSuccess(record.status_code)
            ? "green" : "red";

    $("replayedResponse").textContent =
        "Waiting for replay...";

    $("replayedStatus").textContent = "";

    $("comparisonResult").textContent = "";

    $("bodyDiff").textContent =
        "Waiting for replay...";

    $("replayBtn").disabled = false;

    $("inspector").scrollIntoView({
        behavior: "smooth"
    });
}


// ========================================
// SINGLE REQUEST REPLAY
// ========================================

async function replaySelected() {

    if (selectedId === null || replayBusy) {
        return;
    }

    replayBusy = true;

    const button = $("replayBtn");

    button.disabled = true;
    button.textContent = "Replaying...";

    $("replayedResponse").textContent = "Waiting...";
    $("replayedStatus").textContent = "";
    $("comparisonResult").textContent = "";
    $("bodyDiff").textContent = "Waiting for replay...";

    try {

        const data = await callAPI(
            "/replay/" + selectedId,
            { method: "POST" }
        );

        const replayed = data.replayed;
        const comparison = data.comparison;

        $("replayedResponse").textContent =
            formatJSON(replayed.response_body);

        $("replayedStatus").textContent =
            "HTTP " + replayed.status_code +
            " | " + replayed.latency + " ms";

        $("replayedStatus").className =
            isSuccess(replayed.status_code)
                ? "green" : "red";

        $("comparisonResult").textContent =
            "COMPARISON REPORT\n" +

            "Status changed: " +
            (comparison.status_changed
                ? "Yes" : "No") +

            "\nResponse body changed: " +
            (comparison.body_changed
                ? "Yes" : "No") +

            "\nLatency difference: " +
            comparison.latency_difference +
            " ms" +

            "\nResponses identical: " +
            (comparison.responses_identical
                ? "Yes" : "No");

        renderBodyDiff(comparison.body_diff);

        await loadReplayHistory();

    } catch (error) {

        $("replayedResponse").textContent =
            error.message;

        $("bodyDiff").textContent =
            "Replay could not be completed.";

    } finally {

        replayBusy = false;

        button.disabled = false;

        button.textContent =
            "▶ Replay Selected Request";
    }
}


// ========================================
// DETAILED JSON RESPONSE DIFFERENCES
// ========================================

function renderBodyDiff(diff) {

    if (!diff) {

        $("bodyDiff").textContent =
            "Detailed difference data unavailable.";

        return;
    }

    if (diff.changes.length === 0) {

        $("bodyDiff").textContent =
            "No response body differences detected.";

        return;
    }

    const lines = [];

    for (const change of diff.changes) {

        lines.push(
            change.type.toUpperCase() +
            " | " +
            (change.path || "(root)")
        );

        if (change.type !== "added") {

            lines.push(
                "- " + JSON.stringify(change.before)
            );
        }

        if (change.type !== "removed") {

            lines.push(
                "+ " + JSON.stringify(change.after)
            );
        }

        lines.push("");
    }

    if (diff.truncated) {

        lines.push(
            "Only the first 100 changes are displayed."
        );
    }

    $("bodyDiff").textContent =
        lines.join("\n");
}


// ========================================
// GENERATE DEMO TRAFFIC
// ========================================

async function generateTraffic(endpoint) {

    const options = {};

    if (
        endpoint === "orders" ||
        endpoint === "payment"
    ) {

        options.method = "POST";

        options.headers = {
            "Content-Type": "application/json"
        };

        options.body = JSON.stringify(

            endpoint === "orders"

                ? {
                    product_id: 1,
                    quantity: 2
                }

                : {
                    order_id: 101,
                    amount: 50000
                }
        );
    }

    $("trafficMessage").textContent =
        "Sending request...";

    try {

        const response = await fetch(
            "/proxy/" + endpoint,
            options
        );

        await response.text();

        $("trafficMessage").textContent =
            "/" + endpoint +
            " returned HTTP " + response.status;

        if (historyInFlight) {
            await historyInFlight;
        }

        await loadHistory();

    } catch (error) {

        $("trafficMessage").textContent =
            error.message;
    }
}


// ========================================
// FAULT INJECTION LAB
// ========================================

function updateFaultFields() {

    const mode = $("faultMode").value;

    $("delayGroup").hidden =
        mode !== "delay" &&
        mode !== "timeout";

    $("overrideGroup").hidden =
        mode !== "override";
}


async function loadFaults() {

    try {

        const rules = await callAPI("/faults");

        $("activeFaults").textContent =
            rules.length === 0

                ? "No active faults"

                : JSON.stringify(rules, null, 4);

    } catch (error) {

        $("activeFaults").textContent =
            "Unable to load faults: " +
            error.message;
    }
}


async function activateFault() {

    const button = $("activateFaultBtn");
    const message = $("faultMessage");

    button.disabled = true;

    try {

        const mode = $("faultMode").value;

        const rule = {
            path: $("faultPath").value,
            mode: mode
        };

        if (
            mode === "delay" ||
            mode === "timeout"
        ) {

            const delay =
                Number($("faultDelay").value);

            if (
                !Number.isInteger(delay) ||
                delay < 100 ||
                delay > 5000
            ) {

                throw new Error(
                    "Delay must be between 100 and 5000 ms"
                );
            }

            rule.delay_ms = delay;
        }

        if (mode === "override") {

            const body = JSON.parse(
                $("overrideBody").value
            );

            if (
                body === null ||
                typeof body !== "object" ||
                Array.isArray(body)
            ) {

                throw new Error(
                    "Custom response must be a JSON object"
                );
            }

            rule.override_body = body;
        }

        await callAPI("/faults", {

            method: "PUT",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(rule)
        });

        message.textContent =
            "Fault activated: " +
            rule.mode + " on " + rule.path;

        message.className = "green";

        await loadFaults();

    } catch (error) {

        message.textContent = error.message;
        message.className = "red";

    } finally {

        button.disabled = false;
    }
}


async function clearAllFaults() {

    const button = $("clearFaultBtn");
    const message = $("faultMessage");

    button.disabled = true;

    try {

        await callAPI("/faults", {
            method: "DELETE"
        });

        message.textContent =
            "All fault rules cleared successfully.";

        message.className = "green";

        await loadFaults();

    } catch (error) {

        message.textContent = error.message;

        message.className = "red";

    } finally {

        button.disabled = false;
    }
}


// ========================================
// SESSION REPLAY LAB
// ========================================

async function executeSession() {

    const button = $("sessionReplayBtn");
    const message = $("sessionMessage");

    lastSessionReport = null;

    $("exportSessionBtn").disabled = true;

    button.disabled = true;

    button.textContent = "Replaying session...";

    $("sessionResults").replaceChildren();

    $("sessionExecuted").textContent = "--";
    $("sessionSuccess").textContent = "--";
    $("sessionFailed").textContent = "--";
    $("sessionSkipped").textContent = "--";

    $("sessionTime").textContent = "";

    $("sessionReport").textContent = "Waiting...";

    try {

        const input =
            $("sessionIds").value.trim();

        if (!input) {

            throw new Error(
                "Please enter historical request IDs"
            );
        }

        const parts = input.split(",").map(
            value => value.trim()
        );

        const ids = parts.map(Number);

        if (
            ids.length > 20 ||

            parts.some(
                value => !/^\d+$/.test(value)
            ) ||

            ids.some(
                id => !Number.isSafeInteger(id) ||
                      id <= 0
            )
        ) {

            throw new Error(
                "Enter 1 to 20 positive integer IDs"
            );
        }

        const payload = {

            request_ids: ids,

            stop_on_error:
                $("stopOnError").checked
        };

        message.textContent =
            "Executing session...";

        message.className = "blue";

        const data = await callAPI(

            "/sessions/replay",

            {
                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify(payload)
            }
        );

        renderSessionResults(data);

        lastSessionReport = data;

        $("exportSessionBtn").disabled = false;

        message.textContent =
            "Session execution completed.";

        message.className = "green";

    } catch (error) {

        message.textContent = error.message;
        message.className = "red";

        $("sessionReport").textContent =
            "Session could not be completed.";

    } finally {

        button.disabled = false;

        button.textContent =
            "▶ Replay Session";
    }
}


// ========================================
// RENDER SESSION REPORT
// ========================================

function renderSessionResults(data) {

    $("sessionExecuted").textContent =
        data.total_executed;

    $("sessionSuccess").textContent =
        data.successful;

    $("sessionFailed").textContent =
        data.failed;

    $("sessionSkipped").textContent =
        data.skipped;

    $("sessionTime").textContent =

        "Total execution time: " +
        data.total_time_ms + " ms | " +

        "Changed responses: " +
        data.changed_responses;

    const tbody = $("sessionResults");

    tbody.replaceChildren();

    for (const result of data.results) {

        const row =
            document.createElement("tr");

        function addCell(value, className = "") {

            const cell =
                document.createElement("td");

            cell.textContent = value;
            cell.className = className;

            row.appendChild(cell);
        }

        addCell("#" + result.request_id);

        addCell(
            result.method + " " + result.path
        );

        addCell(

            result.original_status,

            isSuccess(result.original_status)
                ? "green" : "red"
        );

        addCell(

            result.replayed_status,

            result.success
                ? "green" : "red"
        );

        addCell(
            result.replayed_latency + " ms"
        );

        addCell(

            result.success
                ? "Success" : "Failed",

            result.success
                ? "green" : "red"
        );

        tbody.appendChild(row);
    }

    $("sessionReport").textContent =
        JSON.stringify(data, null, 4);
}


// ========================================
// SESSION REPORT DOWNLOAD
// ========================================

function exportSessionReport() {

    if (!lastSessionReport) {
        return;
    }

    const report = {

        project: "TimeMachine",

        exported_at:
            new Date().toISOString(),

        report: lastSessionReport
    };

    const json =
        JSON.stringify(report, null, 4);

    const blob = new Blob(

        [json],

        { type: "application/json" }
    );

    const url =
        URL.createObjectURL(blob);

    const link =
        document.createElement("a");

    const timestamp = new Date()
        .toISOString()
        .replace(/[:.]/g, "-");

    link.href = url;

    link.download =
        "timemachine-session-" +
        timestamp + ".json";

    document.body.appendChild(link);

    link.click();

    link.remove();

    setTimeout(() => {

        URL.revokeObjectURL(url);

    }, 1000);
}


// ========================================
// PERSISTENT REPLAY HISTORY
// ========================================

async function loadReplayHistory() {

    try {

        savedReplays =
            await callAPI("/replays");

        const select =
            $("savedReplaySelect");

        const previous = select.value;

        select.replaceChildren();

        const placeholder =
            document.createElement("option");

        placeholder.value = "";

        placeholder.textContent =
            "Select a saved replay";

        select.appendChild(placeholder);

        for (const replay of savedReplays) {

            const option =
                document.createElement("option");

            option.value = replay.replay_id;

            option.textContent =

                "Replay #" + replay.replay_id +

                " | Request #" +
                replay.original.id +

                " | " + replay.original.path +

                " | " +
                replay.original.status_code +

                " → " +
                replay.replayed.status_code;

            select.appendChild(option);
        }

        select.value = previous;

        if (select.selectedIndex === -1) {
            select.value = "";
        }

        showSavedReplay();

    } catch (error) {

        $("savedReplayReport").textContent =
            error.message;
    }
}


function showSavedReplay() {

    const id = Number(
        $("savedReplaySelect").value
    );

    const replay = savedReplays.find(
        r => r.replay_id === id
    );

    $("savedReplayReport").textContent =

        replay

            ? JSON.stringify(replay, null, 4)

            : "No replay selected.";
}


// ========================================
// AUTOMATIC DASHBOARD UPDATES
// ========================================

function toggleLiveUpdates() {

    liveUpdates = !liveUpdates;

    $("liveToggleBtn").textContent =

        liveUpdates

            ? "Live Updates: ON"

            : "Live Updates: OFF";

    $("liveStatus").textContent =

        liveUpdates

            ? "Automatic refresh every 5 seconds"

            : "Automatic refresh paused";

    $("liveStatus").className =

        liveUpdates ? "green" : "subtitle";

    if (liveUpdates) {

        loadHistory();
    }
}


// ========================================
// EVENT LISTENERS - OVERVIEW AND HISTORY
// ========================================

$("refreshBtn").addEventListener(
    "click", loadHistory
);

$("searchInput").addEventListener(
    "input", renderHistory
);

$("methodFilter").addEventListener(
    "change", renderHistory
);

$("statusFilter").addEventListener(
    "change", renderHistory
);

$("replayBtn").addEventListener(
    "click", replaySelected
);


// ========================================
// EVENT LISTENERS - DEMO TRAFFIC
// ========================================

document.querySelectorAll("[data-demo]")
    .forEach(button => {

        button.addEventListener("click", () => {

            generateTraffic(button.dataset.demo);

        });
    });


// ========================================
// EVENT LISTENERS - FAULT LAB
// ========================================

$("faultMode").addEventListener(
    "change", updateFaultFields
);

$("activateFaultBtn").addEventListener(
    "click", activateFault
);

$("clearFaultBtn").addEventListener(
    "click", clearAllFaults
);

$("refreshFaultBtn").addEventListener(
    "click", loadFaults
);


// ========================================
// EVENT LISTENERS - SESSION REPLAY
// ========================================

$("sessionReplayBtn").addEventListener(
    "click", executeSession
);

$("exportSessionBtn").addEventListener(
    "click", exportSessionReport
);


// ========================================
// EVENT LISTENERS - REPLAY HISTORY
// ========================================

$("refreshReplaysBtn").addEventListener(
    "click", loadReplayHistory
);

$("savedReplaySelect").addEventListener(
    "change", showSavedReplay
);


// ========================================
// EVENT LISTENERS - LIVE UPDATES
// ========================================

$("liveToggleBtn").addEventListener(
    "click", toggleLiveUpdates
);


// ========================================
// AUTOMATIC REFRESH EVERY 5 SECONDS
// ========================================

setInterval(() => {

    if (liveUpdates && !document.hidden) {

        loadHistory();
    }

}, 5000);


// ========================================
// INITIALIZE COMPLETE DASHBOARD
// ========================================

updateFaultFields();

loadHistory();

loadFaults();

loadReplayHistory();
