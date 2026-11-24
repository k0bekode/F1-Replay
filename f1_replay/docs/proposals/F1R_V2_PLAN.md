# F1R v2 evaluation and delivery plan

Status: proposed work, 24 November 2026. The inventory and draft contract are documentation deliverables; the experiment, implementation and release gates below have not run.

Read [the draft contract](F1R_V2_DRAFT.md) and [field inventory](F1R_FIELD_INVENTORY.md) first.

## Decision and evidence

Keep `.f1r` as the native portable snapshot. Prefer complete JSON for the current materialized-replay application unless equal-fidelity measurements establish a reason to choose ZIP+JSON or SQLite before v2 freezes. Choose one v2 writer. Keep CSV as a separate analysis export and PostgreSQL as the managed library.

JSON and SQLite were each argued for and critiqued against the same criteria. Neither came out clearly ahead before measurement, which is why the choice waits for the encoding experiment below.

| Criterion | JSON | SQLite |
| --- | --- | --- |
| Fit with the current loader | Smaller change; existing fixtures stay readable | Adds a second relational representation beside PostgreSQL |
| Implementation effort | Lower | Higher: schema inspection and validation of untrusted database files |
| Reading part of a file | Whole document must be parsed | Metadata preview and selective reads without parsing everything |
| Performance | Whole-document parsing and object copies | Better potential, unproven until measured |
| Portability and correctness | Comparable | Comparable |

Neither SQLite indexes nor ZIP compression remove the current complete `LoadedWeekendReplay` object or the worker's serialized handoff, so their performance benefits are limited until playback itself changes.

## Work packages and completion gates

| Step | Deliverable | Complete when |
| --- | --- | --- |
| 1. Inventory and contract | Field dispositions, time/coordinate definitions, compatibility policy | Every persisted source field has an explicit disposition; freeze blockers are visible. |
| 2. Evaluation corpus and budgets | Equivalent small/race/weekend/stress datasets; target machine and limits | Corpus is reproducible, provenance labelled, and budgets recorded before measurements. |
| 3. Encoding experiment | JSON, ZIP+JSON and SQLite comparison | Same fidelity and validation, end-to-end and decoder metrics reported; one encoding selected. |
| 4. Codec and legacy boundary | Separate document representation, schema, versioned readers and one writer | Strict validation, extension policy, atomic export and v1 limitations tested. |
| 5. Replay fidelity | Nested-field and controller-frame tests | Meaningful replay state survives all applicable test cases. |
| 6. User workflow | Open/preview/export, capability disclosure, separate library import | Offline use works from the packaged application without scripting. |
| 7. Interoperability and release | CSV export, published specification/examples and release notes | CSV meaning is documented; supported OS builds pass agreed checks; no unresolved freeze blocker. |

No mutable replay editor, lazy controller rewrite, new provider integration, mandatory Parquet dependency or proprietary binary format is included automatically. Resource failures may justify a separate active-session/windowed-loading proposal.

## Evaluation protocol

Use deterministic synthetic edge cases and legitimately available prepared sessions. Do not download or redistribute a large real corpus merely to run this experiment. Retain source provenance and label generated data. Existing `export_full.py` is synthetic and cannot establish real full-race correctness.

Corpus requirements:

- Tiny inspectable fixture with explicit null/false/zero distinctions.
- Full race with every existing channel and event type populated where available.
- Ordered qualifying/sprint/race weekend, including a weekend without a sprint.
- Pit-lane start, DNS, retirement, incomplete pit visit and equal-time events.
- Telemetry gaps, mixed available/unavailable channels, weather and rotated geometry.
- Clearly synthetic larger case using the same field structure, plus malformed-input fixtures.

Record hardware, OS, Python/library versions, application commit plus dirty-file state, storage device, dataset checksum, counts, durations, channel coverage and encoding settings. Identify cache state. Do not compare a warm SQLite read with a cold JSON read without labelling the difference.

Before timings, populate this budget sheet from the intended minimum supported machine. These are deliberately unset, not invented performance promises:

| Budget | Value to establish | Reason |
| --- | --- | --- |
| Target RAM/available RAM | Pending | Maximum combined UI/worker memory must leave OS headroom. |
| Preview latency | Pending | User can inspect identity/capabilities without a confusing wait. |
| Full race/weekend open latency | Pending, separately | Define tolerable waiting for representative data. |
| Export latency | Pending | Includes validation and safe destination replacement. |
| Cancellation response | Pending | Measured during parsing, validation and handoff. |
| File size/transfer constraint | Pending or explicitly not a requirement | Compression needs an actual purpose. |

Use at least five repetitions per case/encoding, report median and maximum and raw measurements; do not claim population percentiles from a tiny sample. Run separately to avoid interference. Measure file bytes, preview time, full-open/export time and peak combined process memory. Include source-to-document conversion, validation, object construction, worker handoff and time to first playable frame. Report decoder-only measurements separately.

For selective-session tests, count both bytes read and decoded objects. A SQLite query is not an end-to-end selective-loading feature if all sessions are materialized afterwards. For compression, report expanded bytes and parsing memory as well as compressed bytes. No lossy rounding/downsampling is allowed in a fidelity comparison.

Selection:

