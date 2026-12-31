(function () {
    const BF_DATA = __BF_DATA_JSON__;
    const PALETTE = [
        "#1f77b4","#ff7f0e","#2ca02c","#d62728","#9467bd","#8c564b","#e377c2","#7f7f7f",
        "#bcbd22","#17becf","#393b79","#637939","#8c6d31","#843c39","#7b4173","#3182bd",
        "#e6550d","#31a354","#756bb1","#636363","#6baed6","#fd8d3c","#74c476","#9e9ac8",
        "#969696","#9ecae1","#fdae6b","#a1d99b","#bcbddc","#bdbdbd","#c6dbef","#fdd0a2"
    ];

    const canvas = document.getElementById("bf-canvas");
    const ctx = canvas.getContext("2d");
    const slider = document.getElementById("bf-min-shared");
    const minValSpan = document.getElementById("bf-min-val");
    const sortSelect = document.getElementById("bf-sort");
    const questionSelect = document.getElementById("bf-question");
    const searchInput = document.getElementById("bf-search");
    const detailDiv = document.getElementById("bf-detail");

    let layout = { rows: new Array(), cols: new Array(), labelW: 270, rowH: 18, colW: 8, topPad: 28 };
    let selectedRowId = null;
    let selectedEdgeIdx = null;

    function selectRowById(rowId) {
        selectedRowId = rowId;
        selectedEdgeIdx = null;
        const row = layout.rows.find(r => r.id === rowId);
        if (row) {
            renderInspectorList(
                row.type,
                row.name,
                `${row.member_count} Members | ${row.activeDegree} Overlaps | ${row.leader_count} Chamber Leaders (${row.leader_pct}%) | Avg ${row.avg_years} yrs`,
                `Roster (${row.member_count})`,
                row.members
            );
            draw();
        }
    }

    function renderInspectorList(badgeText, titleText, subtitleText, headingText, people) {
        detailDiv.innerHTML = "";
        const badge = document.createElement("div");
        badge.className = "bf-badge";
        badge.textContent = badgeText;
        detailDiv.appendChild(badge);

        const h4 = document.createElement("h4");
        h4.style.margin = "8px 0 4px 0";
        h4.textContent = titleText;
        detailDiv.appendChild(h4);

        const sub = document.createElement("div");
        sub.style.color = "#64748b";
        sub.style.marginBottom = "8px";
        sub.textContent = subtitleText;
        detailDiv.appendChild(sub);

        const hdr = document.createElement("div");
        hdr.style.fontWeight = "bold";
        hdr.style.marginBottom = "4px";
        hdr.textContent = headingText;
        detailDiv.appendChild(hdr);

        people.forEach(p => {
            const item = document.createElement("div");
            item.className = "bf-list-item";
            const b = document.createElement("strong");
            b.textContent = p.name;
            item.appendChild(b);
            const leadNote = p.leader_title ? ` [★ ${p.leader_title}]` : "";
            item.appendChild(document.createTextNode(` (${p.chamber}-${p.district}, ${p.party}, ${p.total_years}y)${leadNote}`));
            detailDiv.appendChild(item);
        });
    }

    function renderQuestionRanking() {
        const qKey = questionSelect.value;
        if (!qKey) return;

        let ranked = layout.rows.slice();
        let title = "";
        let metricFn = null;

        if (qKey === "isolated") {
            title = "Most Isolated Groups (Fewest Active Overlaps)";
            ranked.sort((a, b) => (a.activeDegree - b.activeDegree) || (a.member_count - b.member_count));
            metricFn = r => `${r.activeDegree} overlap${r.activeDegree === 1 ? "" : "s"} (${r.member_count} members)`;
        } else if (qKey === "leader_count") {
            title = "Most Chamber Leaders (Raw Count)";
            ranked.sort((a, b) => (b.leader_count - a.leader_count) || (b.leader_pct - a.leader_pct));
            metricFn = r => `${r.leader_count} leaders (${r.leader_pct}% of ${r.member_count})`;
        } else if (qKey === "leader_pct") {
            title = "Highest % Chamber Leadership";
            ranked.sort((a, b) => (b.leader_pct - a.leader_pct) || (b.leader_count - a.leader_count));
            metricFn = r => `${r.leader_pct}% (${r.leader_count} of ${r.member_count} members)`;
        } else if (qKey === "chairs") {
            title = "Most Committee Chairs ('Power Brokers')";
            ranked.sort((a, b) => (b.chair_members_count - a.chair_members_count) || (b.member_count - a.member_count));
            metricFn = r => `${r.chair_members_count} chairs (${r.member_count} members)`;
        } else if (qKey === "tenure") {
            title = "Highest Average Member Tenure";
            ranked.sort((a, b) => (b.avg_years - a.avg_years) || (b.member_count - a.member_count));
            metricFn = r => `${r.avg_years} avg yrs (${r.member_count} members)`;
        }

        detailDiv.innerHTML = "";
        const h4 = document.createElement("h4");
        h4.style.margin = "4px 0 8px 0";
        h4.textContent = title;
        detailDiv.appendChild(h4);

        const hint = document.createElement("div");
        hint.style.color = "#64748b";
        hint.style.marginBottom = "8px";
        hint.textContent = "Click any item below to highlight its row on the BioFabric diagram:";
        detailDiv.appendChild(hint);

        ranked.slice(0, 15).forEach((r, i) => {
            const item = document.createElement("div");
            item.className = "bf-list-item";
            item.style.cursor = "pointer";
            const b = document.createElement("strong");
            b.textContent = `${i + 1}. ${r.name}`;
            item.appendChild(b);
            item.appendChild(document.createTextNode(` — ${metricFn(r)}`));
            item.addEventListener("click", () => selectRowById(r.id));
            detailDiv.appendChild(item);
        });
    }

    function rebuildLayout() {
        const minShared = parseInt(slider.value, 10);
        minValSpan.textContent = minShared;
        const allowedTypes = new Set(Array.from(document.querySelectorAll(".bf-type:checked")).map(cb => cb.value));
        const sortMode = sortSelect ? sortSelect.value : "hub";
        const q = (searchInput.value || "").toLowerCase().trim();

        let activeNodes = BF_DATA.nodes.filter(n => allowedTypes.has(n.type));
        const activeIds = new Set(activeNodes.map(n => n.id));

        // Count active degree under current threshold
        const activeDegMap = new Map();
        activeNodes.forEach(n => activeDegMap.set(n.id, 0));
        BF_DATA.edges.forEach(e => {
            if (activeIds.has(e.source) && activeIds.has(e.target) && e.weight >= minShared) {
                activeDegMap.set(e.source, activeDegMap.get(e.source) + 1);
                activeDegMap.set(e.target, activeDegMap.get(e.target) + 1);
            }
        });

        activeNodes = activeNodes.map(n => ({ ...n, activeDegree: activeDegMap.get(n.id) || 0 }));

        if (sortMode === "isolated") {
            activeNodes.sort((a, b) => (a.activeDegree - b.activeDegree) || (a.member_count - b.member_count));
        } else if (sortMode === "leaders") {
            activeNodes.sort((a, b) => (b.leader_count - a.leader_count) || (b.leader_pct - a.leader_pct));
        } else if (sortMode === "tenure") {
            activeNodes.sort((a, b) => b.avg_years - a.avg_years);
        } else if (sortMode === "size") {
            activeNodes.sort((a, b) => b.member_count - a.member_count);
        }

        const rowMap = new Map();
        activeNodes.forEach((n, idx) => rowMap.set(n.id, idx));

        const activeEdges = BF_DATA.edges
            .filter(e => activeIds.has(e.source) && activeIds.has(e.target) && e.weight >= minShared)
            .map(e => {
                const r1 = rowMap.get(e.source);
                const r2 = rowMap.get(e.target);
                return { ...e, topRow: Math.min(r1, r2), botRow: Math.max(r1, r2) };
            })
            .sort((a, b) => (a.topRow - b.topRow) || (a.botRow - b.botRow));

        const rowMinCol = new Array(activeNodes.length).fill(Infinity);
        const rowMaxCol = new Array(activeNodes.length).fill(-Infinity);
        activeEdges.forEach((e, cIdx) => {
            rowMinCol[e.topRow] = Math.min(rowMinCol[e.topRow], cIdx);
            rowMaxCol[e.topRow] = Math.max(rowMaxCol[e.topRow], cIdx);
            rowMinCol[e.botRow] = Math.min(rowMinCol[e.botRow], cIdx);
            rowMaxCol[e.botRow] = Math.max(rowMaxCol[e.botRow], cIdx);
        });

        layout.rows = activeNodes.map((n, idx) => ({
            ...n,
            y: layout.topPad + idx * layout.rowH,
            minCol: rowMinCol[idx] === Infinity ? 0 : rowMinCol[idx],
            maxCol: rowMaxCol[idx] === -Infinity ? 0 : rowMaxCol[idx],
            matchesSearch: q && n.name.toLowerCase().includes(q)
        }));

        layout.cols = activeEdges.map((e, cIdx) => ({
            ...e,
            x: layout.labelW + 16 + cIdx * layout.colW
        }));

        document.getElementById("bf-stats").textContent = `${layout.rows.length} groups | ${layout.cols.length} overlap links`;
        draw();
        if (questionSelect && questionSelect.value) {
            renderQuestionRanking();
        }
    }

    function draw() {
        const width = Math.max(900, layout.labelW + 60 + layout.cols.length * layout.colW);
        const height = Math.max(500, layout.topPad + layout.rows.length * layout.rowH + 40);
        canvas.width = width;
        canvas.height = height;

        ctx.clearRect(0, 0, width, height);
        ctx.font = "11px Arial";
        ctx.textBaseline = "middle";

        layout.rows.forEach((r, idx) => {
            const color = PALETTE[idx % PALETTE.length];
            const isDim = (selectedRowId && selectedRowId !== r.id && !layout.cols.some((c, ci) => ci === selectedEdgeIdx && (c.source === r.id || c.target === r.id)));
            const isHighlight = (selectedRowId === r.id) || r.matchesSearch;

            if (isHighlight) {
                ctx.fillStyle = "#fef9c3";
                ctx.fillRect(0, r.y - layout.rowH / 2, width, layout.rowH);
            }

ctx.fillStyle = isHighlight ? "#0f172a" : (isDim ? "#94a3b8" : "#1e293b");
ctx.font = isHighlight ? "bold 11.5px Arial" : "11px Arial";
const label = r.name.length > 36 ? r.name.slice(0, 34) + "..." : r.name;
ctx.fillText(label + " (" + r.member_count + ")", 8, r.y);
const xStart = layout.labelW + 16 + r.minCol * layout.colW;
const xEnd = layout.labelW + 16 + r.maxCol * layout.colW;
ctx.strokeStyle = color;
ctx.globalAlpha = isDim ? 0.2 : 0.55;
ctx.lineWidth = isHighlight ? 2.5 : 1.5;
ctx.beginPath();
ctx.moveTo(xStart, r.y);
ctx.lineTo(Math.max(xStart + 12, xEnd), r.y);
ctx.stroke();
ctx.globalAlpha = 1.0;
});
layout.cols.forEach((c, cIdx) => {
const y1 = layout.rows[c.topRow].y;
const y2 = layout.rows[c.botRow].y;
const color = PALETTE[cIdx % PALETTE.length];
const isConnectedToSelected = selectedRowId && (c.source === selectedRowId || c.target === selectedRowId);
const isEdgeSelected = selectedEdgeIdx === cIdx;
const isDim = (selectedRowId && !isConnectedToSelected) || (selectedEdgeIdx !== null && !isEdgeSelected);
ctx.strokeStyle = isEdgeSelected ? "#0f172a" : color;
ctx.globalAlpha = isDim ? 0.12 : 0.9;
ctx.lineWidth = (isEdgeSelected || isConnectedToSelected) ? 2.2 : 1.2;
ctx.beginPath();
ctx.moveTo(c.x, y1);
ctx.lineTo(c.x, y2);
ctx.stroke();
ctx.fillStyle = isEdgeSelected ? "#0f172a" : color;
ctx.fillRect(c.x - 2.5, y1 - 2.5, 5, 5);
ctx.fillRect(c.x - 2.5, y2 - 2.5, 5, 5);
ctx.globalAlpha = 1.0;
});
}
canvas.addEventListener("click", (ev) => {
const rect = canvas.getBoundingClientRect();
const mx = ev.clientX - rect.left;
const my = ev.clientY - rect.top;
if (mx >= layout.labelW + 10) {
const colIdx = Math.round((mx - (layout.labelW + 16)) / layout.colW);
const edge = layout.cols[colIdx];
if (edge && Math.abs(mx - edge.x) <= 4) {
const y1 = layout.rows[edge.topRow].y;
const y2 = layout.rows[edge.botRow].y;
if (my >= y1 - 6 && my <= y2 + 6) {
selectedEdgeIdx = colIdx;
selectedRowId = null;
if (questionSelect) questionSelect.value = "";
const rTop = layout.rows[edge.topRow];
const rBot = layout.rows[edge.botRow];
renderInspectorList(
edge.weight + " Shared Legislators",
rTop.name,
"Overlaps with: " + rBot.name,
"Legislators in Both Groups (" + edge.weight + ")",
edge.shared
);
draw();
return;
}
}
}
const rIdx = Math.round((my - layout.topPad) / layout.rowH);
const row = layout.rows[rIdx];
if (row && Math.abs(my - row.y) <= layout.rowH / 2) {
if (questionSelect) questionSelect.value = "";
if (selectedRowId === row.id) {
selectedRowId = null;
detailDiv.innerHTML = "";
draw();
} else {
selectRowById(row.id);
}
}
});
slider.addEventListener("input", rebuildLayout);
if (sortSelect) sortSelect.addEventListener("change", rebuildLayout);
if (questionSelect) questionSelect.addEventListener("change", renderQuestionRanking);
searchInput.addEventListener("input", rebuildLayout);
document.querySelectorAll(".bf-type").forEach(cb => cb.addEventListener("change", rebuildLayout));
rebuildLayout();
})();
