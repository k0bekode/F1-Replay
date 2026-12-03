'use strict';

// Minimal read-only ZIP reader (stored and DEFLATE, ZIP64), using only Node built-ins.

const zlib = require('node:zlib');

class ZipError extends Error {}

const SIG_EOCD = 0x06054b50;
const SIG_ZIP64_LOCATOR = 0x07064b50;
const SIG_ZIP64_EOCD = 0x06064b50;
const SIG_CENTRAL = 0x02014b50;
const SIG_LOCAL = 0x04034b50;
const MAX32 = 0xffffffff;

function u64(buf, offset) {
  const value = buf.readBigUInt64LE(offset);
  if (value > BigInt(Number.MAX_SAFE_INTEGER)) throw new ZipError('ZIP64 value too large');
  return Number(value);
}

function findEndRecord(buf) {
  const stop = Math.max(0, buf.length - 22 - 0xffff);
  for (let i = buf.length - 22; i >= stop; i -= 1) {
    if (buf.readUInt32LE(i) === SIG_EOCD) return i;
  }
  throw new ZipError('not a valid ZIP package (no end-of-archive record)');
}

function safeName(name) {
  return name.length > 0 && !name.startsWith('/') && !name.includes('\\') && !name.includes(':')
    && name.split('/').every((part) => part !== '' && part !== '.' && part !== '..');
}

/** List entries from the central directory. Throws ZipError on malformed archives. */
function listEntries(buf, { maxMembers = 200000 } = {}) {
  if (buf.length < 22) throw new ZipError('not a valid ZIP package (too short)');
  const eocd = findEndRecord(buf);
  let count = buf.readUInt16LE(eocd + 10);
  let cdOffset = buf.readUInt32LE(eocd + 16);
  if (count === 0xffff || cdOffset === MAX32) {
    const locator = eocd - 20;
    if (locator < 0 || buf.readUInt32LE(locator) !== SIG_ZIP64_LOCATOR) {
      throw new ZipError('not a valid ZIP package (missing ZIP64 locator)');
    }
    const record = u64(buf, locator + 8);
    if (record + 56 > buf.length || buf.readUInt32LE(record) !== SIG_ZIP64_EOCD) {
      throw new ZipError('not a valid ZIP package (bad ZIP64 record)');
    }
    count = u64(buf, record + 32);
    cdOffset = u64(buf, record + 48);
  }
  if (count > maxMembers) throw new ZipError(`${count} members exceeds the limit of ${maxMembers}`);
  const entries = new Map();
  let p = cdOffset;
  for (let i = 0; i < count; i += 1) {
    if (p + 46 > buf.length || buf.readUInt32LE(p) !== SIG_CENTRAL) {
      throw new ZipError('not a valid ZIP package (bad central directory)');
    }
    const flags = buf.readUInt16LE(p + 8);
    const method = buf.readUInt16LE(p + 10);
    let compressedSize = buf.readUInt32LE(p + 20);
    let size = buf.readUInt32LE(p + 24);
    const nameLen = buf.readUInt16LE(p + 28);
    const extraLen = buf.readUInt16LE(p + 30);
    const commentLen = buf.readUInt16LE(p + 32);
    let localOffset = buf.readUInt32LE(p + 42);
    const name = buf.toString('utf8', p + 46, p + 46 + nameLen);
    let e = p + 46 + nameLen;
    const extraEnd = e + extraLen;
    while (e + 4 <= extraEnd) {
      const id = buf.readUInt16LE(e);
      const len = buf.readUInt16LE(e + 2);
      if (id === 0x0001) {
        let q = e + 4;
        if (size === MAX32) { size = u64(buf, q); q += 8; }
        if (compressedSize === MAX32) { compressedSize = u64(buf, q); q += 8; }
        if (localOffset === MAX32) { localOffset = u64(buf, q); }
      }
      e += 4 + len;
    }
    if (!safeName(name)) throw new ZipError(`unsafe member name ${JSON.stringify(name)}`);
    if (entries.has(name)) throw new ZipError(`duplicate member ${JSON.stringify(name)}`);
    if (flags & 0x1) throw new ZipError(`encrypted member ${JSON.stringify(name)}`);
    if (method !== 0 && method !== 8) throw new ZipError(`unsupported compression in ${name}`);
    entries.set(name, { name, method, compressedSize, size, localOffset });
    p = extraEnd + commentLen;
  }
  return entries;
}

/** Return one member's uncompressed bytes, never more than its declared size. */
function readEntry(buf, entry) {
  const p = entry.localOffset;
  if (p + 30 > buf.length || buf.readUInt32LE(p) !== SIG_LOCAL) {
    throw new ZipError(`bad local header for ${entry.name}`);
  }
  const start = p + 30 + buf.readUInt16LE(p + 26) + buf.readUInt16LE(p + 28);
  const end = start + entry.compressedSize;
  if (end > buf.length) throw new ZipError(`member ${entry.name} is truncated`);
  const raw = buf.subarray(start, end);
  let data;
  try {
    data = entry.method === 0 ? Buffer.from(raw)
      : zlib.inflateRawSync(raw, { maxOutputLength: Math.max(1, entry.size) });
  } catch (err) {
    throw new ZipError(`member ${entry.name} is corrupt: ${err.message}`);
  }
  if (data.length !== entry.size) throw new ZipError(`member ${entry.name} has the wrong size`);
  return data;
}

module.exports = { ZipError, listEntries, readEntry };
