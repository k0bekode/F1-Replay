'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const { readF1R, F1RViewError } = require('../src/f1rReader');

const fixture = (name) => fs.readFileSync(path.join(__dirname, 'fixtures', name));

test('summarises a v2 package from its manifest', () => {
  const result = readF1R(fixture('sample.f1r'));
  assert.equal(result.kind, 'v2');
  const s = result.summary;
  assert.equal(s.formatVersion, 'f1r.v2');
  assert.equal(s.event.event_name, 'Test Grand Prix');
  assert.equal(s.event.season, 2026);
  assert.equal(s.scope, 'full_race');
  assert.equal(s.dataKind, 'synthetic');
  assert.deepEqual(s.sessions.map((x) => x.id), ['s0', 's1']);
  const s0 = s.sessions[0];
  assert.equal(s0.type, 'qualifying');
  assert.deepEqual(s0.drivers.map((d) => [d.id, d.samples]), [['VER', 5], ['DNS', 0]]);
  assert.ok(s0.drivers[0].channels.includes('speed_kmh'));
  assert.equal(s0.drivers[1].didNotStart, true);
  assert.equal(s0.weatherSamples, 3);
  assert.deepEqual(s0.tables, ['race_control_events', 'track_status_events', 'session_status_events']);
  assert.equal(s0.hasGeometry, true);
  assert.equal(s.sessions[1].hasGeometry, false);
  assert.equal(s.partCount, result.integrity.checked);
});

test('hash-checks every part of a clean file', () => {
  const result = readF1R(fixture('sample.f1r'));
  assert.ok(result.integrity.checked > 10);
  assert.deepEqual(result.integrity.failed, []);
});

test('chunked files summarise and verify the same way', () => {
  const plain = readF1R(fixture('sample.f1r')).summary;
  const chunked = readF1R(fixture('chunked.f1r'));
  assert.deepEqual(chunked.integrity.failed, []);
  assert.deepEqual(chunked.summary.sessions.map((x) => x.drivers.map((d) => d.samples)),
    plain.sessions.map((x) => x.drivers.map((d) => d.samples)));
});

test('reports the tampered part by name', () => {
  const result = readF1R(fixture('tampered.f1r'));
  assert.deepEqual(result.integrity.failed, ['sessions/0/drivers/0/speed_kmh/000000.npy']);
});

test('skips the hash check when asked', () => {
  const result = readF1R(fixture('tampered.f1r'), { verify: false });
  assert.equal(result.integrity, null);
});

test('recognises a legacy v1 JSON file', () => {
  const result = readF1R(fixture('legacy_v1.f1r'));
  assert.equal(result.kind, 'v1');
  assert.equal(result.summary.formatVersion, 'f1r.v1');
  assert.equal(result.summary.raceName, 'British Grand Prix');
  assert.equal(result.summary.driverCount, 2);
  assert.equal(result.summary.sampleCount, 6);
});

test('refuses a future major version instead of guessing', () => {
  assert.throws(() => readF1R(fixture('future_version.f1r')),
    (err) => err instanceof F1RViewError && /f1r\.v3/.test(err.message));
});

test('a broken ZIP gives a clear error', () => {
  assert.throws(() => readF1R(fixture('not_a_zip.f1r')),
    (err) => err instanceof F1RViewError && /not a valid ZIP/i.test(err.message));
});

test('a file that is neither ZIP nor JSON gives a clear error', () => {
  assert.throws(() => readF1R(Buffer.from('hello')),
    (err) => err instanceof F1RViewError && /neither/i.test(err.message));
});

test('refuses files above the size limit', () => {
  assert.throws(() => readF1R(fixture('sample.f1r'), { limits: { maxTotalUncompressed: 100 } }),
    (err) => err instanceof F1RViewError && /limit/i.test(err.message));
});
