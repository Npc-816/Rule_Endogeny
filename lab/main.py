"""
Rule_Endogeny · Lab
Non-equilibrium Steady-State Information Compression System
----------------------
FastAPI backend + embedded HTML/CSS/JS dashboard frontend.
Desktop-native window via pywebview (default) or browser via --web.

Usage:
    python -m Rule_Endogeny --lab       # desktop window (native)
    python -m Rule_Endogeny --web       # browser dashboard
    python lab/main.py                  # desktop window (native)
    python lab/main.py --demo           # desktop window (mock data)
    python lab/main.py --web            # browser
"""

import argparse
import json
import sys
import time
import threading
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# ── Optional FastAPI import ───────────────────────
try:
    from fastapi import FastAPI
    from fastapi.responses import HTMLResponse
    import uvicorn
    _HAS_FASTAPI = True
except ImportError:
    _HAS_FASTAPI = False

# ── Optional pywebview import ────────────────────
try:
    import webview
    _HAS_WEBVIEW = True
except ImportError:
    _HAS_WEBVIEW = False


# ══════════════════════════════════════════════════
#  Dashboard HTML (single-file, dark theme)
# ══════════════════════════════════════════════════

DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Rule_Endogeny · Web Dashboard</title>
<style>
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
:root {
  --bg-primary: #0a0e14;
  --bg-secondary: #111820;
  --bg-card: rgba(17, 24, 32, 0.85);
  --border: rgba(255,255,255,0.08);
  --border-glow: rgba(80,200,120,0.5);
  --text-primary: #e6e6e6;
  --text-secondary: #8b949e;
  --text-muted: #545d68;
  --accent-blue: #58a6ff;
  --accent-green: #3fb950;
  --accent-yellow: #d29922;
  --accent-orange: #db6d28;
  --accent-red: #f85149;
  --accent-purple: #a371f7;
  --font-mono: 'Cascadia Code', 'Fira Code', 'JetBrains Mono', 'Consolas', monospace;
  --font-sans: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  --radius: 12px;
  --transition: 400ms ease;
}
html, body {
  background: var(--bg-primary);
  color: var(--text-primary);
  font-family: var(--font-sans);
  font-size: 14px;
  line-height: 1.5;
  min-height: 100vh;
  overflow-x: hidden;
}
::-webkit-scrollbar { width: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.1); border-radius: 3px; }

.app-container { max-width: 1400px; margin: 0 auto; padding: 16px 24px 32px; }

/* ── Tab bar ──────────────────────────── */
.tab-bar {
  display: flex;
  gap: 2px;
  margin-bottom: 16px;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 4px;
  backdrop-filter: blur(10px);
}
.tab-btn {
  flex: 1;
  padding: 8px 0;
  text-align: center;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-muted);
  background: transparent;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  transition: all 200ms ease;
  letter-spacing: 0.3px;
}
.tab-btn:hover { color: var(--text-secondary); background: rgba(255,255,255,0.04); }
.tab-btn.active { color: var(--accent-blue); background: rgba(88,166,255,0.1); }
.tab-panel { display: none; }
.tab-panel.active { display: block; }

/* ── Status Bar ───────────────────────── */
.status-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 20px;
  margin-bottom: 20px;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  backdrop-filter: blur(10px);
}
.status-left { display: flex; align-items: center; gap: 16px; }
.status-right { display: flex; align-items: center; gap: 24px; font-family: var(--font-mono); font-size: 13px; color: var(--text-secondary); }
.status-title {
  font-family: var(--font-sans);
  font-size: 18px;
  font-weight: 700;
  letter-spacing: -0.3px;
  color: var(--text-primary);
}
.status-indicator { display: flex; align-items: center; gap: 8px; font-size: 13px; }
.status-dot {
  width: 10px; height: 10px;
  border-radius: 50%;
  animation: pulse-dot 2s ease-in-out infinite;
}
.status-dot.running { background: var(--accent-green); box-shadow: 0 0 8px var(--accent-green); }
.status-dot.stopped { background: var(--accent-red); box-shadow: 0 0 8px var(--accent-red); animation: none; }
.status-dot.connecting { background: var(--accent-yellow); box-shadow: 0 0 8px var(--accent-yellow); }
@keyframes pulse-dot {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.5; transform: scale(0.85); }
}
.status-mode {
  padding: 3px 10px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.8px;
  background: rgba(88,166,255,0.12);
  color: var(--accent-blue);
  border: 1px solid rgba(88,166,255,0.2);
}
.status-uptime { font-family: var(--font-mono); }