1. Candidates failing fidelity, compatibility or bounded-failure requirements are ineligible regardless of speed.
2. If JSON meets all established budgets, retain it unless another candidate demonstrates a concrete required workflow benefit sufficient to justify its cost.
3. If size is the only failing budget and ZIP+JSON meets it, select that single package encoding.
4. If metadata/selected-session access or parsing overhead justifies SQLite and it meets all gates, select SQLite. Do not count hypothetical lazy-playback benefits.
5. If every candidate fails due to full-object playback memory, report that as an application architecture issue; revise scope before freezing the format.

Publish a decision record with measured results, rejected alternatives and remaining limits. Do not announce an inevitable later SQLite migration.

## Proposed code boundaries

Existing entry points stay discoverable: `export/f1r_export.py` and `importers/f1r_importer.py`. Introduce an explicit file-document conversion layer rather than recursive serialization of arbitrary dataclasses. Keep format parsing/version dispatch separate from shared replay semantic checks. Evaluate reuse of `database/payload_contract.py` rules without importing database persistence behaviour into file opening.

The existing `schemas/f1r.schema.json` remains the v1 contract. Place any eventual v2 schema beside it under a distinct name and test which reader uses which schema. Do not replace v1's schema silently. Draft schema creation follows resolution of the draft's blockers; documentation alone does not enforce validation.

Add a legacy conversion path, typed error categories and atomic writer. UI file loading should use a cancellable worker and publish only a validated complete result. The UI must not assume a file's provider is FastF1 or that opening it implies downloading/saving. Metadata preview is not full validation and must be labelled accordingly.

## Acceptance matrix

| Area | Required evidence |
| --- | --- |
| Identity and sessions | All sessions retained, order/type/number correct; bare-session export requires event context. |
| Portable values | Every preserved inventory field round-trips, including nullable channels, timing freshness, flags and provenance. |
| Geometry | Original/rotated frames respected; point/vector shapes and coordinates preserved; no double rotation. |
| Playback | Compare controller frames before/after at start, seeks, pit/retirement/flag/sector events and session transitions. |
| Rendering | Targeted track and driver display checks; do not infer rendering equivalence from object construction alone. |
| Invalid content | Unknown versions/features, duplicate IDs/keys/timestamps where prohibited, bad references, NaN/infinity, invalid metadata and resource limits fail with locations. |
| Legitimate edge cases | Simultaneous events, DNS without samples, unknown channels, zero values, partial pits and qualifying-only files remain valid. |
| Legacy | Real v1 fixtures open with limitations; no guessed recovery, source rewriting or future-version fallback. |
| Writing | Cancel/failure preserves old destination; successful output fully reloads; no temporary-file leakage. |
| Offline workflow | Packaged app opens without provider calls or PostgreSQL; missing optional assets degrade gracefully. |
| Extensions | Unknown optional content retained or lossy re-export explicitly blocked/disclosed. |
| CSV | Channel units, time origin, null representation and export scope documented; it is not advertised as full replay backup. |

Use complete portable-field comparisons and selected behavioural assertions. A test that merely mirrors a serialization dictionary is insufficient. Hashes can aid regression checking but do not replace domain assertions or establish authorship.

## Research supporting the decision

Sources reviewed during the 24 November 2026 discussion; these are product/documentation comparisons, not customer interviews or adoption estimates.

- [AiM RaceStudio analysis](https://www.aim-sportline.com/docs/racestudio3/manual/html/analysis.html): distinguishes imported sessions, database operations, previews and exports. Supports separate file/library responsibilities.
- [RaceChrono](https://racechrono.com/): synchronized analysis with CSV/VBO and other exports. Supports interoperable analysis output alongside native workflows.
- [Library of Congress dataset guidance](https://loc.gov/preservation/resources/rfs/data.html): completeness, precision, schemas, provenance, self-contained data and open formats. Does not establish a universal JSON/SQLite winner.
- [SQLite application files](https://www.sqlite.org/appfileformat.html): portable single-file documents and selective querying. [Security](https://www.sqlite.org/security.html), [foreign keys](https://www.sqlite.org/foreignkeys.html), [STRICT tables](https://www.sqlite.org/stricttables.html) and [WAL](https://www.sqlite.org/wal.html) qualify the implementation obligations.
- [Python 3.12 ZIP](https://docs.python.org/3.12/library/zipfile.html): compatible compression and decompression limits matter; compression is not automatic streaming.
- [Frictionless package descriptor](https://specs.frictionlessdata.io/data-package/) and [security guidance](https://specs.frictionlessdata.io/security/): useful manifest/provenance patterns; external paths and URLs require restrictions. This does not make F1R a Frictionless-conforming package.
- [Parquet layout](https://parquet.apache.org/docs/file-format/): analytical column storage; a possible future export, not a definition of replay semantics.
- [MCAP specification](https://mcap.dev/spec): timestamped schemas/channels, chunks and indexes; reconsider if live recording/windowed stream playback becomes a requirement.
- [ASAM MDF](https://www.asam.net/standards/detail/mdf/): useful measurement/time/channel concepts; adoption is outside current scope without an automotive-tool interoperability requirement.
- [FastF1 accuracy guidance](https://raw.githubusercontent.com/theOehrly/Fast-F1/main/docs/data_reference/howto_accurate_calculations.rst): different source time bases and interpolation affect analysis, motivating provenance and explicit clocks.

## Current completion receipt

Completed: source-field inventory, draft contract, evaluation protocol and phased acceptance plan. Not completed: benchmark budgets/results, frozen encoding, executable v2 schema/codec, UI integration, CSV implementation or release. Existing production behaviour remains v1.
