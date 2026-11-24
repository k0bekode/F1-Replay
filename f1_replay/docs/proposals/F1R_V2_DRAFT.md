# F1R v2 — draft portable replay contract

Status: **design draft, not implemented or frozen**. Prepared 24 November 2026 after a review of the current `.f1r` code and a comparison of JSON, ZIP+JSON and SQLite encodings. The existing importer/exporter still implement `f1r.v1`; this document does not change that behaviour. It covers the field inventory and draft specification only. Container measurements and implementation remain outstanding.

Companion documents:

- [Field preservation inventory](F1R_FIELD_INVENTORY.md)
- [Evaluation and implementation plan](F1R_V2_PLAN.md)
- [Current export capabilities](../../F1_REPLAY_EXPORT_CAPABILITIES.md)

## 1. Purpose and boundaries

An F1R document preserves the declared replay data and context needed to reopen its included sessions offline, without the original provider connection or a PostgreSQL installation. It is a snapshot of prepared replay data, not a claim to contain untouched provider telemetry, a database backup, or an editable race simulator.

The default candidate encoding is UTF-8 JSON. ZIP+JSON and SQLite must be compared under the plan before the public v2 encoding freezes. Only one native v2 encoding will be published. All three would implement the same semantic contract. This draft's paths describe JSON objects; they do not promise a released JSON schema yet.

The scope is replay data and circuit rendering. Fonts, videos, team artwork and GLB cars remain application assets. Missing optional artwork must not prevent data playback. Pixel-identical output across application versions is not promised. No absolute asset paths, credentials, executable scripts, pickle payloads or automatically fetched resource URLs belong in the document.

PostgreSQL remains the managed library; internal caches remain rebuildable implementation details; CSV is a separate analysis export. Opening an F1R file does not grant permission to save it in PostgreSQL or download missing data.

## 2. Vocabulary and compatibility

MUST, MUST NOT and SHOULD describe proposed requirements for an eventual conforming implementation, not current behaviour.

- The proposed identifier is `f1r.v2`, distinct from the application version.
- `format_revision` begins at 0 and identifies additive revisions within this major format. An unknown revision is acceptable only when the required features are understood and structural/extension rules remain satisfied.
- `required_features` is an array of unique, documented feature identifiers. Unknown required features MUST fail before playback.
- Unknown major versions MUST fail explicitly. Prefix matching is insufficient.
- Core objects are closed to unknown fields. Forward-compatible additions use a bounded, namespaced `extensions` object, or a revised documented core schema with a compatibility decision. An older reader MUST NOT silently discard unfamiliar core fields.
- Unknown optional extensions may be preserved as inert JSON values within limits. If the application cannot retain them through re-export, it MUST refuse a claimed lossless export and offer an explicitly lossy export with a disclosure.
- A schema bundled with the application is authoritative. A file cannot choose a remote schema to fetch or override validation.

## 3. Document layout

| Root field | Proposed type | Requirement |
| --- | --- | --- |
| `format_version` | string | Exactly `f1r.v2`. |
| `format_revision` | integer | Nonnegative; initial value 0. |
| `required_features` | string array | Unique feature identifiers; initially empty for the base profile. |
| `document_id` | string | UUID assigned to this exported snapshot; not a provider event ID. |
| `creator` | object | `application` and `application_version`, both nonempty strings. |
| `exported_at` | string | Explicit-offset ISO 8601 datetime; writers use UTC. |
| `event` | object | `season` integer >= 1950, `round_number` integer >= 1, `event_name` nonempty string. No guessed identity. |
| `scope` | string | Existing scope enum value consistent with included sessions. |
| `provenance` | object | Defined below; no account identifiers or local paths. |
| `sessions` | array | Nonempty ordered session documents. Every included session is retained. |
| `user_state` | object or null | Optional viewing preferences, absent by default on export. |
| `extensions` | object | Optional bounded namespaced values, empty by default. |

`sessions[]` contains `session_id`, `scheduled_session`, `source_identity`, `event_name`, `duration_seconds`, `lap_count`, `available_data`, `capabilities`, `timebase`, `coordinates`, `drivers`, `circuit_name`, `country_name`, `circuit_geometry`, `circuit_unavailable_reason`, `timing_warnings`, `weather_samples`, `race_control_events`, `track_status_events`, and `session_status_events`.

Except for new metadata defined here, nested fields and their source types are enumerated in the inventory. Required nullable fields are written as `null`; required arrays are written even when empty. Empty arrays do not by themselves establish whether a dataset was unavailable or contained no events.

### Identity and ordering

