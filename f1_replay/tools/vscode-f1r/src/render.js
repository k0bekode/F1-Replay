'use strict';

// HTML for the read-only .f1r preview. Everything taken from the file is escaped.

const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
}[c]));

function duration(seconds) {
  if (typeof seconds !== 'number' || !Number.isFinite(seconds)) return '—';
  const s = Math.round(seconds);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}` : `${m}:${String(r).padStart(2, '0')}`;
}

function bytes(n) {
  if (typeof n !== 'number') return '—';
  if (n < 1024) return `${n} B`;
  if (n < 2 ** 20) return `${(n / 1024).toFixed(1)} KiB`;
  return `${(n / 2 ** 20).toFixed(1)} MiB`;
}

const STYLE = `
body{font-family:var(--vscode-font-family);color:var(--vscode-foreground);padding:16px 24px;max-width:1100px;line-height:1.45}
h1{font-size:1.5em;margin:0 0 4px} h2{font-size:1.15em;margin:28px 0 8px} h3{font-size:1em;margin:20px 0 6px}
.sub{color:var(--vscode-descriptionForeground)}
.banner{padding:8px 12px;border-radius:4px;margin:14px 0;border-left:4px solid}
.warn{background:var(--vscode-inputValidation-warningBackground);border-color:var(--vscode-inputValidation-warningBorder)}
.bad{background:var(--vscode-inputValidation-errorBackground);border-color:var(--vscode-inputValidation-errorBorder)}
.ok{background:var(--vscode-textBlockQuote-background);border-color:var(--vscode-testing-iconPassed,#3c3)}
.info{background:var(--vscode-textBlockQuote-background);border-color:var(--vscode-textBlockQuote-border)}
table{border-collapse:collapse;width:100%;margin:6px 0} th,td{text-align:left;padding:4px 8px;border-bottom:1px solid var(--vscode-panel-border);vertical-align:top}
th{color:var(--vscode-descriptionForeground);font-weight:600} td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
dl{display:grid;grid-template-columns:max-content 1fr;gap:2px 16px;margin:6px 0} dt{color:var(--vscode-descriptionForeground)} dd{margin:0}
code{font-family:var(--vscode-editor-font-family)} .chip{display:inline-block;padding:0 6px;margin:1px;border-radius:8px;background:var(--vscode-badge-background);color:var(--vscode-badge-foreground);font-size:.85em}
.swatch{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:middle}
button{background:var(--vscode-button-background);color:var(--vscode-button-foreground);border:none;padding:4px 12px;border-radius:2px;cursor:pointer}
button:hover{background:var(--vscode-button-hoverBackground)} details{margin:4px 0} summary{cursor:pointer}
`;

function page(title, body, { nonce, cspSource }) {
  return `<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src ${esc(cspSource)}; style-src 'nonce-${esc(nonce)}'; script-src 'nonce-${esc(nonce)}';">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>${esc(title)}</title><style nonce="${esc(nonce)}">${STYLE}</style></head>
<body>${body}
<script nonce="${esc(nonce)}">
const vscode = acquireVsCodeApi();
for (const b of document.querySelectorAll('button[data-action]')) {
  b.addEventListener('click', () => vscode.postMessage({ action: b.dataset.action }));
}
for (const s of document.querySelectorAll('.swatch[data-colour]')) {
  if (/^#[0-9a-fA-F]{6}$/.test(s.dataset.colour)) s.style.backgroundColor = s.dataset.colour;
}
</script></body></html>`;
}

const TEXT_BUTTON = '<p><button data-action="openAsText">Open as text</button></p>';
const RELOAD_BUTTON = '<button data-action="reload">Check again</button>';

function provenanceBanner(kind) {
  if (kind === 'synthetic') {
    return '<div class="banner warn"><strong>Synthetic data.</strong> This file was generated, not recorded. Do not treat it as real race data.</div>';
  }
  if (kind === 'mixed') {
    return '<div class="banner warn"><strong>Mixed data.</strong> Some of this file is synthetic and some is recorded.</div>';
  }
  if (kind === 'recorded') return '<div class="banner info">Recorded data.</div>';
  return '<div class="banner info"><strong>Data source unknown.</strong> The file does not say whether this is recorded or synthetic data.</div>';
}

function integrityBanner(integrity, summary) {
  const extra = summary.unlisted.length
    ? `<div class="banner bad">${summary.unlisted.length} member(s) in the ZIP are not listed in the manifest: ${summary.unlisted.map((n) => `<code>${esc(n)}</code>`).join(', ')}</div>`
    : '';
  if (!integrity) return `${extra}<div class="banner info">Hash check skipped. ${RELOAD_BUTTON}</div>`;
  if (!integrity.failed.length) {
    return `${extra}<div class="banner ok">All ${integrity.checked} parts match their SHA-256 in the manifest.</div>`;
  }
  const n = integrity.failed.length;
  return `${extra}<div class="banner bad"><strong>${n} part${n === 1 ? '' : 's'} failed the SHA-256 check.</strong> The file is corrupt or was changed after export.
<ul>${integrity.failed.slice(0, 50).map((p) => `<li><code>${esc(p)}</code></li>`).join('')}</ul>${n > 50 ? `<p>…and ${n - 50} more.</p>` : ''}</div>`;
}

function driverRows(drivers) {
  return drivers.map((d) => {
    const flags = [d.didNotStart ? 'did not start' : '', d.pitLaneStart ? 'pit-lane start' : '']
      .filter(Boolean).map((f) => `<span class="chip">${esc(f)}</span>`).join(' ');
    const colour = /^#[0-9a-fA-F]{6}$/.test(d.colour ?? '') ? `<span class="swatch" data-colour="${esc(d.colour)}"></span>` : '';
    return `<tr><td>${colour}<code>${esc(d.code)}</code>${d.id !== d.code ? ` <span class="sub">(${esc(d.id)})</span>` : ''}</td>
<td>${esc(d.name)}</td><td>${esc(d.team)}</td><td class="num">${esc(d.number)}</td><td class="num">${esc(d.grid ?? '—')}</td>
<td class="num">${esc(Number(d.samples).toLocaleString('en-GB'))}</td>
<td><details><summary>${d.channels.length} channels</summary>${d.channels.map((c) => `<span class="chip">${esc(c)}</span>`).join(' ')}</details></td>
<td>${d.tables.map((t) => `<span class="chip">${esc(t)}</span>`).join(' ')}</td><td>${flags}</td></tr>`;
  }).join('');
}

function sessionSection(s) {
  const title = `${s.type ?? 'session'}${s.number && s.number !== 1 ? ` ${s.number}` : ''}`;
  const totalSamples = s.drivers.reduce((sum, d) => sum + (Number(d.samples) || 0), 0);
  return `<h2>${esc(title[0]?.toUpperCase() + title.slice(1))} <span class="sub">— <code>${esc(s.id)}</code></span></h2>
<dl>
<dt>Circuit</dt><dd>${esc(s.circuit)}, ${esc(s.country)}</dd>
<dt>Scheduled start</dt><dd>${esc(s.scheduledStart ?? 'unknown')}</dd>
<dt>Duration</dt><dd>${duration(s.durationSeconds)}${s.lapCount != null ? ` · ${esc(s.lapCount)} laps observed` : ''}</dd>
<dt>Samples</dt><dd>${totalSamples.toLocaleString('en-GB')} across ${s.drivers.length} drivers</dd>
<dt>Weather</dt><dd>${s.weatherSamples ? `${esc(s.weatherSamples)} observations` : 'none'}</dd>
<dt>Event tables</dt><dd>${s.tables.length ? s.tables.map((t) => `<span class="chip">${esc(t)}</span>`).join(' ') : 'none'}</dd>
<dt>Circuit geometry</dt><dd>${s.hasGeometry ? 'included' : `not included${s.circuitUnavailableReason ? ` (${esc(s.circuitUnavailableReason)})` : ''}`}</dd>
<dt>Coordinate bounds</dt><dd>${s.bounds ? esc(`x ${s.bounds.min_x} to ${s.bounds.max_x}, y ${s.bounds.min_y} to ${s.bounds.max_y}`) : 'not given'}</dd>
<dt>Source labels</dt><dd>${s.availableData.map((a) => `<span class="chip">${esc(a)}</span>`).join(' ') || '—'}</dd>
</dl>
${s.warnings.length ? `<div class="banner warn">Timing warnings:<ul>${s.warnings.map((w) => `<li>${esc(w)}</li>`).join('')}</ul></div>` : ''}
<table><thead><tr><th>Driver</th><th>Name</th><th>Team</th><th class="num">No.</th><th class="num">Grid</th><th class="num">Samples</th><th>Channels</th><th>Tables</th><th></th></tr></thead>
<tbody>${driverRows(s.drivers)}</tbody></table>`;
}

function jsonList(items) {
  if (!items.length) return 'none recorded';
  return `<ul>${items.map((item) => `<li><code>${esc(typeof item === 'string' ? item : JSON.stringify(item))}</code></li>`).join('')}</ul>`;
}

function renderV2(result, opts) {
  const s = result.summary;
  const ev = s.event;
  const body = `<h1>${esc(ev.event_name ?? 'Untitled event')}</h1>
<div class="sub">${esc(ev.season)} · Round ${esc(ev.round_number)} · scope <code>${esc(s.scope)}</code> · ${s.sessions.length} session${s.sessions.length === 1 ? '' : 's'}</div>
${provenanceBanner(s.dataKind)}
${integrityBanner(result.integrity, s)}
${s.sessions.map(sessionSection).join('')}
<h2>Provenance</h2>
<dl>
<dt>Data kind</dt><dd><code>${esc(s.dataKind)}</code></dd>
<dt>Data terms</dt><dd>${esc(s.provenance.dataTerms ?? 'not recorded')}</dd>
<dt>Sources</dt><dd>${jsonList(s.provenance.sources)}</dd>
<dt>Processing</dt><dd>${jsonList(s.provenance.processing)}</dd>
<dt>Limitations</dt><dd>${jsonList(s.provenance.limitations)}</dd>
</dl>
<h2>File</h2>
<dl>
<dt>Format</dt><dd><code>${esc(s.formatVersion)}</code> revision ${esc(s.formatRevision)} · <code>${esc(s.storageProfile)}</code></dd>
<dt>Exported</dt><dd>${esc(s.exportedAt)} by ${esc(s.creator.application)} ${esc(s.creator.application_version)} (f1r ${esc(s.creator.f1r_version)})</dd>
<dt>Document ID</dt><dd><code>${esc(s.documentId)}</code></dd>
<dt>Size</dt><dd>${bytes(s.fileBytes)} on disk · ${bytes(s.uncompressedBytes)} uncompressed · ${esc(s.partCount)} parts</dd>
<dt>Extensions</dt><dd>${s.extensions.length ? s.extensions.map((k) => `<code>${esc(k)}</code>`).join(', ') : 'none'}</dd>
</dl>
<p class="sub">This preview reads the manifest and checks each part's hash. It does not validate the data values; use <code>f1r.read_document()</code> or <code>import_f1r()</code> for that.</p>`;
  return page(ev.event_name ?? 'f1r file', body, opts);
}

function renderV1(result, opts) {
  const s = result.summary;
  const body = `<h1>${esc(s.raceName ?? 'Untitled race')}</h1>
<div class="sub">${esc(s.season)} · Round ${esc(s.roundNumber)} · ${esc(s.sessionType)}</div>
<div class="banner warn"><strong>Legacy <code>f1r.v1</code> file.</strong> v1 kept only one session and a few channels, and filled missing values with 0 or 1.
Convert it with <code>convert_v1_to_v2(source, destination)</code> from <code>f1_replay.export</code>. The original is not changed.</div>
<dl><dt>Circuit</dt><dd>${esc(s.circuit)}</dd><dt>Drivers</dt><dd>${esc(s.driverCount)}</dd><dt>Samples</dt><dd>${esc(s.sampleCount)}</dd></dl>
${TEXT_BUTTON}`;
  return page(s.raceName ?? 'f1r.v1 file', body, opts);
}

function renderResult(result, opts) {
  return result.kind === 'v1' ? renderV1(result, opts) : renderV2(result, opts);
}

function renderError(message, opts) {
  return page('Cannot open .f1r file', `<h1>Cannot open this .f1r file</h1>
<div class="banner bad">${esc(message)}</div>${TEXT_BUTTON}`, opts);
}

module.exports = { renderResult, renderError, esc };
