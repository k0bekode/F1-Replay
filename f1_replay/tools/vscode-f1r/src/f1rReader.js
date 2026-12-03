'use strict';

// Read an .f1r file for display: f1r.v2 ZIP packages (manifest + per-part SHA-256)
// and legacy f1r.v1 JSON. This is a preview, not the full validator in src/f1r/.

const crypto = require('node:crypto');
const { ZipError, listEntries, readEntry } = require('./zip');

class F1RViewError extends Error {}

const DEFAULT_LIMITS = {
  maxFileBytes: 2 ** 31,
  maxTotalUncompressed: 2 ** 32,
  maxMembers: 200000,
  maxManifestBytes: 64 * 2 ** 20,
};
const ZIP_MAGIC = Buffer.from([0x50, 0x4b, 0x03, 0x04]);

function readF1R(buf, { verify = true, limits = {} } = {}) {
  const lim = { ...DEFAULT_LIMITS, ...limits };
  if (buf.length > lim.maxFileBytes) {
    throw new F1RViewError(`File is ${buf.length} bytes, over the ${lim.maxFileBytes}-byte limit.`);
  }
  if (buf.subarray(0, 4).equals(ZIP_MAGIC)) return readV2(buf, verify, lim);
  return readJson(buf);
}

function readV2(buf, verify, lim) {
  let entries;
  let manifest;
  try {
    entries = listEntries(buf, { maxMembers: lim.maxMembers });
    const entry = entries.get('manifest.json');
    if (!entry) throw new F1RViewError('This ZIP has no manifest.json, so it is not an f1r.v2 file.');
    if (entry.size > lim.maxManifestBytes) throw new F1RViewError('manifest.json is over the size limit.');
    manifest = JSON.parse(readEntry(buf, entry).toString('utf8'));
  } catch (err) {
    if (err instanceof F1RViewError) throw err;
    if (err instanceof ZipError) throw new F1RViewError(`Not a valid ZIP package: ${err.message}`);
    throw new F1RViewError(`manifest.json is not valid JSON: ${err.message}`);
  }
  if (manifest === null || typeof manifest !== 'object' || Array.isArray(manifest)) {
    throw new F1RViewError('manifest.json must be a JSON object.');
  }
  if (manifest.format_version !== 'f1r.v2') {
    throw new F1RViewError(`Unsupported format version ${JSON.stringify(manifest.format_version)}; `
      + 'this viewer reads "f1r.v2" packages and f1r.v1 JSON.');
  }
  const parts = Array.isArray(manifest.parts) ? manifest.parts : [];
  const total = parts.reduce((sum, part) => sum + (Number(part.size) || 0), 0);
  if (total > lim.maxTotalUncompressed) {
    throw new F1RViewError(`Parts total ${total} bytes, over the ${lim.maxTotalUncompressed}-byte limit.`);
  }
  const listed = new Set(parts.map((part) => part.path));
  const unlisted = [...entries.keys()].filter((name) => name !== 'manifest.json' && !listed.has(name));
  const summary = summarise(manifest, buf.length, total);
  summary.unlisted = unlisted;
  return { kind: 'v2', summary, integrity: verify ? verifyParts(buf, entries, parts) : null };
}

function verifyParts(buf, entries, parts) {
  const failed = [];
  for (const part of parts) {
    const entry = entries.get(part.path);
    try {
      if (!entry || entry.size !== part.size) throw new Error('missing or wrong size');
      const digest = crypto.createHash('sha256').update(readEntry(buf, entry)).digest('hex');
      if (digest !== part.sha256) throw new Error('hash mismatch');
    } catch {
      failed.push(String(part.path));
    }
  }
  return { checked: parts.length, failed };
}

const list = (value) => (Array.isArray(value) ? value : []);
const obj = (value) => (value && typeof value === 'object' && !Array.isArray(value) ? value : {});

function summarise(m, fileBytes, uncompressedBytes) {
  const provenance = obj(m.provenance);
  return {
    formatVersion: m.format_version,
    formatRevision: m.format_revision,
    storageProfile: m.storage_profile,
    documentId: m.document_id,
    exportedAt: m.exported_at,
    creator: obj(m.creator),
    event: obj(m.event),
    scope: m.scope,
    dataKind: provenance.data_kind ?? 'unknown',
    provenance: {
      sources: list(provenance.sources),
      processing: list(provenance.processing),
      dataTerms: provenance.data_terms ?? null,
      limitations: list(provenance.limitations),
    },
    extensions: Object.keys(obj(m.extensions)),
    partCount: list(m.parts).length,
    fileBytes,
    uncompressedBytes,
    sessions: list(m.sessions).map((s) => {
      const scheduled = obj(s.scheduled_session);
      const weather = s.weather ? obj(s.weather) : null;
      return {
        id: s.session_id,
        type: scheduled.session_type,
        number: scheduled.session_number,
        scheduledStart: scheduled.scheduled_start ?? null,
        eventName: s.event_name,
        circuit: s.circuit_name,
        country: s.country_name,
        durationSeconds: s.duration_seconds,
        lapCount: s.lap_count ?? null,
        availableData: list(s.available_data),
        warnings: list(s.timing_warnings),
        circuitUnavailableReason: s.circuit_unavailable_reason ?? null,
        weatherSamples: weather ? weather.sample_count : 0,
        tables: Object.keys(obj(s.tables)),
        hasGeometry: Boolean(s.geometry),
        bounds: obj(s.coordinates).bounds ?? null,
        drivers: list(s.drivers).map((d) => ({
          id: d.driver_id,
          code: d.driver_code,
          name: d.driver_name,
          team: d.team_name,
          colour: d.team_colour ?? null,
          number: d.driver_number,
          grid: d.grid_position ?? null,
          pitLaneStart: d.pit_lane_start === true,
          didNotStart: d.did_not_start === true,
          samples: d.sample_count,
          channels: Object.keys(obj(d.channels)),
          tables: Object.keys(obj(d.tables)),
        })),
      };
    }),
  };
}

function readJson(buf) {
  let payload;
  try {
    payload = JSON.parse(buf.toString('utf8').replace(/^﻿/, ''));
  } catch {
    throw new F1RViewError('This file is neither an f1r.v2 ZIP package nor f1r.v1 JSON.');
  }
  const version = payload && typeof payload === 'object' ? payload.format_version : undefined;
  if (version === 'f1r.v2') {
    throw new F1RViewError('This file says it is f1r.v2 but is JSON. f1r.v2 files are ZIP packages.');
  }
  if (version !== 'f1r.v1') {
    throw new F1RViewError(`Unsupported format version ${JSON.stringify(version)}.`);
  }
  const race = obj(payload.race_metadata);
  return {
    kind: 'v1',
    integrity: null,
    summary: {
      formatVersion: version,
      raceName: race.race_name,
      season: race.season,
      roundNumber: race.round_number,
      sessionType: race.session_type,
      circuit: obj(payload.circuit).circuit_name,
      driverCount: list(payload.drivers).length,
      sampleCount: list(payload.samples).length,
    },
  };
}

module.exports = { readF1R, F1RViewError, DEFAULT_LIMITS };