- `session_id` is a document-local unique opaque string. Session array order is playback order; do not reorder it during export/import.
- `scheduled_session` retains `session_type`, `session_number` and `scheduled_start`. Session types currently supported are `race`, `qualifying` and `sprint`. Unknown types are errors, not races.
- `source_identity` is null when unavailable, otherwise contains the fields of `SessionKey`. Its season, round and session type MUST match the containing event/session. The file MUST NOT claim `fastf1` merely because the application usually uses it.
- Each driver record adds a session-local unique `driver_id`. The current driver code may seed this identifier, but it is not a globally permanent person ID. Preserve driver codes and racing numbers separately as strings; do not enforce a three-character code without checking actual sources and fixtures.
- Samples and driver-owned events are nested under their driver, so they do not repeat driver IDs in every row. Future cross-driver references MUST resolve within the session.
- `scope` uses `main_race_only`, `qualifying_only`, `sprint_only` or `full_race`. Single-kind scopes require the corresponding single session. `full_race` describes the stored ordered playlist, not a claim that every session in the real weekend is available; omissions must be disclosed in provenance/coverage.
- Session event names MUST agree with the root event. If real sources require aliases, preserve aliases in provenance rather than silently choosing inconsistent identities.

## 4. Values, precision and time

JSON numeric values MUST be finite, with booleans rejected where numbers are required. Writers use strict JSON (`allow_nan=False` or equivalent); readers reject nonstandard constants, duplicate keys and numeric overflow to infinity. Decimal serialization must round-trip supported binary64 values without deliberate rounding. Integer fields remain integers. Text uses UTF-8.

Null means unknown/unavailable. Zero, false, an empty array and null are different values. Export MUST NOT replace missing speed/coordinates with zero or missing positions/laps with one. Preserve `position_estimated`; false alone is not proof that a sample is raw or accurately measured.

Each session's `timebase` contains:

| Field | Type | Meaning |
| --- | --- | --- |
| `unit` | string | `seconds`. |
| `basis` | string | `prepared_session_clock`. All stored sample/event timestamps use this clock. |
| `origin_description` | string | Nonempty factual description, including unknown source relationship if necessary. |
| `origin_utc` | string or null | UTC instant corresponding to replay t=0, only when known. Scheduled start is not a substitute. |
| `session_origin_seconds` | number | Preserve the current model's offset. |
| `source_clock` | string or null | Name/definition of the clock to which that offset relates. Null if not established. |
| `minimum_timestamp` | number | Earliest supported stored timestamp, <= 0; initial application profile requires 0. |

The provider composer currently normalizes timestamps using a session origin. Before freezing, verify the exact source-clock definition and test it; storing an offset without its basis is insufficient for cross-provider synchronization.

The initial adapter supports nonnegative prepared timestamps because current timing models require them. If a source contains negative/pre-start records that the adapter cannot represent, export/import MUST fail with an explicit unsupported-timeline explanation; it MUST NOT clip, shift or discard them silently. Supporting another timeline profile needs an adapter and declared feature.

Driver sample timestamps MUST be strictly increasing and within the declared duration. Event lists are nondecreasing and preserve input order for simultaneous events; equal event timestamps are legitimate. Do not apply the sample uniqueness rule indiscriminately to race-control messages or weather. Separate record lists have no implied ordering relative to one another at equal timestamps; preserve the controller's documented event precedence and test it.

Duration is finite and nonnegative. Zero-duration fixtures are valid if their records fit at t=0. The pre-freeze corpus must resolve whether provider events outside playback duration are retained as explicit context or rejected; no adapter may silently trim them. Lap counts are nullable and must not be described as planned race distance when they are derived from observed laps.

Timing gaps such as `+1 LAP` remain strings. `position_timestamp` retains freshness independently of the timing-update timestamp. Lap and sector record eligibility flags, partial pit boundaries and `observed_until` MUST survive; reconstructing plausible events from samples is not equivalent preservation.

## 5. Channels and capabilities

Preserve all current sample fields, with their existing nullable types. Add no new physical upper limits without source evidence. At minimum reject negative speed/RPM, throttle outside 0..100, invalid positions outside the participant count and invalid positive lap numbers. Explicitly specify source encodings for gear and DRS before freezing; do not interpret an arbitrary DRS integer as a boolean. Pit-lane start and DNS are separate from grid position.

Each `capabilities` entry has `name`, `state` (`available`, `partial`, `unavailable`, `unknown`) and nullable `reason`. Base names are `position`, `telemetry`, `timing`, `tyres`, `weather`, `race_control`, `track_status`, `session_status`, and `geometry`. Base entries are always present. Their descriptions MUST distinguish usable prepared data from raw provider availability.

Preserve the original `available_data` labels as source evidence, but do not use them alone as proof that every channel or driver has data. For example, existing `messages` maps to the `race_control` capability. Add per-driver/channel availability summaries when required to distinguish partial coverage. Unknown labels are retained as source labels and do not enable unknown features.

A participant with no telemetry may be valid (for example DNS). An entirely non-playable file must be identified during preview; metadata-only documents are outside the initial playback profile and must not be reported as ready to replay.

## 6. Coordinates and geometry

`coordinates` contains `frame_id`, `unit`, nullable `metres_per_unit`, `axis_description`, and nullable `bounds` (`min_x`, `max_x`, `min_y`, `max_y`). Unknown units are labelled `provider_units_unknown`; do not assume metres. A supplied scale must be finite and positive. Bounds, if supplied, use the same frame as driver samples and have min < max on both axes. Finite non-null sample coordinates must respect those bounds; off-track movement is not itself invalid.