/* ── KPI Section ──────────────────────── */
.kpi-section { margin-bottom: 20px; }
.kpi-grid {
  display: grid;
  grid-template-columns: 1.4fr repeat(4, 1fr);
  gap: 12px;
}
.kpi-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px 20px;
  backdrop-filter: blur(10px);
  transition: border-color var(--transition), box-shadow var(--transition);
  position: relative;
  overflow: hidden;
}
.kpi-card.glow-active {
  border-color: var(--border-glow);
  box-shadow: 0 0 20px rgba(80,200,120,0.15), inset 0 0 20px rgba(80,200,120,0.03);
  animation: glow-pulse 1.5s ease-out forwards;
}
@keyframes glow-pulse {
  0%   { box-shadow: 0 0 30px rgba(80,200,120,0.35), inset 0 0 30px rgba(80,200,120,0.08); }
  100% { box-shadow: 0 0 8px rgba(80,200,120,0.08), inset 0 0 8px rgba(80,200,120,0.02); }
}
.kpi-label {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 1px;
  color: var(--text-muted);
  margin-bottom: 6px;
  font-weight: 500;
}
.kpi-value {
  font-family: var(--font-mono);
  font-size: 32px;
  font-weight: 700;
  line-height: 1.1;
  transition: opacity var(--transition), transform var(--transition);
  color: var(--text-primary);
}
.kpi-value.updating { opacity: 0.4; transform: translateY(-2px); }
.kpi-card.primary .kpi-value { font-size: 42px; color: var(--accent-blue); }
.kpi-sub {
  font-size: 11px;
  color: var(--text-muted);
  margin-top: 6px;
  font-family: var(--font-mono);
}
.trend-sparkline {
  position: absolute;
  right: 12px; bottom: 8px;
  height: 28px; width: 80px;
  opacity: 0.35;
}
.kpi-card.primary .trend-sparkline { width: 140px; height: 36px; opacity: 0.25; }

/* ── Detail Panels ────────────────────── */
.detail-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-bottom: 20px;
}
.panel {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  backdrop-filter: blur(10px);
  overflow: hidden;
}
.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 18px;
  border-bottom: 1px solid var(--border);
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary);
  text-transform: uppercase;
  letter-spacing: 0.6px;
}
.panel-body { padding: 14px 18px; max-height: 320px; overflow-y: auto; }
.full-panel { grid-column: 1 / -1; }

/* ── Operator Weights ─────────────────── */
.op-row {
  display: flex; align-items: center; gap: 12px;
  margin-bottom: 10px; padding: 6px 0;
}
.op-name {
  font-family: var(--font-mono);
  font-size: 12px; font-weight: 600;
  width: 76px; flex-shrink: 0;
  color: var(--text-secondary);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}
