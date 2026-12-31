* {
    box-sizing: border-box;
}
body {
    margin: 0;
    font-family: Arial, sans-serif;
    background: #f8fafc;
    color: #1e293b;
    display: flex;
    flex-direction: column;
    height: 100vh;
    overflow: hidden;
}
#net-topbar {
    background: #1e293b;
    color: #ffffff;
    padding: 8px 16px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 2px solid #0f172a;
    flex-shrink: 0;
}
#net-topbar h1 {
    margin: 0;
    font-size: 16px;
    font-weight: bold;
}
.net-nav-links {
    display: flex;
    gap: 8px;
}
.net-nav-btn {
    text-decoration: none;
    padding: 5px 11px;
    border-radius: 5px;
    font-size: 12px;
    font-weight: bold;
    background: #334155;
    color: #e2e8f0;
    border: 1px solid #475569;
}
.net-nav-btn:hover {
    background: #475569;
}
.net-nav-btn.active {
    background: #2563eb;
    color: #ffffff;
    border-color: #3b82f6;
}
#net-controls {
    background: #ffffff;
    border-bottom: 1px solid #cbd5e1;
    padding: 8px 16px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 14px;
    font-size: 12.5px;
    flex-shrink: 0;
}
.net-control-group {
    display: flex;
    align-items: center;
    gap: 6px;
}
.net-type-pill {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 3px 8px;
    border-radius: 12px;
    border: 1px solid #cbd5e1;
    background: #f1f5f9;
    cursor: pointer;
    font-weight: bold;
    font-size: 11.5px;
}
#net-search {
    padding: 5px 9px;
    border: 1px solid #94a3b8;
    border-radius: 5px;
    width: 230px;
    font-size: 12.5px;
}
#net-main {
    display: flex;
    flex: 1;
    overflow: hidden;
    position: relative;
}
#net-canvas {
    flex: 1;
    height: 100%;
    background: #f8fafc;
}
#net-legend {
    position: absolute;
    bottom: 14px;
    left: 14px;
    background: rgba(255, 255, 255, 0.94);
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 8px 12px;
    font-size: 11.5px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
    pointer-events: none;
}
.leg-row {
    display: flex;
    align-items: center;
    gap: 6px;
    margin-bottom: 3px;
}
.leg-dot {
    width: 11px;
    height: 11px;
    display: inline-block;
}
#net-sidebar {
    width: 370px;
    background: #ffffff;
    border-left: 1px solid #cbd5e1;
    display: flex;
    flex-direction: column;
    overflow-y: auto;
    padding: 14px;
    flex-shrink: 0;
}
.side-card {
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    padding: 10px 12px;
    margin-bottom: 12px;
    background: #f8fafc;
}
.side-list {
    list-style: none;
    padding: 0;
    margin: 6px 0 0 0;
}
.side-list li {
    padding: 5px 6px;
    border-bottom: 1px solid #e2e8f0;
    font-size: 12px;
    cursor: pointer;
    display: flex;
    justify-content: space-between;
    align-items: center;
}
.side-list li:hover {
    background: #eff6ff;
}
.role-tag {
    background: #fef3c7;
    color: #92400e;
    border: 1px solid #f59e0b;
    border-radius: 4px;
    padding: 1px 5px;
    font-size: 10.5px;
    font-weight: bold;
}
.btn-small {
    background: #16a34a;
    color: #fff;
    border: none;
    border-radius: 4px;
    padding: 4px 9px;
    font-size: 11.5px;
    font-weight: bold;
    cursor: pointer;
}
.btn-reset {
    background: #64748b;
    color: #fff;
    border: none;
    border-radius: 4px;
    padding: 5px 9px;
    font-size: 11.5px;
    font-weight: bold;
    cursor: pointer;
}
