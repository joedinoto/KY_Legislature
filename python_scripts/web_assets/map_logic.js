    
    (function() {
        const FILTER_OPTIONS = __OPTIONS_JSON__;
        const selectedState = {
            Standing_Committees: new Set(),
            Interim_Committees: new Set(),
            Statutory_Special_Committees: new Set(),
            Caucuses: new Set()
        };

        const panel = document.getElementById("ky-filter-panel");
        L.DomEvent.disableClickPropagation(panel);
        L.DomEvent.disableScrollPropagation(panel);

        const toggleBtn = document.getElementById("ky-toggle-btn");
        const filterBody = document.getElementById("ky-filter-body");
        toggleBtn.addEventListener("click", () => {
            const isHidden = filterBody.style.display === "none";
            filterBody.style.display = isHidden ? "block" : "none";
            toggleBtn.textContent = isHidden ? "Hide" : "Show";
        });

        function getActiveSelections() {
            const active = [];
            for (const [col, setObj] of Object.entries(selectedState)) {
                for (const val of setObj) {
                    active.push({ col, val });
                }
            }
            return active;
        }

        function getDefaultStyle(party) {
            const p = String(party || "");
            const fill = p.includes("Republican") ? "#d9534f" : p.includes("Democrat") ? "#337ab7" : "#888888";
            return {
                fillColor: fill,
                color: "#222222",
                weight: 1.2,
                fillOpacity: 0.45
            };
        }

        function applyMapFilters() {
            const active = getActiveSelections();
            const mode = document.querySelector('input[name="kyMatchMode"]:checked').value;
            let visibleMatches = 0;
            const matchedLayers = [];

            let leafletMap = null;
            for (const key in window) {
                if (window[key] && window[key] instanceof L.Map) {
                    leafletMap = window[key];
                    break;
                }
            }
            if (!leafletMap) return;

            leafletMap.eachLayer(function(layer) {
                if (layer.feature && layer.feature.properties && layer.feature.properties.District_Num !== undefined) {
                    const props = layer.feature.properties;
                    let baseStyle;

                    if (active.length === 0) {
                        baseStyle = getDefaultStyle(props.Party);
                    } else {
                        const checkFn = ({ col, val }) => {
                            const arr = props["arr_" + col] || [];
                            return arr.includes(val);
                        };
                        const isMatch = (mode === "ALL") ? active.every(checkFn) : active.some(checkFn);

                        if (isMatch) {
                            visibleMatches++;
                            matchedLayers.push(layer);
                            baseStyle = {
                                fillColor: "#f59e0b",
                                color: "#78350f",
                                weight: 2.5,
                                fillOpacity: 0.78
                            };
                            if (layer.bringToFront) layer.bringToFront();
                        } else {
                            baseStyle = {
                                fillColor: "#cbd5e1",
                                color: "#94a3b8",
                                weight: 0.8,
                                fillOpacity: 0.18
                            };
                        }
                    }

                    // Save the active style on the layer and apply it
                    layer._kyCurrentStyle = baseStyle;
                    layer.setStyle(baseStyle);

                    // Bind clean hover highlight & click-to-table once
                    if (!layer._kyHoverBound) {
                        layer._kyHoverBound = true;
                        layer.on("mouseover", function() {
                            this.setStyle({ weight: 3, color: "#000000" });
                            if (this.bringToFront) this.bringToFront();
                        });
                        layer.on("mouseout", function() {
                            if (this._kyCurrentStyle) {
                                this.setStyle(this._kyCurrentStyle);
                            }
                        });
                        layer.on("click", function() {
                            if (getActiveSelections().length === 0 && typeof window.renderKyResultsTable === "function") {
                                window.renderKyResultsTable([this], true, true);
                            }
                        });
                    }
                }
            });

            const countEl = document.getElementById("ky-match-count");
            if (active.length === 0) {
                countEl.textContent = "No active filters";
            } else {
                countEl.textContent = visibleMatches + " matching district" + (visibleMatches === 1 ? "" : "s") + " in view";
            }

            if (typeof window.renderKyResultsTable === "function") {
                window.renderKyResultsTable(matchedLayers, active.length > 0);
            }

        }



        function renderPills(col) {
            const container = document.getElementById("pills_" + col);
            container.innerHTML = "";
            selectedState[col].forEach(val => {
                const pill = document.createElement("div");
                pill.className = "ky-pill";
                pill.innerHTML = `${val} <span title="Remove">&times;</span>`;
                pill.querySelector("span").addEventListener("click", () => {
                    selectedState[col].delete(val);
                    renderPills(col);
                    renderDropdown(col, document.getElementById("search_" + col).value);
                    applyMapFilters();
                });
                container.appendChild(pill);
            });
        }

        function renderDropdown(col, queryText) {
            const listEl = document.getElementById("list_" + col);
            const q = (queryText || "").toLowerCase().trim();
            const matches = FILTER_OPTIONS[col].filter(item => item.toLowerCase().includes(q));

            listEl.innerHTML = "";
            if (matches.length === 0) {
                listEl.innerHTML = "<div style='padding:6px 8px; color:#888;'>No matches</div>";
                return;
            }

            matches.forEach(item => {
                const row = document.createElement("label");
                row.className = "ky-dropdown-item";
                const checked = selectedState[col].has(item) ? "checked" : "";
                row.innerHTML = `<input type="checkbox" ${checked}> <span>${item}</span>`;
                row.querySelector("input").addEventListener("change", (e) => {
                    if (e.target.checked) {
                        selectedState[col].add(item);
                    } else {
                        selectedState[col].delete(item);
                    }
                    renderPills(col);
                    applyMapFilters();
                });
                listEl.appendChild(row);
            });
        }

        Object.keys(FILTER_OPTIONS).forEach(col => {
            const input = document.getElementById("search_" + col);
            const listEl = document.getElementById("list_" + col);

            input.addEventListener("focus", () => {
                document.querySelectorAll(".ky-dropdown-list").forEach(el => el.style.display = "none");
                renderDropdown(col, input.value);
                listEl.style.display = "block";
            });

            input.addEventListener("input", () => {
                renderDropdown(col, input.value);
                listEl.style.display = "block";
            });
        });

        document.addEventListener("click", (e) => {
            if (!e.target.closest(".ky-filter-group")) {
                document.querySelectorAll(".ky-dropdown-list").forEach(el => el.style.display = "none");
            }
        });

        document.querySelectorAll('input[name="kyMatchMode"]').forEach(r => {
            r.addEventListener("change", applyMapFilters);
        });

        document.getElementById("ky-clear-btn").addEventListener("click", () => {
            Object.keys(selectedState).forEach(col => {
                selectedState[col].clear();
                renderPills(col);
                document.getElementById("search_" + col).value = "";
            });
            applyMapFilters();
        });


    // Highlight searched district(s) with a bold dark border and richer R/D party fill
    window.highlightKySelection = function(targetLayers) {
        const selectedSet = new Set(targetLayers || []);
        const allLayers = [];
        const seen = new Set();

        function collect(node) {
            if (!node || seen.has(node)) return;
            seen.add(node);
            if (node.feature && node.feature.properties && node.feature.properties.District_Num !== undefined) {
                allLayers.push(node);
            } else if (typeof node.eachLayer === "function") {
                node.eachLayer(collect);
            }
        }
        for (const key in window) {
            try {
                const obj = window[key];
                if (obj && (obj instanceof L.Layer || typeof obj.eachLayer === "function")) collect(obj);
            } catch (e) {}
        }

        allLayers.forEach(layer => {
            const p = layer.feature.properties;
            const isRep = String(p.Party || "").includes("Republican");
            const isDem = String(p.Party || "").includes("Democrat");

            if (selectedSet.has(layer)) {
                const boldStyle = {
                    fillColor: isRep ? "#b91c1c" : isDem ? "#1d4ed8" : "#4b5563",
                    color: "#000000",
                    weight: 4,
                    fillOpacity: 0.75
                };
                layer._kyCurrentStyle = boldStyle;
                layer.setStyle(boldStyle);
                if (layer.bringToFront) layer.bringToFront();
            } else {
                const defaultStyle = getDefaultStyle(p.Party);
                layer._kyCurrentStyle = defaultStyle;
                layer.setStyle(defaultStyle);
            }
        });
    };


    // --- Quick Search: County, Member, or District ---
    window.zoomToKyLayer = function(targetLayer, openPopupFlag) {
        let leafletMap = null;
        for (const key in window) {
            if (window[key] && window[key] instanceof L.Map) {
                leafletMap = window[key];
                break;
            }
        }
        if (!leafletMap) return;

        // Auto-switch the House / Senate radio button if needed
        const targetChamber = targetLayer.feature.properties.Chamber;
        document.querySelectorAll(".leaflet-control-layers-base label").forEach(lbl => {
            const input = lbl.querySelector("input[type='radio']");
            if (input && (lbl.textContent || "").includes(targetChamber) && !input.checked) {
                input.click();
            }
        });

        setTimeout(() => {
            if (targetLayer.getBounds) {
                leafletMap.fitBounds(targetLayer.getBounds(), { maxZoom: 10, padding: [35, 35] });
            }
            window.highlightKySelection([targetLayer]);
            if (openPopupFlag && targetLayer.openPopup) {
                targetLayer.openPopup();
            }
        }, 120);
    };

    (function initQuickSearch() {
        const qInput = document.getElementById("ky-quick-search-input");
        const qList = document.getElementById("ky-quick-search-list");
        if (!qInput || !qList) return;

        function getAllDistrictLayers() {
            const seen = new Set();
            const layers = [];

            function collectFrom(obj) {
                if (!obj) return;
                if (obj.feature && obj.feature.properties && obj.feature.properties.District_Num !== undefined) {
                    const p = obj.feature.properties;
                    const uid = `${p.Chamber}_${p.District_Num}`;
                    if (!seen.has(uid)) {
                        seen.add(uid);
                        layers.push(obj);
                    }
                } else if (typeof obj.eachLayer === "function") {
                    obj.eachLayer(child => collectFrom(child));
                }
            }

            for (const key in window) {
                try {
                    const val = window[key];
                    if (val && typeof val === "object" && (val instanceof L.Layer || typeof val.eachLayer === "function")) {
                        collectFrom(val);
                    }
                } catch (e) {}
            }
            return layers;
        }


        function updateQuickSearch() {
            const q = (qInput.value || "").toLowerCase().trim();
            qList.innerHTML = "";
            if (!q) {
                qList.style.display = "none";
                return;
            }

            const allLayers = getAllDistrictLayers();
            const countyMap = new Map();
            const memberMatches = [];

            allLayers.forEach(layer => {
                const p = layer.feature.properties;

                // 1. Index counties (stripping "(Part)")
                String(p.Counties || "").split(",").forEach(c => {
                    const cleanC = c.replace(/\(Part\)/gi, "").trim();
                    if (cleanC && cleanC.toLowerCase().includes(q)) {
                        if (!countyMap.has(cleanC)) countyMap.set(cleanC, []);
                        countyMap.get(cleanC).push(layer);
                    }
                });

                // 2. Match legislator name or district label ("House 79", "Senate 36", "Dist 13", or plain number "79")
                const chamberDist = `${p.Chamber} ${p.District_Num}`.toLowerCase();
                const fullDist = `${p.Chamber} District ${p.District_Num}`.toLowerCase();
                const shortDist = `dist ${p.District_Num}`;
                const exactNum = String(p.District_Num) === q;

                if (
                    String(p.Name || "").toLowerCase().includes(q) ||
                    chamberDist.includes(q) ||
                    fullDist.includes(q) ||
                    shortDist.includes(q) ||
                    exactNum
                ) {
                    memberMatches.push(layer);
                }
            });

            // Render County matches first
            // 1. COUNTY click handler (highlights all districts in that county)
            Array.from(countyMap.keys()).sort().slice(0, 8).forEach(countyName => {
                const cLayers = countyMap.get(countyName);
                const row = document.createElement("div");
                row.className = "ky-dropdown-item";
                row.style.fontWeight = "bold";
                row.style.color = "#1e3a8a";
                row.textContent = `County: ${countyName} (${cLayers.length} district${cLayers.length === 1 ? "" : "s"})`;

                row.addEventListener("click", () => {
                    qInput.value = `${countyName} County`;
                    qList.style.display = "none";
                    window.renderKyResultsTable(
                        cLayers,
                        true,
                        false,
                        `${countyName} County — All House & Senate Representatives (${cLayers.length})`
                    );

                    window._kyQuickSelectedLayers = cLayers;
                    window.highlightKySelection(cLayers);

                    let leafletMap = null;
                    for (const key in window) {
                        if (window[key] && window[key] instanceof L.Map) {
                            leafletMap = window[key];
                            break;
                        }
                    }
                    const visible = cLayers.filter(l => leafletMap && leafletMap.hasLayer(l));
                    const zoomSet = visible.length > 0 ? visible : cLayers;
                    if (leafletMap && zoomSet.length > 0) {
                        leafletMap.fitBounds(L.featureGroup(zoomSet).getBounds(), { maxZoom: 10, padding: [40, 40] });
                    }
                });
                qList.appendChild(row);
            });

            // 2. MEMBER / DISTRICT click handler (highlights that single district)
            memberMatches.slice(0, 12).forEach(layer => {
                const p = layer.feature.properties;
                const row = document.createElement("div");
                row.className = "ky-dropdown-item";
                row.textContent = `${p.Chamber} Dist. ${p.District_Num}: ${p.Name} (${p.Party}) — ${p.Counties}`;
                row.addEventListener("click", () => {
                    qInput.value = `${p.Name} (${p.Chamber} ${p.District_Num})`;
                    qList.style.display = "none";
                    window._kyQuickSelectedLayers = [layer];
                    window.renderKyResultsTable([layer], true, true);
                    window.zoomToKyLayer(layer, true);
                });
                qList.appendChild(row);
            });


            // Render Member & District matches
            memberMatches.slice(0, 12).forEach(layer => {
                const p = layer.feature.properties;
                const row = document.createElement("div");
                row.className = "ky-dropdown-item";
                row.textContent = `${p.Chamber} Dist. ${p.District_Num}: ${p.Name} (${p.Party}) — ${p.Counties}`;
                row.addEventListener("click", () => {
                    qInput.value = `${p.Name} (${p.Chamber} ${p.District_Num})`;
                    qList.style.display = "none";
                    window.renderKyResultsTable([layer], true, true);
                    window.zoomToKyLayer(layer, true);
                });
                qList.appendChild(row);
            });

            qList.style.display = qList.children.length > 0 ? "block" : "none";
        }

        qInput.addEventListener("input", updateQuickSearch);
        qInput.addEventListener("focus", updateQuickSearch);
        
                qInput.addEventListener("keydown", (e) => {
            if (e.key === "Enter") {
                e.preventDefault();
                const firstItem = qList.querySelector(".ky-dropdown-item");
                if (firstItem) firstItem.click();
            }
        });


        // Also clear quick-search input when clicking "Clear All"
        const clearBtn = document.getElementById("ky-clear-btn");
        if (clearBtn) {
            clearBtn.addEventListener("click", () => {
                qInput.value = "";
                qList.style.display = "none";
            });
        }
    })();


        setTimeout(() => {
            for (const key in window) {
                if (window[key] && window[key] instanceof L.Map) {
                    window[key].on("baselayerchange", applyMapFilters);
                    applyMapFilters();
                    break;
                }
            }
        }, 300);
    })();
       
    window._kyCurrentTableRows = [];

    window.renderKyResultsTable = function(matchedLayers, hasActiveFilters, isSingleClick, customTitle) {
        const tbody = document.getElementById("ky-results-tbody");
        const titleEl = document.getElementById("ky-table-title");
        if (!tbody || !titleEl) return;

        if (!hasActiveFilters) {
            window._kyCurrentTableRows = [];
            titleEl.textContent = "Filtered Legislators (Click a district or select a filter above)";
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" style="text-align:center; color:#64748b; padding:18px;">
                        Click any district on the map or use the filter box in the top-left to list legislators here.
                    </td>
                </tr>`;
            return;
        }

        matchedLayers.sort((a, b) => a.feature.properties.District_Num - b.feature.properties.District_Num);
        window._kyCurrentTableRows = matchedLayers;

        const chamberName = matchedLayers.length > 0 ? matchedLayers[0].feature.properties.Chamber : "Active Chamber";

     if (customTitle) {
         titleEl.textContent = customTitle;
     } else if (isSingleClick && matchedLayers.length === 1) {
         const p = matchedLayers[0].feature.properties;
         titleEl.textContent = `Selected District: ${p.Chamber} District ${p.District_Num} — ${p.Name}`;
     } else {
         titleEl.textContent = `${chamberName} Matching Legislators (${matchedLayers.length})`;
     }


        if (matchedLayers.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" style="text-align:center; color:#64748b; padding:18px;">
                        No legislators in the active chamber match the selected filter combination.
                    </td>
                </tr>`;
            return;
        }

        tbody.innerHTML = "";
        matchedLayers.forEach(layer => {
            const p = layer.feature.properties;
            const isRep = String(p.Party || "").includes("Republican");
            const badgeColor = isRep ? "#b22222" : "#1e5aa8";
            const partyShort = isRep ? "R" : "D";

            const standingList = (p.arr_Standing_Committees || []).join(", ") || "—";
            const caucusList = (p.arr_Caucuses || []).join(", ") || "—";
            const emailHtml = p.Email
                ? `<a href="mailto:${p.Email}" onclick="event.stopPropagation();">${p.Email}</a>`
                : "N/A";
            const profileLink = p.Profile_URL
                ? `<br><a href="${p.Profile_URL}" target="_blank" onclick="event.stopPropagation();" style="font-size:11px;">LRC Profile &rarr;</a>`
                : "";

            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td><strong>${p.Chamber} ${p.District_Num}</strong></td>
                <td>
                    <span class="ky-party-badge" style="background:${badgeColor};">${partyShort}</span>
                    <strong>${p.Name}</strong>${profileLink}
                </td>
                <td>${p.Counties || "N/A"}<br><span style="color:#64748b; font-size:11px;">Home: ${p.Home_City || "N/A"}</span></td>
                <td>${emailHtml}<br><span style="color:#475569; font-size:11px;">${p.Phone || ""}</span></td>
                <td style="font-size:11.5px;">${standingList}</td>
                <td style="font-size:11.5px;">${caucusList}</td>
            `;

            tr.addEventListener("click", () => {
                let leafletMap = null;
                for (const key in window) {
                    if (window[key] && window[key] instanceof L.Map) {
                        leafletMap = window[key];
                        break;
                    }
                }
                if (leafletMap && layer.getBounds) {
                    leafletMap.fitBounds(layer.getBounds(), { maxZoom: 10, padding: [30, 30] });
                    layer.openPopup();
                }
            });

            tbody.appendChild(tr);
        });
    };

    // Automatically inject the Download CSV button into the bottom table header
    (function() {
        const header = document.getElementById("ky-results-header");
        if (!header || document.getElementById("ky-download-csv-btn")) return;

        const btn = document.createElement("button");
        btn.id = "ky-download-csv-btn";
        btn.type = "button";
        btn.textContent = "Download CSV";
        btn.style.cssText = "background:#16a34a; color:white; border:none; border-radius:4px; padding:4px 10px; cursor:pointer; font-size:11.5px; font-weight:bold; margin-left:10px;";
        header.appendChild(btn);

        btn.addEventListener("click", () => {
            const rows = window._kyCurrentTableRows || [];
            if (rows.length === 0) {
                alert("No legislators are currently listed in the table. Select a filter or click a district first.");
                return;
            }

            const headers = [
                "Chamber", "District", "Name", "Party", "Counties", "Home_City",
                "Email", "Phone", "Standing_Committees", "Interim_Committees",
                "Statutory_Special_Committees", "Caucuses", "Profile_URL"
            ];

            const escapeCsv = (val) => {
                const s = (val === null || val === undefined) ? "" : String(val);
                return '"' + s.replace(/"/g, '""') + '"';
            };

            const csvLines = [headers.join(",")];
            rows.forEach(layer => {
                const p = layer.feature.properties;
                const line = [
                    p.Chamber, p.District_Num, p.Name, p.Party, p.Counties, p.Home_City,
                    p.Email, p.Phone,
                    (p.arr_Standing_Committees || []).join(" | "),
                    (p.arr_Interim_Committees || []).join(" | "),
                    (p.arr_Statutory_Special_Committees || []).join(" | "),
                    (p.arr_Caucuses || []).join(" | "),
                    p.Profile_URL
                ].map(escapeCsv).join(",");
                csvLines.push(line);
            });

            const blob = new Blob([csvLines.join("\n")], { type: "text/csv;charset=utf-8;" });
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            const chamberSlug = (rows[0].feature.properties.Chamber || "ky").toLowerCase();
            a.href = url;
            a.download = `ky_${chamberSlug}_filtered_legislators.csv`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
        });
    })();
    
