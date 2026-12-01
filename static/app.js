/**
 * EduFuzzy Studio — Multi-Studi Kasus & Interactive Custom Builder
 * Seluruh kalkulasi Fuzzy Mamdani dijalankan oleh backend Python (/api/evaluate).
 */

const state = {
  cases: [],
  activeCase: null,
  values: {},
  showAllRules: false,
  lastResult: null,
  samplesByCase: {},
  evaluateTimer: null,
  builderVars: [
    { label: 'Kualitas Layanan', unit: 'poin', min: 0, max: 100, direction: 'positive', set_labels: 'Buruk, Cukup, Prima' },
    { label: 'Kecepatan Respon', unit: 'menit', min: 1, max: 60, direction: 'inverse', set_labels: 'Cepat, Sedang, Lambat' },
  ],
  builderPreviewRules: [],
  builderOutputSets: [],
};

const SVG_NS = 'http://www.w3.org/2000/svg';
const GAUGE_ARC_LEN = 276.46;

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function createSvgEl(tag, attrs = {}) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    el.setAttribute(k, String(v));
  }
  return el;
}

function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function evalSetLocal(x, setDef) {
  const pts = setDef.points;
  if (setDef.type === 'triangular') {
    const [a, b, c] = pts;
    if (x <= a || x >= c) return 0;
    if (x === b) return 1;
    return x < b ? (x - a) / (b - a) : (c - x) / (c - b);
  }
  const [a, b, c, d] = pts;
  if (x < a || x > d) return 0;
  if (x >= b && x <= c) return 1;
  if (x >= a && x < b) return b === a ? 1 : (x - a) / (b - a);
  if (x > c && x <= d) return d === c ? 1 : (d - x) / (d - c);
  return 0;
}

function setPolygonPoints(setDef, min, max, mapX, mapY) {
  if (setDef.type === 'triangular') {
    const [a, b, c] = setDef.points;
    return [
      [Math.max(min, a), 0],
      [b, 1],
      [Math.min(max, c), 0],
    ]
      .map(([x, y]) => `${mapX(x).toFixed(1)},${mapY(y).toFixed(1)}`)
      .join(' ');
  }
  const [a, b, c, d] = setDef.points;
  return [
    [Math.max(min, a), 0],
    [b, 1],
    [c, 1],
    [Math.min(max, d), 0],
  ]
    .map(([x, y]) => `${mapX(x).toFixed(1)},${mapY(y).toFixed(1)}`)
    .join(' ');
}

/* ============================================================================
 * CASE SELECTOR & THEME
 * ========================================================================== */

function renderCaseCards() {
  const row = document.getElementById('case-cards-row');
  row.innerHTML = '';

  state.cases.forEach((c) => {
    const isActive = state.activeCase && state.activeCase.id === c.id;
    const card = document.createElement('div');
    card.className = `case-card ${isActive ? 'active' : ''}`;
    card.tabIndex = 0;
    card.setAttribute('role', 'button');
    card.innerHTML = `
      <div class="case-card-top">
        <span class="case-icon">${escapeHtml(c.icon || '📊')}</span>
        <span class="case-cat-badge">${escapeHtml(c.category || 'Fuzzy')}</span>
      </div>
      <div class="case-title">${escapeHtml(c.name)}</div>
      <div class="case-meta-line">
        <span>${c.inputs.length} Input · ${c.rules.length} Aturan</span>
        ${c.is_custom ? `<button type="button" class="case-delete-btn" data-del-id="${escapeHtml(c.id)}">Hapus</button>` : ''}
      </div>
    `;

    card.addEventListener('click', (e) => {
      if (e.target.closest('.case-delete-btn')) return;
      selectCase(c.id);
    });
    card.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        selectCase(c.id);
      }
    });

    const delBtn = card.querySelector('.case-delete-btn');
    if (delBtn) {
      delBtn.addEventListener('click', async (e) => {
        e.stopPropagation();
        await deleteCustomCase(c.id);
      });
    }

    row.appendChild(card);
  });

  if (state.activeCase) {
    document.getElementById('active-case-meta').textContent =
      `Aktif: ${state.activeCase.name} (${state.activeCase.inputs.length} input, ${state.activeCase.rules.length} aturan)`;
  }
}

async function deleteCustomCase(caseId) {
  const resp = await fetch(`/api/cases/${encodeURIComponent(caseId)}`, { method: 'DELETE' });
  if (!resp.ok) return;
  const data = await resp.json();
  state.cases = data.cases;
  const nextId = state.activeCase?.id === caseId ? state.cases[0]?.id : state.activeCase?.id;
  if (nextId) selectCase(nextId);
  else renderCaseCards();
}