Preserve all fields of `CircuitGeometry` for the initial fidelity profile, including already-generated arrays. Store arrays as ordered numeric arrays, not pickles. `source_points` remain in the original world frame; the current generated centre/edges and corner points are already rotated. Do not rotate them again on import. Tangent/normal vectors are dimensionless; widths and cumulative distances use the geometry's coordinate units.

The geometry object adds `generation` metadata with nullable `algorithm` and `version`. Preserve unknown values as unknown; do not invent the current algorithm version for a previously generated object. Restoring stored arrays avoids introducing differences from running a newer geometry algorithm. A smaller regenerate-on-open profile may be evaluated later with an explicit compatibility promise.

Validation checks shapes (N x 2 point/vector arrays, matching generated-array lengths, N distances, two-element origins/corner points), finite values, positive width, nondecreasing distances, and consistent source/render frames. Geometry can be null, accompanied by its existing unavailability reason and capability state. Missing geometry must not be replaced by a fabricated circuit.

Optional legacy `Circuit` information may be retained under `circuit_metadata`; it must not substitute for geometry. Its identity must be labelled document/provider/local as appropriate rather than copying an unexplained database primary key.

## 7. Provenance, corrections and user state

`provenance` includes `data_kind` (`recorded`, `synthetic`, `mixed`, `unknown`), source descriptions, nullable provider/library versions, a processing history, coverage limitations and quality warnings. Sources may have informational URLs but readers never fetch them automatically. The source library's software licence is not automatically a licence to redistribute its data; record known data terms without inventing permission.

Existing loaded objects do not carry all of this information. Export callers must supply available provenance explicitly; missing facts remain unknown. Synthetic export scripts must identify their output as synthetic regardless of the real-event labels used in demonstrations.

Export uses the effective replay values supplied by the caller, including applied corrections. A local overlay revision number is not portable correction history. Record known processing/correction provenance separately; do not claim a full correction audit where only effective values are available. Never copy database connection details or filesystem paths into warnings.

`user_state`, when explicitly included, is keyed by document session IDs and may contain resume position, driver ID and speed. Validate bounds and references. Import does not automatically resume unless the user chooses it. Viewing state is excluded from replay-content equivalence comparisons.

## 8. Safe loading and writing

Before release, publish tested reader limits for file bytes, expanded bytes, session/driver/sample counts, string lengths, nesting, extension bytes and maximum reported validation errors. Limits are reader policy, not attacker-controlled metadata. Cancellation must work between bounded work units. Exceeding limits gives a clear error and leaves existing state intact.

- JSON: bounded input, strict parsing, then schema and domain validation. Validate before constructing playback objects.
- ZIP candidate: fixed permitted members, no extraction to arbitrary paths, no duplicate member names, no external URLs, bounded actual decompression and supported compression methods only. Prefer DEFLATE for Python 3.12 compatibility. A manifest describes member names, byte lengths and SHA-256 digests. Digests detect corruption, not authorship.
- SQLite candidate: open foreign documents read-only, inspect expected schema, disable extensions and trusted schema, use fixed queries and bounded work. Foreign files cannot be trusted to contain constraints. Apply the same semantic validation. Export a closed standalone database without required WAL sidecars.

Exports validate their content, write a temporary sibling, flush/close it, and atomically replace the destination where supported. Failed writes preserve the previous destination and report failure. Do not promise power-loss durability on every filesystem solely from using rename.

Errors distinguish unsupported version/feature, malformed structure, invalid replay content, resource limit, I/O failure and cancellation, with a path such as `sessions[0].drivers[2].samples[14].timestamp`. Reading never modifies the original.

## 9. Legacy v1 adapter

Retain a dedicated `f1r.v1` reader. Do not treat future `f1r.*` strings as v1. Preserve original files and convert only through explicit export to a new document.

The adapter discloses missing channels, events and geometry. It cannot recover sessions dropped by the v1 writer, repair invented event identity reliably, or distinguish fabricated zeros from genuine zeros. It MUST NOT blanket-convert zeros to null. Supplied invalid metadata fails clearly; required missing identity needs explicit correction outside ordinary loading.

Do not map a qualifying/sprint session to race-only scope. Preserve valid metadata, reconstruct only fields supported by stored evidence and mark provenance/quality as unknown where v1 cannot establish them. Legacy omission of an estimated flag is not evidence of measured accuracy. This requires file-level quality metadata even if the current model uses a boolean default internally.

## 10. Freeze blockers and evidence

This draft is not ready for a production writer until:

1. Source clock, coordinate units/rotation and event-duration boundary policies are verified against representative prepared sessions.
2. Field inventory and schema agree, including enum/null/default rules and extension retention.
3. The evaluation plan chooses a single encoding and tested resource limits.
4. Complete portable round trips and key controller-frame comparisons pass.
5. Legacy, malformed-input, cancellation and failed-write preservation tests pass.

No benchmark result, JSON Schema implementation, v2 reader/writer, or UI support is claimed by this document.
