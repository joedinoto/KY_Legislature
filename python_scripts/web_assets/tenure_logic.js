(function () {
    const DATA = __TENURE_DATA_JSON__;
    const MIN_YEAR = DATA.min_year;
    const MAX_YEAR = DATA.max_year;
    const SPAN = (MAX_YEAR - MIN_YEAR) + 1;

    const searchInput = document.getElementById("ten-search");
    const chamberSelect = document.getElementById("ten-chamber");
    const partySelect = document.getElementById("ten-party");
    const sortSelect = document.getElementById("ten-sort");
    const switchOnlyCb = document.getElementById("ten-switch-only");
    const leaderOnlyCb = document.getElementById("ten-leader-only");
    const tbody = document.getElementById("ten-tbody");
    const countLabel = document.getElementById("ten-count-label");
    const axisHeader = document.getElementById("ten-axis-header");

    const groupTypeSelect = document.getElementById("ten-group-type");
    const groupNameSelect = document.getElementById("ten-group-name");
    const GROUP_OPTIONS = DATA.group_options || {};

    function populateGroupNames() {
        const selectedType = groupTypeSelect.value;
        const currentVal = groupNameSelect.value;
        groupNameSelect.innerHTML = '<option value="ALL">-- All Committees &amp; Caucuses --</option>';

        let names = new Array();
        if (selectedType === "ALL") {
            const allSet = new Set();
            Object.values(GROUP_OPTIONS).forEach(arr => arr.forEach(n => allSet.add(n)));
            names = Array.from(allSet).sort();
        } else {
            names = GROUP_OPTIONS[selectedType] || new Array();
        }

        names.forEach(name => {
            const opt = document.createElement("option");
            opt.value = name;
            opt.textContent = name;
            groupNameSelect.appendChild(opt);
        });

        if (names.includes(currentVal)) {
            groupNameSelect.value = currentVal;
        }
    }

    const tickYears = new Array();
    for (let y = 1990; y <= MAX_YEAR; y += 5) {
        tickYears.push(y);
    }
    if (tickYears[tickYears.length - 1] !== MAX_YEAR) {
        tickYears.push(MAX_YEAR);
    }

    function yearToLeftPct(year) {
        return ((year - MIN_YEAR) / SPAN) * 100;
    }

    function rangeToWidthPct(startYear, endYear) {
        const years = Math.max(1, (endYear - startYear) + 1);
        return (years / SPAN) * 100;
    }

    tickYears.forEach(y => {
        const tick = document.createElement("span");
        tick.className = "ten-axis-tick";
        tick.style.left = yearToLeftPct(y) + "%";
        tick.textContent = y;
        axisHeader.appendChild(tick);
    });

    function renderChart() {
        const q = searchInput ? (searchInput.value || "").toLowerCase().trim() : "";
        const chamber = chamberSelect.value;
        const party = partySelect.value;
        const sortMode = sortSelect.value;
        const switchOnly = switchOnlyCb.checked;
        const leaderOnly = leaderOnlyCb ? leaderOnlyCb.checked : false;
        const gType = groupTypeSelect.value;
        const gName = groupNameSelect.value;

        let rows = DATA.members.filter(m => {
            if (chamber !== "ALL" && m.chamber !== chamber) return false;
            if (party !== "ALL" && !m.party.includes(party)) return false;
            if (switchOnly && !m.switched_chamber) return false;
            if (leaderOnly && !m.has_leadership) return false;

            if (gType !== "ALL" || gName !== "ALL") {
                const memberGroups = m.groups || {};
                if (gType !== "ALL" && gName === "ALL") {
                    if (!memberGroups[gType] || memberGroups[gType].length === 0) return false;
                } else if (gType !== "ALL" && gName !== "ALL") {
                    if (!memberGroups[gType] || !memberGroups[gType].includes(gName)) return false;
                } else {
                    const anyMatch = Object.values(memberGroups).some(arr => arr.includes(gName));
                    if (!anyMatch) return false;
                }
            }

            if (q) {
                const hay = `${m.name} ${m.chamber} ${m.district} ${m.counties} ${m.service_raw}`.toLowerCase();
                if (!hay.includes(q)) return false;
            }
            return true;
        });

        rows.sort((a, b) => {
            if (sortMode === "total_desc") {
                if (b.total_years !== a.total_years) return b.total_years - a.total_years;
                return a.earliest_year - b.earliest_year;
            }
            if (sortMode === "start_asc") {
                if (a.earliest_year !== b.earliest_year) return a.earliest_year - b.earliest_year;
                return b.total_years - a.total_years;
            }
            if (sortMode === "current_desc") {
                if (b.current_chamber_years !== a.current_chamber_years) return b.current_chamber_years - a.current_chamber_years;
                return b.total_years - a.total_years;
            }
            if (sortMode === "district_asc") {
                if (a.chamber !== b.chamber) return a.chamber.localeCompare(b.chamber);
                return a.district - b.district;
            }
            return a.last_name.localeCompare(b.last_name);
        });

        const switcherCount = rows.filter(r => r.switched_chamber).length;
        countLabel.textContent = `Showing ${rows.length} legislator${rows.length === 1 ? "" : "s"} (${switcherCount} served in both chambers)`;

        tbody.innerHTML = "";
        rows.forEach(m => {
            const tr = document.createElement("tr");
            tr.className = "ten-row";

            const pClass = m.party.includes("Republican") ? "rep" : "dem";
            const nameHtml = m.profile_url
                ? `<a href="${m.profile_url}" target="_blank" class="ten-member-name">${m.name}</a>`
                : `<span class="ten-member-name">${m.name}</span>`;

            const goldStar = m.chamber_leadership
                ? `<span class="ten-star-gold" title="Chamber Leadership: ${m.chamber_leadership}">&#9733;</span>`
                : "";
            const leadPill = m.chamber_leadership
                ? `<span class="ten-leader-badge">${m.chamber_leadership}</span>`
                : "";

            // Check if member is Chair / Co-Chair of the currently selected committee or caucus
            let isSelectedGroupChair = false;
            if (gName !== "ALL" && m.chair_groups) {
                if (gType !== "ALL") {
                    isSelectedGroupChair = (m.chair_groups[gType] || new Array()).includes(gName);
                } else {
                    isSelectedGroupChair = Object.values(m.chair_groups).some(arr => arr.includes(gName));
                }
            }
            const silverStar = isSelectedGroupChair
                ? `<span class="ten-star-silver" title="Chair / Co-Chair of ${gName}">&#9733;</span>`
                : "";

            const switchTag = m.switched_chamber
                ? `<span class="ten-switch-badge" title="Served in both House and Senate">Switched</span>`
                : "";

            const tdMember = document.createElement("td");
            tdMember.className = "ten-member-cell";
            tdMember.innerHTML = `
                <div>${goldStar}${silverStar}${nameHtml}${leadPill}${switchTag}</div>
                <div class="ten-meta">${m.chamber} Dist. ${m.district} (${m.party[0]}) &bull; ${m.service_raw}</div>
            `;

            const tdYears = document.createElement("td");
            tdYears.className = "ten-years-cell";
            tdYears.textContent = m.total_years;
            tdYears.title = `${m.service_raw} (${m.total_years} distinct calendar year${m.total_years === 1 ? "" : "s"})`;

            const tdTrack = document.createElement("td");
            tdTrack.className = "ten-timeline-cell";

            const track = document.createElement("div");
            track.className = "ten-track";

            tickYears.forEach(y => {
                const gl = document.createElement("div");
                gl.className = "ten-grid-line";
                gl.style.left = yearToLeftPct(y) + "%";
                track.appendChild(gl);
            });

            m.segments.forEach(seg => {
                const bar = document.createElement("div");
                const isOpposite = seg.chamber !== m.chamber;
                bar.className = (isOpposite ? "ten-bar-opposite " : "ten-bar-current ") + pClass;
                bar.style.left = yearToLeftPct(seg.start) + "%";
                bar.style.width = rangeToWidthPct(seg.start, seg.end) + "%";
                const endLabel = seg.is_present ? "Present" : seg.end;
                bar.title = `${m.name}: ${seg.chamber} (${seg.start} - ${endLabel})`;
                track.appendChild(bar);
            });

            tdTrack.appendChild(track);
            tr.appendChild(tdMember);
            tr.appendChild(tdYears);
            tr.appendChild(tdTrack);
            tbody.appendChild(tr);
        });
    }

    if (searchInput) {
        searchInput.addEventListener("input", renderChart);
    }
    chamberSelect.addEventListener("change", renderChart);
    partySelect.addEventListener("change", renderChart);
    sortSelect.addEventListener("change", renderChart);
    switchOnlyCb.addEventListener("change", renderChart);
    if (leaderOnlyCb) {
        leaderOnlyCb.addEventListener("change", renderChart);
    }

    groupTypeSelect.addEventListener("change", () => {
        populateGroupNames();
        renderChart();
    });
    groupNameSelect.addEventListener("change", renderChart);

    populateGroupNames();
    renderChart();
})();