function selectCase(caseId) {
  const found = state.cases.find((c) => c.id === caseId) || state.cases[0];
  if (!found) return;
  state.activeCase = found;

  // Set default values
  state.values = {};
  found.inputs.forEach((inp) => {
    state.values[inp.id] = inp.default;
  });

  document.getElementById('active-case-desc').textContent = found.description || '';
  document.getElementById('entity-name-label').textContent = `Nama ${found.entity_label || 'Sampel'}`;
  document.getElementById('entity-name').value = `${found.entity_label || 'Sampel'} 1`;
  document.getElementById('output-var-title').textContent = found.output.label;
  document.getElementById('score-unit').textContent = found.output.unit || '';
  document.getElementById('pipe-inputs-count').textContent = `${found.inputs.length} Variabel`;

  renderCaseCards();
  buildPresetButtons();
  buildInputControls();
  buildFuzzificationSkeleton();
  evaluateNow();
  seedCaseSamplesIfEmpty(found);
}

/* ============================================================================
 * INPUTS & PRESETS
 * ========================================================================== */

function buildPresetButtons() {
  const container = document.getElementById('preset-buttons');
  container.innerHTML = '';
  (state.activeCase.presets || []).forEach((preset) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'preset-btn';
    btn.textContent = preset.name;
    btn.addEventListener('click', () => {
      applyInputValues(preset.values, preset.name);
    });
    container.appendChild(btn);
  });
}

function buildInputControls() {
  const container = document.getElementById('input-controls');
  container.innerHTML = '';

  state.activeCase.inputs.forEach((varDef) => {
    const decimals = varDef.decimals ?? 0;
    const wrap = document.createElement('div');
    wrap.className = 'slider-item';
    wrap.innerHTML = `
      <div class="slider-top">
        <span class="slider-title">${escapeHtml(varDef.label)}</span>
        <div class="slider-input-wrap">
          <input
            type="number"
            class="num-input"
            id="num-${varDef.id}"
            min="${varDef.min}"
            max="${varDef.max}"
            step="${varDef.step}"
            value="${Number(state.values[varDef.id]).toFixed(decimals)}"
          />
          <span class="unit-label">${escapeHtml(varDef.unit || '')}</span>
        </div>
      </div>
      <input
        type="range"
        id="range-${varDef.id}"
        min="${varDef.min}"
        max="${varDef.max}"
        step="${varDef.step}"
        value="${state.values[varDef.id]}"
      />
      <div class="slider-bounds">
        <span>${varDef.min} ${escapeHtml(varDef.unit || '')}</span>
        <span>${varDef.max} ${escapeHtml(varDef.unit || '')}</span>
      </div>
    `;
    container.appendChild(wrap);

    const rangeEl = wrap.querySelector(`#range-${varDef.id}`);
    const numEl = wrap.querySelector(`#num-${varDef.id}`);

    rangeEl.addEventListener('input', () => {
      const val = parseFloat(rangeEl.value);
      state.values[varDef.id] = val;
      numEl.value = val.toFixed(decimals);
      scheduleEvaluation();
    });

    numEl.addEventListener('change', () => {
      let val = parseFloat(numEl.value);
      if (Number.isNaN(val)) val = varDef.min;
      val = Math.min(varDef.max, Math.max(varDef.min, val));
      state.values[varDef.id] = val;
      numEl.value = val.toFixed(decimals);
      rangeEl.value = String(val);
      scheduleEvaluation();
    });
  });
}

function applyInputValues(valuesMap, label = null) {
  state.activeCase.inputs.forEach((varDef) => {
    if (valuesMap[varDef.id] !== undefined) {
      const val = Number(valuesMap[varDef.id]);
      state.values[varDef.id] = val;
      const rangeEl = document.getElementById(`range-${varDef.id}`);
      const numEl = document.getElementById(`num-${varDef.id}`);
      if (rangeEl) rangeEl.value = String(val);
      if (numEl) numEl.value = val.toFixed(varDef.decimals ?? 0);
    }
  });
  if (label) {
    document.getElementById('entity-name').value = label;
  }
  evaluateNow();
}

/* ============================================================================
 * SVG VISUALIZATIONS (GAUGE, INPUT CURVES, OUTPUT AGGREGATION)
 * ========================================================================== */

function buildFuzzificationSkeleton() {
  const grid = document.getElementById('fuzzification-grid');
  grid.innerHTML = '';
  state.activeCase.inputs.forEach((varDef) => {
    const card = document.createElement('div');
    card.className = 'mini-chart-card';
    card.innerHTML = `
      <div class="mini-chart-head">
        <h3>${escapeHtml(varDef.label)}</h3>
        <span id="crisp-${varDef.id}" class="crisp-pill">0</span>
      </div>
      <svg id="chart-${varDef.id}" class="fuzzy-svg" viewBox="0 0 420 165" role="img" aria-label="Grafik ${escapeHtml(varDef.label)}"></svg>
      <div id="legend-${varDef.id}" class="legend-row"></div>
    `;
    grid.appendChild(card);
  });
}

