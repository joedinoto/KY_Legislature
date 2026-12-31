(function () {
    const RAW_DATA = __GRAPH_DATA_JSON__;
    const container = document.getElementById("ky-network-canvas");
    const inspContent = document.getElementById("insp-content");
    const statsPill = document.getElementById("net-stats-pill");
    const slider = document.getElementById("min-shared-slider");
    const sliderValLabel = document.getElementById("min-shared-val");

    let network = null;
    let nodesDataset = new vis.DataSet();
    let edgesDataset = new vis.DataSet();

    const TYPE_COLORS = {
        Standing_Committees: "#f59e0b",
        Caucuses: "#8b5cf6",
        Interim_Committees: "#0d9488",
        Statutory_Special_Committees: "#64748b"
    };

    const TYPE_LABELS = {
        Standing_Committees: "Standing Committee",
        Caucuses: "Caucus",
        Interim_Committees: "Interim Committee",
        Statutory_Special_Committees: "Statutory / Special"
    };

    function getSelectedTypes() {
        const set = new Set();
        document.querySelectorAll(".net-type-cb:checked").forEach(cb => set.add(cb.value));
        return set;
    }

    function buildNetwork() {
        const enabledTypes = getSelectedTypes();
        const minShared = Number(slider.value || 2);
        sliderValLabel.textContent = minShared;
        resetInspector();

        const activeGroups = RAW_DATA.groups.filter(g => enabledTypes.has(g.group_type));
        const activeIds = new Set(activeGroups.map(g => g.id));

        const visNodes = activeGroups.map(g => {
            const color = TYPE_COLORS[g.group_type] || "#64748b";
            return {
                id: g.id,
                label: `${g.name}\n(${g.total_count})`,
                shape: "dot",
                size: 10 + Math.sqrt(g.total_count) * 4.5,
                color: {
                    background: color,
                    border: "#1e293b",
                    highlight: { background: color, border: "#000000" }
                },
                font: { size: 12, color: "#0f172a", face: "Arial" },
                title: `${g.name} (${TYPE_LABELS[g.group_type]})\nTotal Members: ${g.total_count} (House: ${g.house_count}, Senate: ${g.senate_count})`,
                _meta: g,
                _baseColor: color
            };
        });

        const visEdges = RAW_DATA.edges
            .filter(e => activeIds.has(e.from) && activeIds.has(e.to) && e.weight >= minShared)
            .map((e, idx) => ({
                id: "e_" + idx,
                from: e.from,
                to: e.to,
                width: Math.min(1 + e.weight * 0.45, 7),
                color: { color: "rgba(100, 116, 139, 0.45)", highlight: "#1d4ed8" },
                title: `${e.weight} shared member${e.weight === 1 ? "" : "s"}:\n${e.shared_members.join(", ")}`,
                _meta: e
            }));

        nodesDataset = new vis.DataSet(visNodes);
        edgesDataset = new vis.DataSet(visEdges);

        statsPill.textContent = `${visNodes.length} Groups | ${visEdges.length} Overlap Connections (>= ${minShared} shared members)`;

        const options = {
            layout: {
                randomSeed: 42
            },
            physics: {
                enabled: true,
                solver: "barnesHut",
                barnesHut: {
                    gravitationalConstant: -3800,
                    centralGravity: 0.35,
                    springLength: 145,
                    springConstant: 0.08,
                    damping: 0.45,
                    avoidOverlap: 0.85
                },
                stabilization: {
                    enabled: true,
                    iterations: 300,
                    updateInterval: 50,
                    fit: true
                },
                maxVelocity: 50,
                minVelocity: 0.75
            },
            interaction: {
                hover: true,
                tooltipDelay: 100
            }
        };

        if (network) network.destroy();
        network = new vis.Network(container, { nodes: nodesDataset, edges: edgesDataset }, options);

        network.once("stabilizationIterationsDone", function () {
            network.setOptions({ physics: { enabled: false } });
            network.fit({ animation: { duration: 250 } });
        });

        network.on("click", function (params) {
            if (params.nodes.length > 0) {
                focusGroup(params.nodes[0]);
            } else {
                clearHighlight();
            }
        });
    }

    function focusGroup(groupId) {
        const connectedNodes = new Set(network.getConnectedNodes(groupId));
        connectedNodes.add(groupId);
        const connectedEdges = new Set(network.getConnectedEdges(groupId));

        const nodeUpdates = new Array();
        nodesDataset.forEach(n => {
            if (connectedNodes.has(n.id)) {
                nodeUpdates.push({
                    id: n.id,
                    color: { background: n._baseColor, border: n.id === groupId ? "#000000" : "#1e293b" },
                    font: { color: "#0f172a", size: n.id === groupId ? 14 : 12 }
                });
            } else {
                nodeUpdates.push({
                    id: n.id,
                    color: { background: "#e2e8f0", border: "#cbd5e1" },
                    font: { color: "#cbd5e1", size: 10 }
                });
            }
        });
        nodesDataset.update(nodeUpdates);

        const edgeUpdates = new Array();
        edgesDataset.forEach(e => {
            edgeUpdates.push({
                id: e.id,
                color: {
                    color: connectedEdges.has(e.id) ? "#1d4ed8" : "rgba(226, 232, 240, 0.25)"
                }
            });
        });
        edgesDataset.update(edgeUpdates);

        renderGroupInspector(groupId);
        network.focus(groupId, { scale: 1.05, animation: { duration: 250 } });
    }

    function clearHighlight() {
        const nodeUpdates = new Array();
        nodesDataset.forEach(n => {
            nodeUpdates.push({
                id: n.id,
                color: { background: n._baseColor, border: "#1e293b" },
                font: { color: "#0f172a", size: 12 }
            });
        });
        nodesDataset.update(nodeUpdates);

        const edgeUpdates = new Array();
        edgesDataset.forEach(e => {
            edgeUpdates.push({
                id: e.id,
                color: { color: "rgba(100, 116, 139, 0.45)" }
            });
        });
        edgesDataset.update(edgeUpdates);
        resetInspector();
    }

    function resetInspector() {
        inspContent.innerHTML = `
            <div style="color:#64748b; line-height:1.5;">
                Click any <strong>committee or caucus node</strong> in the graph to view its House + Senate roster, Chairs, and shared-member connections.
            </div>`;
    }

    function renderGroupInspector(groupId) {
        const node = nodesDataset.get(groupId);
        if (!node) return;
        const g = node._meta;

        const connEdges = network.getConnectedEdges(groupId)
            .map(eid => edgesDataset.get(eid)._meta)
            .sort((a, b) => b.weight - a.weight);

        const overlapHtml = connEdges.map(e => {
            const otherId = e.from === groupId ? e.to : e.from;
            const otherNode = nodesDataset.get(otherId);
            if (!otherNode) return "";
            return `<li data-jump="${otherId}">
                <strong>${otherNode._meta.name}</strong> (${e.weight} shared)
                <div style="font-size:11px; color:#475569; margin-top:2px;">${e.shared_members.join(", ")}</div>
            </li>`;
        }).join("");

        const sortedMembers = Array.from(g.members).sort((a, b) => {
            const aLead = /Chair|Vice/i.test(a.role) ? 0 : 1;
            const bLead = /Chair|Vice/i.test(b.role) ? 0 : 1;
            if (aLead !== bLead) return aLead - bLead;
            if (a.chamber !== b.chamber) return a.chamber.localeCompare(b.chamber);
            return a.district - b.district;
        });

        const memberHtml = sortedMembers.map(m => {
            const pColor = m.party.includes("Republican") ? "#dc2626" : "#2563eb";
            const roleBadge = m.role && m.role !== "Member" ? `<span class="role-tag">${m.role}</span>` : "";
            return `<li style="cursor:default;">
                <span style="color:${pColor}; font-weight:bold;">[${m.party[0]}]</span>
                <strong>${m.name}</strong> (${m.chamber} ${m.district})${roleBadge}
            </li>`;
        }).join("");

        inspContent.innerHTML = `
            <div style="padding-bottom:8px; border-bottom:1px solid #e2e8f0; margin-bottom:10px;">
                <div style="font-size:11px; text-transform:uppercase; color:#64748b; font-weight:bold;">${TYPE_LABELS[g.group_type]}</div>
                <div style="font-size:15px; font-weight:bold; color:#0f172a; margin-top:2px;">${g.name}</div>
                <div style="font-size:12px; color:#334155; margin-top:3px;">
                    <strong>Total Size:</strong> ${g.total_count} (House: ${g.house_count}, Senate: ${g.senate_count})
                </div>
            </div>
            ${overlapHtml ? `<div style="font-weight:bold; margin-bottom:4px; color:#1e3a8a;">Connected Groups (${connEdges.length}):</div><ul class="insp-list" style="margin-bottom:12px;">${overlapHtml}</ul>` : ""}
            <div style="font-weight:bold; margin-bottom:4px;">Full Roster (${g.total_count}):</div>
            <ul class="insp-list">${memberHtml}</ul>
        `;

        inspContent.querySelectorAll("li[data-jump]").forEach(li => {
            li.addEventListener("click", () => {
                const targetId = li.getAttribute("data-jump");
                if (nodesDataset.get(targetId)) focusGroup(targetId);
            });
        });
    }

    // Quick Search
    const searchInput = document.getElementById("net-search");
    const searchResults = document.getElementById("net-search-results");
    if (searchInput && searchResults) {
        searchInput.addEventListener("input", () => {
            const q = (searchInput.value || "").toLowerCase().trim();
            searchResults.innerHTML = "";
            if (!q) {
                searchResults.style.display = "none";
                return;
            }
            const matches = new Array();
            nodesDataset.forEach(n => {
                const g = n._meta;
                const text = `${g.name} (${g.total_count} members)`;
                if (text.toLowerCase().includes(q)) {
                    matches.push({ id: n.id, text });
                }
            });
            matches.slice(0, 12).forEach(item => {
                const div = document.createElement("div");
                div.className = "net-search-item";
                div.textContent = item.text;
                div.addEventListener("click", () => {
                    searchInput.value = item.text;
                    searchResults.style.display = "none";
                    focusGroup(item.id);
                });
                searchResults.appendChild(div);
            });
            searchResults.style.display = matches.length > 0 ? "block" : "none";
        });

        searchInput.addEventListener("keydown", (e) => {
            if (e.key === "Enter") {
                e.preventDefault();
                const firstItem = searchResults.querySelector(".net-search-item");
                if (firstItem) firstItem.click();
            }
        });
    }

    document.querySelectorAll(".net-type-cb").forEach(cb => cb.addEventListener("change", buildNetwork));
    slider.addEventListener("input", buildNetwork);

    document.getElementById("net-reset-btn").addEventListener("click", () => {
        searchInput.value = "";
        searchResults.style.display = "none";
        clearHighlight();
        if (network) network.fit({ animation: { duration: 250 } });
    });

    buildNetwork();
})();
