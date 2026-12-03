'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const { readF1R } = require('../src/f1rReader');
const { renderResult, renderError } = require('../src/render');

const fixture = (name) => fs.readFileSync(path.join(__dirname, 'fixtures', name));
const opts = { nonce: 'abc123', cspSource: 'vscode-resource:' };

test('v2 page shows event, drivers and a synthetic warning', () => {
  const html = renderResult(readF1R(fixture('sample.f1r')), opts);
  assert.match(html, /Test Grand Prix/);
  assert.match(html, /Synthetic data/);
  assert.match(html, /VER/);
  assert.match(html, /did not start/i);
  assert.match(html, /All \d+ parts match their SHA-256/);
});

test('v2 page flags failed parts', () => {
  const html = renderResult(readF1R(fixture('tampered.f1r')), opts);
  assert.match(html, /1 part failed/);
  assert.match(html, /speed_kmh\/000000\.npy/);
});

test('page has a strict content security policy with the nonce', () => {
  const html = renderResult(readF1R(fixture('sample.f1r')), opts);
  assert.match(html, /Content-Security-Policy/);
  assert.match(html, /default-src 'none'/);
  assert.match(html, /script-src 'nonce-abc123'/);
  assert.doesNotMatch(html, /<script(?![^>]*nonce="abc123")/);
});

test('untrusted text from the file is escaped', () => {
  const result = readF1R(fixture('sample.f1r'));
  result.summary.event.event_name = '<img src=x onerror=alert(1)>';
  result.summary.sessions[0].drivers[0].name = '"><script>alert(2)</script>';
  const html = renderResult(result, opts);
  assert.doesNotMatch(html, /<img src=x/);
  assert.doesNotMatch(html, /<script>alert/);
  assert.match(html, /&lt;img src=x onerror=alert\(1\)&gt;/);
});

test('v1 page explains it is legacy and offers the text view', () => {
  const html = renderResult(readF1R(fixture('legacy_v1.f1r')), opts);
  assert.match(html, /f1r\.v1/);
  assert.match(html, /convert_v1_to_v2/);
  assert.match(html, /Open as text/);
});

test('error page escapes the message', () => {
  const html = renderError('bad <b>file</b>', opts);
  assert.match(html, /bad &lt;b&gt;file&lt;\/b&gt;/);
});
