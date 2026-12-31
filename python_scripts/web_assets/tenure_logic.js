(function () {
    const DATA = __BIOFABRIC_DATA_JSON__;
    const ALL_NODES = DATA.nodes;
    const ALL_EDGES = DATA.edges;

    // BioFabric-inspired color cycle
    const PALETTE = [
        "#2563eb", "#dc2626", "#059669", "#7c3aed", "#d97706",
        "#0891b2", "#db2777", "#4f46e5", "#65a30d", "#ea580c",
        "#0d9488", "#9333ea", "#e11d48", "#0284c7", "#16a34a"
    ];

    const TYPE_LABELS = {
        "Standing_Committees": "Standing Committee",
        "Caucuses": "Caucus",
        "Interim_Committees": "Interim Committee",
        "Statutory_Special_Committees": "Statutory / Special"
    };

    const canvas = document.getElementById("bf-canvas");
    const ctx = canvas.getContext("2d");
    const slider = document.getElementById("bf-min-shared");
    const minValSpan = document.getElementById("bf-min-val");
    const sortSelect = document.getElementById("bf-sort");
    const searchInput = document.getElementById("bf-search");
    const statsText = document.getElementById("bf-stats-text");
    const inspector = document.getElementById("bf-inspector");
    const tooltip = document.getElementById("bf-tooltip");

    const LEFT_MARGIN = 290;
    const TOP_MARGIN = 24;
    const ROW_HEIGHT = 20;
    const COL_WIDTH = 11;

    let activeRows = new Array();
    let activeCols = new Array();
    let rowIndexById = new Map();
    let selectedRowIdx = null;
    let selectedColIdx = null;
    let hoveredRowIdx = null;
    let hoveredColIdx = null;

    function rebuildLayout() {
        const checkedTypes = new Set(
            Array.from(document.querySelectorAll(".bf-type-cb:checked")).map(cb => cb.value)
        );
        const minShared = parseInt(slider.value, 10);
        minValSpan.textContent = minShared;

        const visibleNodes = ALL_NODES.filter(n => checkedTypes.has(n.type));
        const visibleIds = new Set(visibleNodes.map(n => n.id));

        const filteredEdges = ALL_EDGES.filter(
            e => e.weight >= minShared && visibleIds.has(e.source) && visibleIds.has(e.target)
        );

        // Compute degree within current filter
        const degMap = new Map();
        visibleNodes.forEach(n => degMap.set(n.id, 0));
        filteredEdges.forEach(e => {
            degMap.set(e.source, (degMap.get(e.source) || 0) + 1);
            degMap.set(e.target, (degMap.get(e.target) || 0) + 1);
        });

        const sortMode = sortSelect.value;
        activeRows = visibleNodes.slice().sort((a, b) => {
            if (sortMode === "degree_desc") {
                const da = degMap.get(a.id) || 0;
                const db = degMap.get(b.id) || 0;
                if (db !== da) return db - da;
                return b.member_count - a.member_count;
            }
            if (sortMode === "members_desc") {
                if (b.member_count !== a.member_count) return b.member_count - a.member_count;
                return a.name.localeCompare(b.name);
            }
            if (a.type !== b.type) return a.type.localeCompare(b.type);
            return a.name.localeCompare(b.name);
        });

        rowIndexById = new Map();
        activeRows.forEach((n, idx) => rowIndexById.set(n.id, idx));

        // BioFabric column ordering: group edges by highest (topmost) endpoint row, then lower endpoint row
        activeCols = filteredEdges.map(e => {
            const r1 = rowIndexById.get(e.source);
            const r2 = rowIndexById.get(e.target);
            return {
                edge: e,
                topRow: Math.min(r1, r2),
                botRow: Math.max(r1, r2)
            };
        }).sort((a, b) => {
            if (a.topRow !== b.topRow) return a.topRow - b.topRow;
            return a.botRow - b.botRow;
        });

        selectedRowIdx = null;
        selectedColIdx = null;

        statsText.textContent = `Showing ${activeRows.length} groups and ${activeCols.length} overlap links (min ${minShared} shared members)`;
        drawBioFabric();
    }

    function drawBioFabric() {
        const width = Math.max(920, LEFT_MARGIN + (activeCols.length * COL_WIDTH) + 40);
        const height = Math.max(420, TOP_MARGIN + (activeRows.length * ROW_HEIGHT) + 30);

        const dpr = window.devicePixelRatio || 1;
        canvas.width = width * dpr;
        canvas.height = height * dpr;
        canvas.style.width = width + "px";
        canvas.style.height = height + "px";
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

        ctx.fillStyle = "#ffffff";
        ctx.fillRect(0, 0, width, height);

        const query = (searchInput.value || "").toLowerCase().trim();
        const focusRow = hoveredRowIdx !== null ? hoveredRowIdx : selectedRowIdx;
        const focusCol = hoveredColIdx !== null ? hoveredColIdx : selectedColIdx;

        // 1. Draw horizontal node lines & labels (BioFabric signature)
        activeRows.forEach((node, rIdx) => {
            const y = TOP_MARGIN + (rIdx * ROW_HEIGHT) + (ROW_HEIGHT / 2);
            const baseColor = PALETTE[rIdx % PALETTE.length];
            const isSearchMatch = query && node.name.toLowerCase().includes(query);
            const isFocused = (focusRow === rIdx) ||
                (focusCol !== null && (activeCols[focusCol].topRow === rIdx || activeCols[focusCol].botRow === rIdx));

            if (isFocused || isSearchMatch) {
                ctx.fillStyle = isFocused ? "#eff6ff" : "#fef9c3";
                ctx.fillRect(0, y - (ROW_HEIGHT / 2), width, ROW_HEIGHT);
            }

            // Determine span of horizontal node line (from leftmost to rightmost incident edge)
            let minX = LEFT_MARGIN;
            let maxX = LEFT_MARGIN + Math.max(20, activeCols.length * COL_WIDTH);
            activeCols.forEach((c, cIdx) => {
                if (c.topRow === rIdx || c.botRow === rIdx) {
                    const cx = LEFT_MARGIN + (cIdx * COL_WIDTH) + 6;
                    if (minX === LEFT_MARGIN || cx < minX) minX = cx;
                }
            });

            // Horizontal node line
            ctx.strokeStyle = isFocused ? baseColor : baseColor + "55";
            ctx.lineWidth = isFocused ? 2.5 : 1.4;
            ctx.beginPath();
            ctx.moveTo(LEFT_MARGIN, y);
            ctx.lineTo(maxX, y);
            ctx.stroke();

            // Left label
            ctx.font = (isFocused || isSearchMatch) ? "bold 11.5px Arial" : "11px Arial";
            ctx.fillStyle = isFocused ? "#0f172a" : "#334155";
            ctx.textAlign = "right";
            ctx.textBaseline = "middle";
            const shortName = node.name.length > 36 ? node.name.slice(0, 34) + "..." : node.name;
            ctx.fillText(`${shortName} (${node.member_count})`, LEFT_MARGIN - 10, y);
        });

        // 2. Draw vertical edge lines & square endpoint glyphs
        activeCols.forEach((col, cIdx) => {
            const x = LEFT_MARGIN + (cIdx * COL_WIDTH) + 6;
            const y1 = TOP_MARGIN + (col.topRow * ROW_HEIGHT) + (ROW_HEIGHT / 2);
            const y2 = TOP_MARGIN + (col.botRow * ROW_HEIGHT) + (ROW_HEIGHT / 2);
            const edgeColor = PALETTE[col.topRow % PALETTE.length];

            const isEdgeHighlighted = (focusCol === cIdx) ||
                (focusRow !== null && (col.topRow === focusRow || col.botRow === focusRow));
            const isDimmed = (focusRow !== null || focusCol !== null) && !isEdgeHighlighted;

            ctx.strokeStyle = isDimmed ? "#cbd5e1" : (isEdgeHighlighted ? "#0f172a" : edgeColor);
            ctx.lineWidth = isEdgeHighlighted ? 2.4 : Math.min(2.0, 1.0 + (col.edge.weight * 0.08));
            ctx.beginPath();
            ctx.moveTo(x, y1);
            ctx.lineTo(x, y2);
            ctx.stroke();

            // BioFabric square endpoint markers
            const sq = isEdgeHighlighted ? 6 : 4.5;
            ctx.fillStyle = isDimmed ? "#94a3b8" : (isEdgeHighlighted ? "#0f172a" : edgeColor);
            ctx.fillRect(x - (sq / 2), y1 - (sq / 2), sq, sq);
            ctx.fillRect(x - (sq / 2), y2 - (sq / 2), sq, sq);
        });
    }

    function showRowInspector(rIdx) {
        const node = activeRows[rIdx];
        if (!node) return;
        const badgeColor = PALETTE[rIdx % PALETTE.length];

        const connected = activeCols
            .filter(c => c.topRow === rIdx || c.botRow === rIdx)
            .map(c => {
                const otherIdx = c.topRow === rIdx ? c.botRow : c.topRow;
                return { other: activeRows[otherIdx], weight: c.edge.weight };
            })
            .sort((a, b) => b.weight - a.weight);

        const connHtml = connected.length
            ? connected.map(item => `<li><strong>${item.weight} shared</strong> &mdash; ${item.other.name}</li>`).join("")
            : "<li>No overlaps above current threshold.</li>";

        const membersHtml = node.members.map(m => `<li>${m}</li>`).join("");

        inspector.innerHTML = `
            <h2>${node.name}</h2>
            <span class="bf-badge" style="background:${badgeColor};">${TYPE_LABELS[node.type] || node.type}</span>
            <div><strong>Total Legislators:</strong> ${node.member_count}</div>
            <div class="bf-section-title">Top Overlapping Groups (${connected.length})</div>
            <ul class="bf-list">${connHtml}</ul>
            <div class="bf-section-title">Committee / Caucus Roster</div>
            <ul class="bf-list">${membersHtml}</ul>
        `;
    }

    function showEdgeInspector(cIdx) {
        const col = activeCols[cIdx];
        if (!col) return;
        const n1 = activeRows[col.topRow];
        const n2 = activeRows[col.botRow];
        const sharedHtml = col.edge.shared_members.map(m => `<li>${m}</li>`).join("");

        inspector.innerHTML = `
            <h2>Shared Membership Link (${col.edge.weight})</h2>
            <div style="margin-bottom:6px;"><strong>1.</strong> ${n1.name}</div>
            <div style="margin-bottom:8px;"><strong>2.</strong> ${n2.name}</div>




            const sharedHtml = edge.shared.map(p => {
                const pColor = p.party.includes("Republican") ? "#dc2626" : "#2563eb";
                return `
                    <div class="bf-list-item">
                        <span style="color:${pColor}; font-weight:bold;">&bull;</span>
                        <strong>${p.name}</strong> (${p.chamber[0]}-${p.district})
                    </div>
                `;
            }).join("");

            detailDiv.innerHTML = `
                <div class="bf-badge">Legislators in Both Groups (${edge.weight})</div>
                <h4 style="margin:8px 0 4px 0;">${rTop.name}</h4>
                <div style="color:#64748b; margin-bottom:8px;">&harr; <strong>${rBot.name}</strong></div>
                ${sharedHtml}
            `;
            draw();
            return;
        }
    }
}

// Otherwise check row click
const rIdx = Math.round((my - layout.topPad) / layout.rowH);
const row = layout.rows[rIdx];
if (row && Math.abs(my - row.y) <= layout.rowH / 2) {
    selectedRowId = (selectedRowId === row.id) ? null : row.id;
    selectedEdgeIdx = null;
    if (selectedRowId) {
        const membersHtml = row.members.map(p => {
            const pColor = p.party.includes("Republican") ? "#dc2626" : "#2563eb";
            return `
                <div class="bf-list-item">
                    <span style="color:${pColor}; font-weight:bold;">&bull;</span>
                    ${p.name} (${p.chamber[0]}-${p.district})
                </div>
            `;
        }).join("");

        detailDiv.innerHTML = `
            <div class="bf-badge">${row.type}</div>
            <h4 style="margin:8px 0 4px 0;">${row.name}</h4>
            <div style="color:#64748b; margin-bottom:8px;">
                ${row.member_count} Members &bull; ${row.degree} Overlapping Groups
            </div>
            ${membersHtml}
        `;
    } else {
        detailDiv.innerHTML = "";
    }
    draw();
}
});

slider.addEventListener("input", rebuildLayout);
searchInput.addEventListener("input", rebuildLayout);
document.querySelectorAll(".bf-type").forEach(cb => cb.addEventListener("change", rebuildLayout));

rebuildLayout();
</script>
</body>
</html>
"""