.op-track {
  flex: 1; height: 8px;
  background: rgba(255,255,255,0.06);
  border-radius: 4px; overflow: hidden;
  position: relative;
}
.op-fill {
  height: 100%; border-radius: 4px;
  transition: width 600ms ease, background 600ms ease;
  background: linear-gradient(90deg, #3d4f5f, #3fb950);
}
.op-val {
  font-family: var(--font-mono);
  font-size: 12px; width: 40px;
  text-align: right;
  color: var(--text-muted);
  flex-shrink: 0;
}

/* ── Rule Table ────────────────────────── */
.rule-table { width: 100%; border-collapse: collapse; font-family: var(--font-mono); font-size: 12px; }
.rule-table th {
  text-align: left;
  padding: 8px 10px;
  color: var(--text-muted);
  font-weight: 600;
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  border-bottom: 1px solid var(--border);
}
.rule-table td {
  padding: 6px 10px;
  color: var(--text-secondary);
  border-bottom: 1px solid rgba(255,255,255,0.03);
  max-width: 280px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.rule-table tr:hover td { background: rgba(255,255,255,0.02); }
.rule-meta-level {
  display: inline-block;
  padding: 1px 6px;
  border-radius: 4px;
  font-size: 10px;
  font-weight: 700;
}
.rule-meta-level.l0 { background: rgba(88,166,255,0.15); color: var(--accent-blue); }
.rule-meta-level.l1 { background: rgba(163,113,247,0.15); color: var(--accent-purple); }
.rule-meta-level.l2 { background: rgba(210,153,34,0.15); color: var(--accent-yellow); }

.rule-confidence {
  display: inline-block;
  padding: 1px 6px;
  border-radius: 4px;
  font-size: 10px;
  font-weight: 600;
}
.rule-confidence.high { background: rgba(63,185,80,0.15); color: var(--accent-green); }
.rule-confidence.mid { background: rgba(210,153,34,0.15); color: var(--accent-yellow); }
.rule-confidence.low { background: rgba(248,81,73,0.15); color: var(--accent-red); }

/* ── Timeline ─────────────────────────── */
.timeline-entry {
  display: flex; gap: 12px;
  padding: 8px 0;
  border-bottom: 1px solid rgba(255,255,255,0.04);
  transition: background var(--transition);
}
.timeline-entry:hover { background: rgba(255,255,255,0.02); }
.timeline-entry:last-child { border-bottom: none; }
.timeline-time {
  font-family: var(--font-mono); font-size: 11px;
  color: var(--text-muted); width: 52px;
  flex-shrink: 0; padding-top: 1px;
}
.timeline-dot {
  width: 8px; height: 8px;
  border-radius: 50%; margin-top: 5px;
  flex-shrink: 0;
  background: var(--accent-blue);
  box-shadow: 0 0 6px var(--accent-blue);
}
.timeline-content { flex: 1; min-width: 0; }
.timeline-rule-type {
  font-size: 11px; font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  color: var(--accent-blue);
  margin-bottom: 2px;
}
.timeline-rule-desc {
  font-size: 12px; color: var(--text-secondary);
  white-space: nowrap; overflow: hidden;
  text-overflow: ellipsis;
}
.timeline-meta {
  font-family: var(--font-mono); font-size: 10px;
  color: var(--text-muted); margin-top: 2px;
}

/* ── Log Stream ───────────────────────── */
.log-entry {
  font-family: var(--font-mono); font-size: 11px;
  padding: 4px 0; color: var(--text-secondary);
  border-bottom: 1px solid rgba(255,255,255,0.03);
  display: flex; gap: 10px;
}
.log-entry:last-child { border-bottom: none; }
.log-ts { color: var(--text-muted); flex-shrink: 0; }
.log-op { font-weight: 600; width: 64px; flex-shrink: 0; }
.log-op.accepted { color: var(--accent-green); }
.log-op.rejected { color: var(--accent-red); }
.log-delta { flex-shrink: 0; }
.log-delta.pos { color: var(--accent-green); }
.log-delta.neg { color: var(--accent-red); }

/* ── Footer ───────────────────────────── */
.footer {
  text-align: center; padding: 16px;
  font-size: 11px; color: var(--text-muted);
  font-family: var(--font-mono);
}

@media (max-width: 1024px) {
  .kpi-grid { grid-template-columns: 1.2fr repeat(2, 1fr); }
  .detail-grid { grid-template-columns: 1fr; }
}
@media (max-width: 640px) {
  .kpi-grid { grid-template-columns: 1fr; }
  .status-bar { flex-direction: column; gap: 10px; align-items: flex-start; }
  .status-right { flex-wrap: wrap; }
}
</style>
</head>
<body>

<div class="app-container">

  <!-- ═══ Tab bar ═══ -->
  <div class="tab-bar">
    <button class="tab-btn active" onclick="switchTab('dashboard')">仪表盘</button>
    <button class="tab-btn" onclick="switchTab('rules')">规则库</button>
    <button class="tab-btn" onclick="switchTab('logs')">日志</button>
  </div>

  <!-- ═══ Status Bar ═══ -->
  <div class="status-bar">
    <div class="status-left">
      <div class="status-title">Rule_Endogeny</div>
      <div class="status-indicator">
        <div id="statusDot" class="status-dot connecting"></div>
        <span id="statusText">连接中...</span>
      </div>
      <div id="modeBadge" class="status-mode">Auto</div>
    </div>
    <div class="status-right">
      <span>Ticks: <strong id="sbTicks">--</strong></span>
      <span>Uptime: <strong id="sbUptime">--</strong></span>
      <span>Phase: <strong id="sbPhase">--</strong></span>
    </div>
  </div>

  <!-- ═══════════ TAB: Dashboard ═══════════ -->
  <div id="tab-dashboard" class="tab-panel active">

    <!-- KPI Cards -->
    <div class="kpi-section">
      <div class="kpi-grid">
        <div class="kpi-card primary" id="kpiLtotal">
          <div class="kpi-label">L_total</div>
          <div class="kpi-value" id="valLtotal">--</div>
          <div class="kpi-sub" id="subLtotal">结构 / 熵</div>
          <canvas class="trend-sparkline" id="sparkLtotal"></canvas>
        </div>
        <div class="kpi-card" id="kpiCompression">
          <div class="kpi-label">总压缩</div>
          <div class="kpi-value" id="valCompression">--</div>
          <div class="kpi-sub" id="subCompression"></div>
        </div>
        <div class="kpi-card" id="kpiRules">
          <div class="kpi-label">规则数</div>
          <div class="kpi-value" id="valRules">--</div>
          <div class="kpi-sub" id="subRules"></div>
        </div>
        <div class="kpi-card" id="kpiNodes">
          <div class="kpi-label">节点数</div>
          <div class="kpi-value" id="valNodes">--</div>
          <div class="kpi-sub" id="subNodes"></div>
        </div>
        <div class="kpi-card" id="kpiRelations">
          <div class="kpi-label">关系数</div>
          <div class="kpi-value" id="valRelations">--</div>
          <div class="kpi-sub" id="subRelations"></div>
        </div>
      </div>
    </div>

    <!-- Detail Panels -->
    <div class="detail-grid">
      <div class="panel">
        <div class="panel-header">算子权重</div>
        <div class="panel-body" id="opWeightsBody">
          <div style="color:var(--text-muted);text-align:center;padding:20px;">等待数据...</div>
        </div>
      </div>
      <div class="panel">
        <div class="panel-header">规则涌现时间线</div>
        <div class="panel-body" id="timelineBody">
          <div style="color:var(--text-muted);text-align:center;padding:20px;">等待数据...</div>
        </div>
      </div>
      <div class="panel full-panel">
        <div class="panel-header">
          <span>操作日志流</span>
          <span style="font-weight:400;text-transform:none;color:var(--text-muted);" id="logCount">0 条记录</span>
        </div>
        <div class="panel-body" id="logStreamBody" style="max-height:220px;">
          <div style="color:var(--text-muted);text-align:center;padding:20px;">等待数据...</div>
        </div>
      </div>
    </div>
  </div>

  <!-- ═══════════ TAB: Rules ═══════════ -->
  <div id="tab-rules" class="tab-panel">
    <div class="detail-grid">
      <div class="panel full-panel">
        <div class="panel-header">
          <span>规则列表</span>
          <span style="font-weight:400;text-transform:none;color:var(--text-muted);" id="ruleCountHeader">0 条规则</span>
        </div>
        <div class="panel-body" style="max-height:520px;" id="ruleTableBody">
          <div style="color:var(--text-muted);text-align:center;padding:20px;">等待数据...</div>
        </div>
      </div>
    </div>
  </div>

  <!-- ═══════════ TAB: Logs ═══════════ -->
  <div id="tab-logs" class="tab-panel">
    <div class="detail-grid">
      <div class="panel full-panel">
        <div class="panel-header">
          <span>完整操作日志</span>
          <span style="font-weight:400;text-transform:none;color:var(--text-muted);" id="fullLogCount">0 条记录</span>
        </div>
        <div class="panel-body" style="max-height:560px;" id="fullLogBody">
          <div style="color:var(--text-muted);text-align:center;padding:20px;">等待数据...</div>
        </div>
      </div>
    </div>
  </div>

  <!-- ═══ Footer ═══ -->
  <div class="footer">
    Rule_Endogeny v2 &middot; Non-equilibrium Steady-State Rule Endogenous System
  </div>
</div>

<script>
(function() {
  const POLL_INTERVAL = 1500;
  const MAX_LOG_ENTRIES = 80;
  const MAX_TIMELINE_ENTRIES = 30;
  const SPARKLINE_MAX = 100;

  let lTotalHistory = [];
  let prevStats = null;

  const $ = id => document.getElementById(id);

  function fmtNum(n, decimals = 2) {
    if (n == null || isNaN(n)) return '--';
    return Number(n).toFixed(decimals);
  }
  function fmtUptime(seconds) {
    if (!seconds || seconds < 0) return '--';
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    const s = Math.floor(seconds % 60);
    if (h > 0) return `${h}h ${m}m ${s}s`;
    if (m > 0) return `${m}m ${s}s`;
    return `${s}s`;
  }
  function fmtTime(ts) {
    if (!ts) return '--';
    const d = new Date(ts * 1000);
    return ('0'+d.getHours()).slice(-2)+':'+('0'+d.getMinutes()).slice(-2)+':'+('0'+d.getSeconds()).slice(-2);
  }

  function updateValue(elId, newVal, animate = true) {
    const el = $(elId);
    if (!el) return;
    const oldVal = el.textContent;
    if (oldVal === String(newVal)) return;
    if (animate) el.classList.add('updating');
    el.textContent = newVal;
    if (animate) setTimeout(() => el.classList.remove('updating'), 180);
  }

  function drawSparkline(canvasId, data, color) {
    const canvas = $(canvasId);
    if (!canvas || !data || data.length < 2) return;
    const ctx = canvas.getContext('2d');
    const W = canvas.width = canvas.offsetWidth * devicePixelRatio;
    const H = canvas.height = canvas.offsetHeight * devicePixelRatio;
    ctx.scale(devicePixelRatio, devicePixelRatio);
    const w = canvas.offsetWidth;
    const h = canvas.offsetHeight;
    ctx.clearRect(0, 0, w, h);

    const minV = Math.min(...data);
    const maxV = Math.max(...data);
    const range = maxV - minV || 1;

    const pts = data.map((v, i) => ({
      x: (i / (data.length - 1)) * w,
      y: h - ((v - minV) / range) * h * 0.8 - h * 0.1
    }));

    const grad = ctx.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, color.replace(')', ',0.15)').replace('rgb', 'rgba'));
    grad.addColorStop(1, color.replace(')', ',0)').replace('rgb', 'rgba'));
    ctx.beginPath();
    ctx.moveTo(pts[0].x, h);
    pts.forEach(p => ctx.lineTo(p.x, p.y));
    ctx.lineTo(pts[pts.length-1].x, h);
    ctx.closePath();
    ctx.fillStyle = grad;
    ctx.fill();

    ctx.beginPath();
    ctx.moveTo(pts[0].x, pts[0].y);
    pts.forEach(p => ctx.lineTo(p.x, p.y));
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.5;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.stroke();
  }

  function triggerGlow(type) {
    const card = type === 'rules' ? $('kpiRules') : null;
    if (!card) return;
    card.classList.remove('glow-active');
    void card.offsetWidth;
    card.classList.add('glow-active');
    setTimeout(() => card.classList.remove('glow-active'), 1600);
  }

  function renderOpWeights(weights) {
    const container = $('opWeightsBody');
    if (!weights || Object.keys(weights).length === 0) {
      container.innerHTML = '<div style="color:var(--text-muted);text-align:center;padding:20px;">暂无权重数据</div>';
      return;
    }
    const sorted = Object.entries(weights).sort((a, b) => b[1] - a[1]);
    const maxW = Math.max(...sorted.map(s => s[1]), 0.001);
    container.innerHTML = sorted.map(([name, val]) => `
      <div class="op-row">
        <div class="op-name">${name}</div>
        <div class="op-track">
          <div class="op-fill" style="width:${(val/maxW*100)}%;background:linear-gradient(90deg,#3d4f5f,${val>0.3?'#3fb950':val>0.15?'#d29922':'#6e7681'})"></div>
        </div>
        <div class="op-val">${fmtNum(val, 3)}</div>
      </div>
    `).join('');
  }

  function renderTimeline(rules) {
    const container = $('timelineBody');
    if (!rules || rules.length === 0) {
      container.innerHTML = '<div style="color:var(--text-muted);text-align:center;padding:20px;">暂无规则涌现</div>';
      return;
    }
    const typeColors = {
      'INDUCE': '#58a6ff', 'RESOLVE': '#3fb950', 'COMPOSE': '#d29922',
      'DISSOLVE': '#f85149', 'META': '#a371f7', 'induce': '#58a6ff',
      'dissolve': '#f85149', 'compose': '#d29922', 'resolve': '#3fb950'
    };
    container.innerHTML = rules.slice(0, MAX_TIMELINE_ENTRIES).map(r => {
      const color = typeColors[r.type] || '#58a6ff';
      return `<div class="timeline-entry">
        <div class="timeline-time">${fmtTime(r.timestamp)}</div>
        <div class="timeline-dot" style="background:${color};box-shadow:0 0 6px ${color}"></div>
        <div class="timeline-content">
          <div class="timeline-rule-type" style="color:${color}">${r.type}</div>
          <div class="timeline-rule-desc" title="${(r.description||'').replace(/"/g,'&quot;')}">${r.description||'--'}</div>
          <div class="timeline-meta">conf=${fmtNum(r.confidence)} | benefit=${fmtNum(r.compression_benefit)} | L${r.meta_level||0}</div>
        </div>
      </div>`;
    }).join('');
  }

  function renderRuleTable(rules) {
    const container = $('ruleTableBody');
    $( 'ruleCountHeader').textContent = (rules ? rules.length : 0) + ' 条规则';
    if (!rules || rules.length === 0) {
      container.innerHTML = '<div style="color:var(--text-muted);text-align:center;padding:20px;">暂无规则</div>';
      return;
    }
    const levelCls = (l) => l === 1 ? 'l1' : l >= 2 ? 'l2' : 'l0';
    const confCls = (c) => c >= 0.7 ? 'high' : c >= 0.4 ? 'mid' : 'low';
    container.innerHTML = '<table class="rule-table"><thead><tr><th>类型</th><th>描述</th><th>置信度</th><th>元层级</th><th>符号数</th><th>压缩收益</th></tr></thead><tbody>' +
      rules.map(r => `<tr>
        <td>${r.type||'--'}</td>
        <td title="${(r.description||'').replace(/"/g,'&quot;')}">${r.description||'--'}</td>
        <td><span class="rule-confidence ${confCls(r.confidence||0)}">${fmtNum(r.confidence)}</span></td>
        <td><span class="rule-meta-level ${levelCls(r.meta_level||0)}">L${r.meta_level||0}</span></td>
        <td>${r.symbol_count||r.n_symbols||'--'}</td>
        <td>${fmtNum(r.compression_benefit||r.benefit||0)}</td>
      </tr>`).join('') + '</tbody></table>';
  }

  function renderLogs(traces, containerId, countId, maxEntries) {
    const container = $(containerId);
    const countEl = $(countId);
    if (countEl) countEl.textContent = (traces ? traces.length : 0) + ' 条记录';
    if (!traces || traces.length === 0) {
      container.innerHTML = '<div style="color:var(--text-muted);text-align:center;padding:20px;">暂无日志</div>';
      return;
    }
    container.innerHTML = traces.slice(0, maxEntries || MAX_LOG_ENTRIES).map(t => {
      const deltaClass = t.delta_l > 0 ? 'pos' : t.delta_l < 0 ? 'neg' : '';
      const opClass = t.accepted ? 'accepted' : 'rejected';
      return `<div class="log-entry">
        <span class="log-ts">${fmtTime(t.timestamp)}</span>
        <span class="log-op ${opClass}">${t.operator||'--'}</span>
        <span class="log-delta ${deltaClass}">\u0394L=${t.delta_l!=null?fmtNum(t.delta_l,4):'--'}</span>
        <span>${t.symbols?t.symbols.slice(0,3).join(', '):''}${(t.symbols&&t.symbols.length>3)?'...':''}</span>
      </div>`;
    }).join('');
    container.scrollTop = container.scrollHeight;
  }

  async function poll() {
    try {
      const [statsRes, rulesRes] = await Promise.all([
        fetch('/api/stats'), fetch('/api/rules')
      ]);
      const stats = await statsRes.json();
      const rulesData = await rulesRes.json();

      const dot = $('statusDot');
      const txt = $('statusText');
      dot.className = 'status-dot running';
      txt.textContent = '运行中';

      $('sbTicks').textContent = stats.tick ?? '--';
      $('sbUptime').textContent = fmtUptime(stats.uptime);
      $('sbPhase').textContent = stats.phase || (stats.autonomous ? '自主' : '手动');

      $('modeBadge').textContent = stats.autonomous ? 'Auto' : 'Manual';

      updateValue('valLtotal', fmtNum(stats.l_total));
      $('subLtotal').textContent = `结构 ${fmtNum(stats.l_structure)} / 熵 ${fmtNum(stats.l_entropy)}`;

      if (stats.l_total != null) {
        lTotalHistory.push(stats.l_total);
        if (lTotalHistory.length > SPARKLINE_MAX) lTotalHistory.shift();
        drawSparkline('sparkLtotal', lTotalHistory, 'rgb(88,166,255)');
      }

      updateValue('valCompression', fmtNum(stats.total_compression));
      updateValue('valRules', String(stats.rule_count ?? stats.rules ?? '--'));
      updateValue('valNodes', String(stats.node_count ?? stats.nodes ?? '--'));
      updateValue('valRelations', String(stats.relation_count ?? stats.relations ?? '--'));

      $('subCompression').textContent = `收益/损失`;
      $('subRules').textContent = `置信度均值: ${fmtNum(stats.avg_confidence)}`;
      $('subNodes').textContent = `最大: ${stats.max_nodes ?? '--'}`;
      $('subRelations').textContent = `密度: ${fmtNum(stats.relation_density)}`;

      renderOpWeights(stats.operator_weights || {});

      if (prevStats) {
        const prevCnt = prevStats.rule_count ?? prevStats.rules ?? 0;
        const currCnt = stats.rule_count ?? stats.rules ?? 0;
        if (currCnt > prevCnt) triggerGlow('rules');
      }

      const rules = rulesData.rules || [];
      renderTimeline(rules);
      renderRuleTable(rules);

      const traces = rulesData.traces || stats.traces || [];
      renderLogs(traces, 'logStreamBody', 'logCount', MAX_LOG_ENTRIES);
      renderLogs(traces, 'fullLogBody', 'fullLogCount', 200);

      prevStats = stats;
    } catch (err) {
      console.warn('Poll error:', err);
      $('statusDot').className = 'status-dot stopped';
      $('statusText').textContent = '连接断开';
    }
  }

  window.switchTab = function(name) {
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    $('tab-' + name).classList.add('active');
    const idx = ['dashboard','rules','logs'].indexOf(name);
    if (idx >= 0) document.querySelectorAll('.tab-btn')[idx].classList.add('active');
  };

  poll();
  setInterval(poll, POLL_INTERVAL);
})();
</script>
</body>
</html>"""


# ══════════════════════════════════════════════════
#  FastAPI App Factory
# ══════════════════════════════════════════════════

def create_app(orchestrator=None):
    """Create the FastAPI application with optional orchestrator."""
    if not _HAS_FASTAPI:
        raise RuntimeError("FastAPI is required. Install it with: pip install fastapi uvicorn")

    app = FastAPI(
        title="Rule_Endogeny Lab",
        description="Real-time monitoring dashboard",
        version="2.0.0",
    )
    app.state.orchestrator = orchestrator

    @app.get("/", response_class=HTMLResponse)
    async def dashboard():
        return DASHBOARD_HTML

    @app.get("/api/stats")
    async def api_stats():
        orch = app.state.orchestrator
        if orch is None:
            return _demo_stats()

        try:
            state = orch.get_state()
            full_stats = orch.stats() if hasattr(orch, 'stats') else {}

            result = {
                "tick": state.get("tick", 0),
                "l_total": state.get("l_total", 0),
                "l_structure": state.get("l_structure", 0),
                "l_entropy": state.get("l_entropy", 0),
                "node_count": state.get("node_count", 0),
                "relation_count": state.get("relation_count", 0),
                "rule_count": state.get("rule_count", 0),
                "total_compression": state.get("total_compression", 0),
                "operator_weights": state.get("operator_weights", {}),
                "uptime": state.get("uptime", 0),
                "autonomous": full_stats.get("autonomous", True) if full_stats else True,
                "phase": full_stats.get("phase", ""),
                "items_processed": full_stats.get("items_processed", 0) if full_stats else 0,
                "items_accepted": full_stats.get("items_accepted", 0) if full_stats else 0,
                "max_nodes": full_stats.get("max_nodes", 0) if full_stats else 0,
                "relation_density": 0,
                "avg_confidence": 0,
            }

            recent_rules = state.get("recent_rules", [])
            if recent_rules:
                result["avg_confidence"] = sum(
                    r.get("confidence", 0) for r in recent_rules
                ) / len(recent_rules)

            nc = result["node_count"]
            rc = result["relation_count"]
            if nc > 1:
                max_rels = nc * (nc - 1)
                result["relation_density"] = rc / max_rels if max_rels > 0 else 0

            for key in ["surprise_regions", "top_surprise", "meta_rules"]:
                if key in state:
                    result[key] = state[key]

            return result
        except Exception as e:
            return {"error": str(e), "_demo": True, **_demo_stats()}

    @app.get("/api/rules")
    async def api_rules():
        orch = app.state.orchestrator
        if orch is None:
            return {"rules": [], "traces": [], "_demo": True}

        try:
            if hasattr(orch, 'get_model_rules'):
                rules = orch.get_model_rules(limit=30)
            elif hasattr(orch, 'get_rules'):
                rules = orch.get_rules(limit=30)
            else:
                rules = []

            traces = []
            if hasattr(orch, 'get_audit_log'):
                traces = orch.get_audit_log(n=50)
            elif hasattr(orch, 'core') and hasattr(orch.core, 'get_operator_traces'):
                traces = orch.core.get_operator_traces(limit=50)

            return {"rules": rules, "traces": traces}
        except Exception as e:
            return {"error": str(e), "rules": [], "traces": []}

    return app


# ══════════════════════════════════════════════════
#  Demo / fallback data
# ══════════════════════════════════════════════════

def _demo_stats():
    """Return mock stats when no orchestrator is connected."""
    import random
    return {
        "tick": random.randint(100, 999),
        "l_total": round(random.uniform(40, 80), 2),
        "l_structure": round(random.uniform(25, 50), 2),
        "l_entropy": round(random.uniform(15, 35), 2),
        "node_count": random.randint(50, 300),
        "relation_count": random.randint(120, 800),
        "rule_count": random.randint(8, 40),
        "total_compression": round(random.uniform(5, 25), 2),
        "operator_weights": {
            "INDUCE": round(random.uniform(0.2, 0.5), 3),
            "COMPOSE": round(random.uniform(0.15, 0.4), 3),
            "RESOLVE": round(random.uniform(0.1, 0.35), 3),
            "DISSOLVE": round(random.uniform(0.05, 0.25), 3),
        },
        "uptime": random.randint(60, 7200),
        "autonomous": True,
        "phase": "exploration",
        "items_processed": random.randint(20, 200),
        "items_accepted": random.randint(15, 180),
        "max_nodes": 10000,
        "relation_density": round(random.uniform(0.01, 0.08), 4),
        "avg_confidence": round(random.uniform(0.3, 0.9), 2),
        "surprise_regions": random.randint(0, 8),
        "top_surprise": round(random.uniform(1.2, 3.5), 2),
        "_demo": True,
    }


# ══════════════════════════════════════════════════
#  Launchers
# ══════════════════════════════════════════════════

def run_web_dashboard(orchestrator=None, host="127.0.0.1", port=8080):
    """Launch the web dashboard server."""
    if not _HAS_FASTAPI:
        print("[ERROR] FastAPI not installed. Run: pip install fastapi uvicorn")
        return

    app = create_app(orchestrator=orchestrator)

    print("=" * 56)
    print("  Rule_Endogeny Lab · Web Dashboard")
    print("=" * 56)
    print(f"  URL       : http://{host}:{port}")
    print(f"  Orchestrator: {'connected' if orchestrator else 'demo mode'}")
    print(f"  APIs      : /api/stats, /api/rules")
    print("=" * 56)
    print("\n  Press Ctrl+C to stop.\n")

    uvicorn.run(app, host=host, port=port, log_level="info")


def run_desktop_dashboard(orchestrator=None):
    """Launch dashboard in a native desktop window using pywebview."""
    if not _HAS_FASTAPI:
        print("[ERROR] FastAPI not installed. Run: pip install fastapi uvicorn")
        return
    if not _HAS_WEBVIEW:
        print("[ERROR] pywebview not installed. Run: pip install pywebview")
        return

    import socket

    def _find_free_port():
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(('127.0.0.1', 0))
            return s.getsockname()[1]

    actual_port = _find_free_port()
    app = create_app(orchestrator=orchestrator)

    def _run_server():
        uvicorn.run(app, host="127.0.0.1", port=actual_port, log_level="warning")

    t = threading.Thread(target=_run_server, daemon=True)
    t.start()
    time.sleep(0.5)

    webview.create_window(
        "Rule_Endogeny · Lab",
        f"http://127.0.0.1:{actual_port}",
        width=1200,
        height=800,
        min_size=(900, 600),
        text_select=True,
    )
    webview.start(debug=False)


def main():
    """Lab entry point — pywebview desktop (default) or web mode."""
    parser = argparse.ArgumentParser(description="Rule_Endogeny Lab")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (web mode only)")
    parser.add_argument("--port", type=int, default=8080, help="Port number")
    parser.add_argument("--demo", action="store_true", help="Run without orchestrator (mock data)")
    parser.add_argument("--web", action="store_true", help="Launch in browser instead of desktop window")
    args = parser.parse_args()

    orch = None
    if not args.demo:
        try:
            from core.orchestrator import RuleEndogenyOrchestrator
            orch = RuleEndogenyOrchestrator(
                data_dir=str(PROJECT_ROOT / "data"),
                config={"autonomous": True},
            )
            orch.start()
            print("[OK] Orchestrator started.")
        except Exception as e:
            print(f"[WARN] Could not start orchestrator: {e}")
            print("[INFO] Falling back to demo mode.")

    try:
        if args.web:
            run_web_dashboard(orchestrator=orch, host=args.host, port=args.port)
        else:
            run_desktop_dashboard(orchestrator=orch)
    finally:
        if orch:
            try:
                orch.stop()
                orch.save_state()
            except Exception:
                pass


if __name__ == "__main__":
    main()