function renderInputChart(svgEl, varDef, crispValue, memberships) {
  svgEl.innerHTML = '';
  const width = 420;
  const height = 165;
  const pad = { top: 16, right: 16, bottom: 28, left: 34 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const gridStroke = cssVar('--grid-line') || '#334155';
  const textFill = cssVar('--text-muted') || '#94a3b8';
  const markerStroke = cssVar('--text') || '#f8fafc';

  const mapX = (x) => pad.left + ((x - varDef.min) / (varDef.max - varDef.min)) * plotW;
  const mapY = (y) => pad.top + (1 - y) * plotH;

  [0, 0.5, 1].forEach((yVal) => {
    const y = mapY(yVal);
    svgEl.appendChild(
      createSvgEl('line', {
        x1: pad.left,
        x2: width - pad.right,
        y1: y,
        y2: y,
        stroke: gridStroke,
        'stroke-width': yVal === 0 ? 1.5 : 1,
        'stroke-dasharray': yVal === 0 ? '' : '3 3',
      })
    );
    const label = createSvgEl('text', {
      x: pad.left - 6,
      y: y + 3,
      'text-anchor': 'end',
      fill: textFill,
      'font-size': 10,
      'font-family': 'JetBrains Mono, monospace',
    });
    label.textContent = yVal.toFixed(1);
    svgEl.appendChild(label);
  });

  const ticks = 4;
  for (let i = 0; i <= ticks; i++) {
    const val = varDef.min + ((varDef.max - varDef.min) * i) / ticks;
    const x = mapX(val);
    const t = createSvgEl('text', {
      x,
      y: height - 8,
      'text-anchor': 'middle',
      fill: textFill,
      'font-size': 10,
      'font-family': 'JetBrains Mono, monospace',
    });
    t.textContent = val.toFixed(varDef.decimals ?? 0);
    svgEl.appendChild(t);
  }

  varDef.sets.forEach((setDef) => {
    const pts = setPolygonPoints(setDef, varDef.min, varDef.max, mapX, mapY);
    svgEl.appendChild(
      createSvgEl('polygon', {
        points: pts,
        fill: setDef.color,
        'fill-opacity': 0.16,
        stroke: setDef.color,
        'stroke-width': 2.2,
      })
    );
  });

  const cx = mapX(crispValue);
  svgEl.appendChild(
    createSvgEl('line', {
      x1: cx,
      x2: cx,
      y1: pad.top - 4,
      y2: mapY(0),
      stroke: markerStroke,
      'stroke-width': 1.8,
      'stroke-dasharray': '4 3',
    })
  );

  varDef.sets.forEach((setDef) => {
    const mu = memberships[setDef.id] ?? evalSetLocal(crispValue, setDef);
    if (mu > 0) {
      svgEl.appendChild(
        createSvgEl('circle', {
          cx,
          cy: mapY(mu),
          r: 4.8,
          fill: setDef.color,
          stroke: '#ffffff',
          'stroke-width': 1.6,
        })
      );
    }
  });
}

function renderOutputChart(result) {
  const svgEl = document.getElementById('output-chart');
  const legendEl = document.getElementById('output-legend');
  const hoverReadout = document.getElementById('output-hover-readout');
  const outVar = state.activeCase.output;

  svgEl.innerHTML = '';
  const width = 640;
  const height = 215;
  const pad = { top: 22, right: 20, bottom: 30, left: 38 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const gridStroke = cssVar('--grid-line') || '#334155';
  const textFill = cssVar('--text-muted') || '#94a3b8';
  const markerColor = cssVar('--text') || '#f8fafc';

  const mapX = (z) => pad.left + ((z - outVar.min) / (outVar.max - outVar.min)) * plotW;
  const mapY = (mu) => pad.top + (1 - mu) * plotH;

  const defs = createSvgEl('defs');
  const grad = createSvgEl('linearGradient', {
    id: 'aggGradient',
    x1: '0%',
    y1: '0%',
    x2: '0%',
    y2: '100%',
  });
  grad.appendChild(createSvgEl('stop', { offset: '0%', 'stop-color': result.decision.color, 'stop-opacity': 0.6 }));
  grad.appendChild(createSvgEl('stop', { offset: '100%', 'stop-color': '#3b82f6', 'stop-opacity': 0.12 }));
  defs.appendChild(grad);
  svgEl.appendChild(defs);

  [0, 0.5, 1].forEach((yVal) => {
    const y = mapY(yVal);
    svgEl.appendChild(
      createSvgEl('line', {
        x1: pad.left,
        x2: width - pad.right,
        y1: y,
        y2: y,
        stroke: gridStroke,
        'stroke-width': yVal === 0 ? 1.5 : 1,
        'stroke-dasharray': yVal === 0 ? '' : '3 3',
      })
    );
    const label = createSvgEl('text', {
      x: pad.left - 6,
      y: y + 3,
      'text-anchor': 'end',
      fill: textFill,
      'font-size': 10,
      'font-family': 'JetBrains Mono, monospace',
    });
    label.textContent = yVal.toFixed(1);
    svgEl.appendChild(label);
  });

  for (let i = 0; i <= 5; i++) {
    const zVal = outVar.min + ((outVar.max - outVar.min) * i) / 5;
    const x = mapX(zVal);
    const t = createSvgEl('text', {
      x,
      y: height - 9,
      'text-anchor': 'middle',
      fill: textFill,
      'font-size': 10,
      'font-family': 'JetBrains Mono, monospace',
    });
    t.textContent = zVal.toFixed(0);
    svgEl.appendChild(t);
  }

  outVar.sets.forEach((setDef) => {
    const pts = setPolygonPoints(setDef, outVar.min, outVar.max, mapX, mapY);
    svgEl.appendChild(
      createSvgEl('polygon', {
        points: pts,
        fill: 'none',
        stroke: setDef.color,
        'stroke-width': 1.5,
        'stroke-dasharray': '4 3',
        opacity: 0.72,
      })
    );
  });

  if (result.curve && result.curve.length > 0) {
    const polyPts = [
      `${mapX(outVar.min).toFixed(1)},${mapY(0).toFixed(1)}`,
      ...result.curve.map((pt) => `${mapX(pt.z).toFixed(1)},${mapY(pt.mu).toFixed(1)}`),
      `${mapX(outVar.max).toFixed(1)},${mapY(0).toFixed(1)}`,
    ].join(' ');

    svgEl.appendChild(
      createSvgEl('polygon', {
        points: polyPts,
        fill: 'url(#aggGradient)',
        stroke: result.decision.color,
        'stroke-width': 2.3,
      })
    );
  }

  const cx = mapX(result.centroid);
  svgEl.appendChild(
    createSvgEl('line', {
      x1: cx,
      x2: cx,
      y1: pad.top - 4,
      y2: mapY(0),
      stroke: markerColor,
      'stroke-width': 2.4,
    })
  );

  const badgeX = Math.min(width - 96, Math.max(pad.left, cx - 36));
  svgEl.appendChild(
    createSvgEl('rect', {
      x: badgeX,
      y: 2,
      width: 74,
      height: 18,
      rx: 6,
      fill: result.decision.color,
    })
  );
  const labelTxt = createSvgEl('text', {
    x: badgeX + 37,
    y: 14,
    'text-anchor': 'middle',
    fill: '#ffffff',
    'font-size': 10,
    'font-weight': 700,
    'font-family': 'JetBrains Mono, monospace',
  });
  labelTxt.textContent = `Z*=${result.centroid.toFixed(2)}`;
  svgEl.appendChild(labelTxt);

  // Hover inspection line
  const hoverLine = createSvgEl('line', {
    x1: 0,
    x2: 0,
    y1: pad.top,
    y2: mapY(0),
    stroke: '#94a3b8',
    'stroke-width': 1,
    'stroke-dasharray': '2 2',
    visibility: 'hidden',
  });
  svgEl.appendChild(hoverLine);

  svgEl.onmousemove = (evt) => {
    const rect = svgEl.getBoundingClientRect();
    const relX = ((evt.clientX - rect.left) / rect.width) * width;
    if (relX < pad.left || relX > width - pad.right) {
      hoverLine.setAttribute('visibility', 'hidden');
      return;
    }
    const zVal = outVar.min + ((relX - pad.left) / plotW) * (outVar.max - outVar.min);
    const nearest = result.curve.reduce((best, pt) =>
      Math.abs(pt.z - zVal) < Math.abs(best.z - zVal) ? pt : best
    );
    hoverLine.setAttribute('x1', String(relX));
    hoverLine.setAttribute('x2', String(relX));
    hoverLine.setAttribute('visibility', 'visible');
    hoverReadout.textContent = `z = ${nearest.z.toFixed(1)} · μ_agregasi = ${nearest.mu.toFixed(3)}`;
  };
  svgEl.onmouseleave = () => {
    hoverLine.setAttribute('visibility', 'hidden');
    hoverReadout.textContent = 'Arahkan kursor ke grafik untuk inspeksi nilai';
  };

  legendEl.innerHTML = outVar.sets
    .map((setDef) => {
      const alpha = result.max_alpha_by_output?.[setDef.id] ?? 0;
      return `
        <span class="legend-chip">
          <span class="legend-dot" style="background:${setDef.color}"></span>
          <span>${escapeHtml(setDef.label)}</span>
          <strong class="mono">α=${alpha.toFixed(2)}</strong>
        </span>
      `;
    })
    .join('');
}

function renderSummary(result) {
  const outVar = state.activeCase.output;
  const ratio = Math.min(1, Math.max(0, (result.centroid - outVar.min) / (outVar.max - outVar.min)));

  const gaugeArc = document.getElementById('gauge-arc');
  gaugeArc.style.stroke = result.decision.color;
  gaugeArc.style.strokeDashoffset = String(GAUGE_ARC_LEN * (1 - ratio));

  const badge = document.getElementById('decision-badge');
  badge.textContent = result.decision.label;
  badge.style.background = result.decision.color;

  document.getElementById('centroid-value').textContent = result.centroid.toFixed(2);
  document.getElementById('decision-description').textContent = result.decision.description;
  document.getElementById('metric-cog').textContent = result.centroid.toFixed(2);
  document.getElementById('metric-mom').textContent = result.mom.toFixed(2);
  document.getElementById('metric-active-rules').textContent = `${result.active_rules.length} / ${result.rules.length}`;
  document.getElementById('metric-area').textContent = result.denominator.toFixed(2);

  document.getElementById('pipe-rules-count').textContent = `${result.active_rules.length} / ${result.rules.length} Aturan Aktif`;
  document.getElementById('pipe-centroid-preview').textContent = `Z* = ${result.centroid.toFixed(2)} (${result.decision.label})`;
}

function renderFuzzification(result) {
  state.activeCase.inputs.forEach((varDef) => {
    const val = result.inputs[varDef.id];
    const memberships = result.memberships[varDef.id];
    const decimals = varDef.decimals ?? 0;

    const pill = document.getElementById(`crisp-${varDef.id}`);
    pill.textContent = `${val.toFixed(decimals)} ${varDef.unit || ''}`.trim();

    const svgEl = document.getElementById(`chart-${varDef.id}`);
    renderInputChart(svgEl, varDef, val, memberships);

    const legendEl = document.getElementById(`legend-${varDef.id}`);
    legendEl.innerHTML = varDef.sets
      .map((setDef) => {
        const mu = memberships[setDef.id] ?? 0;
        return `
          <span class="legend-chip">
            <span class="legend-dot" style="background:${setDef.color}"></span>
            <span>${escapeHtml(setDef.label)}</span>
            <strong class="mono">μ=${mu.toFixed(2)}</strong>
          </span>
        `;
      })
      .join('');
  });
}

function renderRulesTable(result) {
  const tbody = document.getElementById('rules-tbody');
  const inputsMap = Object.fromEntries(state.activeCase.inputs.map((v) => [v.id, v]));
  const outMap = Object.fromEntries(state.activeCase.output.sets.map((s) => [s.id, s]));

  const list = state.showAllRules ? result.rules : result.active_rules;
  if (list.length === 0) {
    tbody.innerHTML = '<tr><td colspan="5">Tidak ada aturan yang menyala pada kondisi ini.</td></tr>';
    return;
  }

  tbody.innerHTML = list
    .map((rule) => {
      const premiseTags = state.activeCase.inputs
        .map((inp) => {
          const setId = rule.conditions[inp.id];
          const setDef = inputsMap[inp.id]?.sets.find((s) => s.id === setId);
          if (!setDef) return '';
          return `${escapeHtml(inp.label.split(' ')[0])} <span class="tag" style="background:${setDef.color}22;color:${setDef.color}">${escapeHtml(setDef.label)}</span>`;
        })
        .join(' · ');

      const muArgs = state.activeCase.inputs
        .map((inp) => (rule.condition_mus[inp.id] ?? 0).toFixed(2))
        .join(', ');

      const outSet = outMap[rule.output] || { label: rule.output, color: '#64748b' };

      return `
        <tr class="${rule.active ? '' : 'rule-inactive'}">
          <td class="mono"><strong>${escapeHtml(rule.id)}</strong></td>
          <td>${premiseTags}</td>
          <td class="mono">min(${muArgs})</td>
          <td>
            <div class="alpha-bar-wrap">
              <div class="alpha-bar-bg">
                <div class="alpha-bar-fill" style="width:${(rule.alpha * 100).toFixed(1)}%"></div>
              </div>
              <span class="mono"><strong>${rule.alpha.toFixed(2)}</strong></span>
            </div>
          </td>
          <td><span class="tag" style="background:${outSet.color}22;color:${outSet.color}">${escapeHtml(outSet.label)}</span></td>
        </tr>
      `;
    })
    .join('');
}

/* ============================================================================
 * SAMPLES COMPARISON TABLE (DYNAMIC COLUMNS PER CASE STUDY)
 * ========================================================================== */

async function seedCaseSamplesIfEmpty(caseDef) {
  if (state.samplesByCase[caseDef.id]?.length) {
    renderSamplesTable();
    return;
  }
  const presets = caseDef.presets || [];
  const rows = await Promise.all(
    presets.slice(0, 3).map(async (p, idx) => {
      const res = await callEvaluateApi(caseDef.id, p.values);
      return {
        id: `seed-${caseDef.id}-${idx}`,
        name: p.name,
        values: { ...res.inputs },
        centroid: res.centroid,
        decision: res.decision,
      };
    })
  );
  state.samplesByCase[caseDef.id] = rows;
  renderSamplesTable();
}

function renderSamplesTable() {
  const thead = document.getElementById('samples-thead');
  const tbody = document.getElementById('samples-tbody');
  const caseDef = state.activeCase;
  if (!caseDef) return;

  thead.innerHTML = `
    <tr>
      <th>#</th>
      <th>${escapeHtml(caseDef.entity_label || 'Nama')}</th>
      ${caseDef.inputs.map((inp) => `<th>${escapeHtml(inp.label.split(' ')[0])}</th>`).join('')}
      <th>Skor Z*</th>
      <th>Keputusan</th>
      <th>Aksi</th>
    </tr>
  `;

  const list = [...(state.samplesByCase[caseDef.id] || [])].sort((a, b) => b.centroid - a.centroid);
  tbody.innerHTML = list
    .map(
      (item, idx) => `
      <tr>
        <td class="mono">${idx + 1}</td>
        <td><strong>${escapeHtml(item.name)}</strong></td>
        ${caseDef.inputs
          .map((inp) => {
            const v = Number(item.values[inp.id] ?? 0);
            return `<td class="mono">${v.toFixed(inp.decimals ?? 0)}</td>`;
          })
          .join('')}
        <td class="mono"><strong>${item.centroid.toFixed(2)}</strong></td>
        <td><span class="tag" style="background:${item.decision.color}22;color:${item.decision.color}">${escapeHtml(item.decision.label)}</span></td>
        <td>
          <button type="button" class="table-action-btn load-sample" data-id="${escapeHtml(item.id)}">Muat</button>
          <button type="button" class="table-action-btn danger del-sample" data-id="${escapeHtml(item.id)}">Hapus</button>
        </td>
      </tr>
    `
    )
    .join('');

  tbody.querySelectorAll('.load-sample').forEach((btn) => {
    btn.addEventListener('click', () => {
      const found = (state.samplesByCase[caseDef.id] || []).find((s) => s.id === btn.dataset.id);
      if (found) applyInputValues(found.values, found.name);
    });
  });

  tbody.querySelectorAll('.del-sample').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.samplesByCase[caseDef.id] = (state.samplesByCase[caseDef.id] || []).filter(
        (s) => s.id !== btn.dataset.id
      );
      renderSamplesTable();
    });
  });
}

function exportSamplesCsv() {
  const caseDef = state.activeCase;
  if (!caseDef) return;
  const header = [
    'Peringkat',
    caseDef.entity_label || 'Nama',
    ...caseDef.inputs.map((i) => `${i.label} (${i.unit || '-'})`),
    'Skor Z*',
    'Keputusan',
  ];
  const sorted = [...(state.samplesByCase[caseDef.id] || [])].sort((a, b) => b.centroid - a.centroid);
  const rows = sorted.map((item, idx) => [
    idx + 1,
    `"${item.name.replace(/"/g, '""')}"`,
    ...caseDef.inputs.map((i) => Number(item.values[i.id] ?? 0).toFixed(i.decimals ?? 0)),
    item.centroid.toFixed(2),
    `"${item.decision.label}"`,
  ]);
  const csv = [header.join(','), ...rows.map((r) => r.join(','))].join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `edufuzzy-${caseDef.id}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

/* ============================================================================
 * API EVALUATION
 * ========================================================================== */

async function callEvaluateApi(caseId, values) {
  const resp = await fetch('/api/evaluate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ case_id: caseId, values }),
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

async function evaluateNow() {
  if (!state.activeCase) return;
  try {
    const result = await callEvaluateApi(state.activeCase.id, state.values);
    state.lastResult = result;
    renderSummary(result);
    renderOutputChart(result);
    renderFuzzification(result);
    renderRulesTable(result);

    const statusEl = document.getElementById('server-status');
    statusEl.textContent = 'Python Backend Aktif';
    statusEl.classList.remove('error');
  } catch (err) {
    const statusEl = document.getElementById('server-status');
    statusEl.textContent = `Gagal terhubung (${err.message})`;
    statusEl.classList.add('error');
  }
}

function scheduleEvaluation() {
  if (state.evaluateTimer) clearTimeout(state.evaluateTimer);
  state.evaluateTimer = setTimeout(evaluateNow, 30);
}

/* ============================================================================
 * CUSTOM CASE STUDY BUILDER MODAL
 * ========================================================================== */

function renderBuilderVars() {
  const listEl = document.getElementById('cb-inputs-list');
  listEl.innerHTML = '';

  state.builderVars.forEach((v, idx) => {
    const card = document.createElement('div');
    card.className = 'cb-var-card';
    card.innerHTML = `
      <div class="cb-var-head">
        <span>Variabel Input #${idx + 1}</span>
        ${state.builderVars.length > 2 ? `<button type="button" class="case-delete-btn" data-remove-var="${idx}">Hapus</button>` : ''}
      </div>
      <div class="builder-grid-3">
        <div class="field-group">
          <label class="field-label">Nama Variabel</label>
          <input type="text" class="text-input cb-v-label" data-idx="${idx}" value="${escapeHtml(v.label)}" />
        </div>
        <div class="field-group">
          <label class="field-label">Satuan</label>
          <input type="text" class="text-input cb-v-unit" data-idx="${idx}" value="${escapeHtml(v.unit)}" />
        </div>
        <div class="field-group">
          <label class="field-label">Arah Pengaruh</label>
          <select class="text-input cb-v-dir" data-idx="${idx}">
            <option value="positive" ${v.direction === 'positive' ? 'selected' : ''}>Makin Besar = Skor Naik</option>
            <option value="inverse" ${v.direction === 'inverse' ? 'selected' : ''}>Makin Kecil = Skor Naik</option>
          </select>
        </div>
      </div>
      <div class="builder-grid-3">
        <div class="field-group">
          <label class="field-label">Minimum</label>
          <input type="number" class="text-input cb-v-min" data-idx="${idx}" value="${v.min}" />
        </div>
        <div class="field-group">
          <label class="field-label">Maksimum</label>
          <input type="number" class="text-input cb-v-max" data-idx="${idx}" value="${v.max}" />
        </div>
        <div class="field-group">
          <label class="field-label">3 Label Himpunan (pisah koma)</label>
          <input type="text" class="text-input cb-v-sets" data-idx="${idx}" value="${escapeHtml(v.set_labels)}" />
        </div>
      </div>
    `;
    listEl.appendChild(card);
  });

  listEl.querySelectorAll('.cb-v-label').forEach((el) =>
    el.addEventListener('input', (e) => (state.builderVars[e.target.dataset.idx].label = e.target.value))
  );
  listEl.querySelectorAll('.cb-v-unit').forEach((el) =>
    el.addEventListener('input', (e) => (state.builderVars[e.target.dataset.idx].unit = e.target.value))
  );
  listEl.querySelectorAll('.cb-v-dir').forEach((el) =>
    el.addEventListener('change', (e) => (state.builderVars[e.target.dataset.idx].direction = e.target.value))
  );
  listEl.querySelectorAll('.cb-v-min').forEach((el) =>
    el.addEventListener('input', (e) => (state.builderVars[e.target.dataset.idx].min = parseFloat(e.target.value) || 0))
  );
  listEl.querySelectorAll('.cb-v-max').forEach((el) =>
    el.addEventListener('input', (e) => (state.builderVars[e.target.dataset.idx].max = parseFloat(e.target.value) || 100))
  );
  listEl.querySelectorAll('.cb-v-sets').forEach((el) =>
    el.addEventListener('input', (e) => (state.builderVars[e.target.dataset.idx].set_labels = e.target.value))
  );
  listEl.querySelectorAll('[data-remove-var]').forEach((btn) =>
    btn.addEventListener('click', (e) => {
      state.builderVars.splice(Number(e.target.dataset.removeVar), 1);
      renderBuilderVars();
      previewBuilderRules();
    })
  );
}

function collectBuilderPayload() {
  const outLabels = document
    .getElementById('cb-out-sets')
    .value.split(',')
    .map((s) => s.trim())
    .filter(Boolean);

  return {
    name: document.getElementById('cb-name').value.trim() || 'Studi Kasus Kustom',
    icon: document.getElementById('cb-icon').value,
    category: document.getElementById('cb-category').value.trim() || 'Studi Kasus Kustom',
    entity_label: document.getElementById('cb-entity').value.trim() || 'Sampel',
    description: document.getElementById('cb-desc').value.trim() || 'Studi kasus Fuzzy Logic Mamdani buatan pengguna.',
    inputs: state.builderVars.map((v) => ({
      label: v.label,
      unit: v.unit,
      min: Number(v.min),
      max: Number(v.max),
      direction: v.direction,
      set_labels: v.set_labels
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
    })),
    output: {
      label: document.getElementById('cb-out-label').value.trim() || 'Skor Keputusan',
      unit: document.getElementById('cb-out-unit').value.trim() || 'poin',
      min: Number(document.getElementById('cb-out-min').value || 0),
      max: Number(document.getElementById('cb-out-max').value || 100),
      set_labels: outLabels.length >= 2 ? outLabels.slice(0, 4) : ['Rendah', 'Sedang', 'Tinggi'],
    },
  };
}

async function previewBuilderRules() {
  const errEl = document.getElementById('builder-error');
  errEl.classList.add('hidden');
  try {
    const payload = collectBuilderPayload();
    const resp = await fetch('/api/cases/preview-rules', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || 'Gagal membuat aturan');

    const previewCase = data.case;
    state.builderPreviewRules = previewCase.rules;
    state.builderOutputSets = previewCase.output.sets;
    renderBuilderRulesList(previewCase);
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove('hidden');
  }
}

function renderBuilderRulesList(previewCase) {
  const wrap = document.getElementById('cb-rules-wrap');
  const inpMap = Object.fromEntries(previewCase.inputs.map((v) => [v.id, v]));

  wrap.innerHTML = previewCase.rules
    .map((rule, rIdx) => {
      const premiseText = previewCase.inputs
        .map((inp) => {
          const setId = rule.conditions[inp.id];
          const setDef = inpMap[inp.id].sets.find((s) => s.id === setId);
          return `${escapeHtml(inp.label)} = <strong>${escapeHtml(setDef?.label || setId)}</strong>`;
        })
        .join(' &nbsp;AND&nbsp; ');

      const options = previewCase.output.sets
        .map(
          (os) =>
            `<option value="${escapeHtml(os.id)}" ${os.id === rule.output ? 'selected' : ''}>${escapeHtml(os.label)}</option>`
        )
        .join('');

      return `
        <div class="cb-rule-row">
          <div><span class="mono">${escapeHtml(rule.id)}</span> · IF ${premiseText}</div>
          <select class="text-input cb-rule-select" data-rule-idx="${rIdx}">${options}</select>
        </div>
      `;
    })
    .join('');

  wrap.querySelectorAll('.cb-rule-select').forEach((sel) => {
    sel.addEventListener('change', (e) => {
      const idx = Number(e.target.dataset.ruleIdx);
      state.builderPreviewRules[idx].output = e.target.value;
    });
  });
}

async function saveCustomCaseStudy() {
  const errEl = document.getElementById('builder-error');
  errEl.classList.add('hidden');

  const nameInput = document.getElementById('cb-name').value.trim();
  if (!nameInput) {
    errEl.textContent = 'Mohon isi Judul Studi Kasus terlebih dahulu.';
    errEl.classList.remove('hidden');
    return;
  }

  try {
    const payload = collectBuilderPayload();
    if (state.builderPreviewRules.length > 0) {
      payload.rules = state.builderPreviewRules;
    }

    const resp = await fetch('/api/cases', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || 'Gagal menyimpan studi kasus.');

    state.cases = data.cases;
    closeBuilderModal();
    selectCase(data.case.id);
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove('hidden');
  }
}

function openBuilderModal() {
  document.getElementById('builder-modal').classList.remove('hidden');
  renderBuilderVars();
  previewBuilderRules();
}

function closeBuilderModal() {
  document.getElementById('builder-modal').classList.add('hidden');
}

/* ============================================================================
 * INIT
 * ========================================================================== */

async function init() {
  const themeBtn = document.getElementById('theme-toggle-btn');
  themeBtn.addEventListener('click', () => {
    const html = document.documentElement;
    const isDark = html.getAttribute('data-theme') === 'dark';
    html.setAttribute('data-theme', isDark ? 'light' : 'dark');
    themeBtn.textContent = isDark ? '🌙 Mode Gelap' : '☀️ Mode Terang';
    if (state.lastResult) {
      renderOutputChart(state.lastResult);
      renderFuzzification(state.lastResult);
    }
  });

  document.getElementById('open-builder-btn').addEventListener('click', openBuilderModal);
  document.getElementById('close-builder-btn').addEventListener('click', closeBuilderModal);
  document.getElementById('cb-cancel-btn').addEventListener('click', closeBuilderModal);
  document.getElementById('cb-gen-rules-btn').addEventListener('click', previewBuilderRules);
  document.getElementById('cb-save-btn').addEventListener('click', saveCustomCaseStudy);

  document.getElementById('cb-add-var-btn').addEventListener('click', () => {
    if (state.builderVars.length >= 3) return;
    state.builderVars.push({
      label: 'Variabel Tambahan',
      unit: 'poin',
      min: 0,
      max: 100,
      direction: 'positive',
      set_labels: 'Rendah, Sedang, Tinggi',
    });
    renderBuilderVars();
    previewBuilderRules();
  });

  document.getElementById('filter-active-btn').addEventListener('click', (e) => {
    state.showAllRules = false;
    e.target.classList.add('active');
    document.getElementById('filter-all-btn').classList.remove('active');
    if (state.lastResult) renderRulesTable(state.lastResult);
  });

  document.getElementById('filter-all-btn').addEventListener('click', (e) => {
    state.showAllRules = true;
    e.target.classList.add('active');
    document.getElementById('filter-active-btn').classList.remove('active');
    if (state.lastResult) renderRulesTable(state.lastResult);
  });

  document.getElementById('save-sample-btn').addEventListener('click', () => {
    if (!state.lastResult || !state.activeCase) return;
    const caseId = state.activeCase.id;
    const list = state.samplesByCase[caseId] || [];
    const name = document.getElementById('entity-name').value.trim() || `${state.activeCase.entity_label || 'Data'} ${list.length + 1}`;
    list.push({
      id: `sample-${Date.now()}`,
      name,
      values: { ...state.lastResult.inputs },
      centroid: state.lastResult.centroid,
      decision: state.lastResult.decision,
    });
    state.samplesByCase[caseId] = list;
    renderSamplesTable();
  });

  document.getElementById('reset-btn').addEventListener('click', () => {
    if (!state.activeCase) return;
    const defaults = {};
    state.activeCase.inputs.forEach((inp) => (defaults[inp.id] = inp.default));
    applyInputValues(defaults, `${state.activeCase.entity_label || 'Sampel'} 1`);
  });

  document.getElementById('export-csv-btn').addEventListener('click', exportSamplesCsv);

  try {
    const resp = await fetch('/api/cases');
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    state.cases = data.cases || [];
    if (state.cases.length > 0) {
      selectCase(state.cases[0].id);
    }
  } catch (err) {
    const statusEl = document.getElementById('server-status');
    statusEl.textContent = `Gagal memuat kasus: ${err.message}`;
    statusEl.classList.add('error');
  }
}

document.addEventListener('DOMContentLoaded', init);
