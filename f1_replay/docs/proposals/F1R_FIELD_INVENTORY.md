# F1R field preservation inventory

Status: **draft design inventory, not implemented serialization**. Source snapshot read on 24 November 2026. This table was extracted from annotated source fields using Python AST and assigned explicit dispositions; no application imports or provider calls were needed.

[Draft contract](F1R_V2_DRAFT.md) | [Evaluation and delivery plan](F1R_V2_PLAN.md)

## Reading the inventory

`Preserve` means preserve the value and ordering in the portable document. `Map` means retain the meaning at a different explicit path. `Optional` means retain only when provided or explicitly selected. `Exclude` means local operational state. `Derived` means reconstruct from preserved inputs rather than serialize a presentation object. Python type spellings identify current inputs; the draft adds stricter JSON/domain rules, and a final schema remains to be written.

Nullable fields must preserve null. Tuples become ordered arrays. NumPy arrays become numeric arrays with documented shape; no class names or executable serialization enter the file. Document paths are conceptual JSON paths, not filesystem locations. Nested objects follow their own table rather than arbitrary dataclass recursion.

All fields in the loaded replay object graph, its schedule, timing records and geometry are covered below. `SessionKey` is acquisition identity that callers must supply when known; it cannot always be recovered from the loaded replay. `Circuit` is optional legacy/export input, not a substitute for renderable geometry. Derived timing/view objects are explicitly distinguished.

## LoadedWeekendReplay

Source: [models/replay_loading.py](../../src/f1_replay/models/replay_loading.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `plan` | `WeekendReplayPlan` | Map | Root event/scope plus ordered session schedule; see WeekendReplayPlan. |
| `sessions` | `tuple[LoadedReplaySession, ...]` | Preserve | sessions[] (all, in original order) |
| `storage_warnings` | `tuple[str, ...]` | Exclude | Local save-operation outcomes. Separately preserve genuine data-quality limitations in provenance. |

## LoadedReplaySession

Source: [models/replay_loading.py](../../src/f1_replay/models/replay_loading.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `scheduled_session` | `ReplaySession` | Preserve | `sessions[].scheduled_session` |
| `event_name` | `str` | Preserve | `sessions[].event_name` |
| `drivers` | `tuple[DriverReplaySeries, ...]` | Preserve | `sessions[].drivers` |
| `duration_seconds` | `float` | Preserve | `sessions[].duration_seconds` |
| `lap_count` | `int \| None` | Preserve | `sessions[].lap_count` Observed maximum in current composer; do not relabel as planned race distance. |
| `available_data` | `tuple[str, ...]` | Preserve | `sessions[].available_data` Preserve source labels; add independently validated capabilities. |
| `circuit_name` | `str` | Preserve | `sessions[].circuit_name` |
| `country_name` | `str` | Preserve | `sessions[].country_name` |
| `weather_samples` | `tuple[WeatherReplaySample, ...]` | Preserve | `sessions[].weather_samples` |
| `race_control_events` | `tuple[RaceControlReplayEvent, ...]` | Preserve | `sessions[].race_control_events` |
| `track_status_events` | `tuple[TrackStatusReplayEvent, ...]` | Preserve | `sessions[].track_status_events` |
| `session_status_events` | `tuple[SessionStatusReplayEvent, ...]` | Preserve | `sessions[].session_status_events` |
| `circuit_geometry` | `CircuitGeometry \| None` | Preserve | `sessions[].circuit_geometry` |
| `circuit_unavailable_reason` | `str \| None` | Preserve | `sessions[].circuit_unavailable_reason` |
| `timing_warnings` | `tuple[str, ...]` | Preserve | `sessions[].timing_warnings` Retain replay-quality meaning; exclude paths/secrets from portable diagnostics. |
| `session_origin_seconds` | `float` | Map | `sessions[].timebase.session_origin_seconds` |
| `storage_session_id` | `int \| None` | Exclude | Local database/history state; effective corrected values are preserved separately. |
| `storage_fingerprint` | `str \| None` | Exclude | Local database/history state; effective corrected values are preserved separately. |
| `overlay_revision` | `int` | Exclude | Local database/history state; effective corrected values are preserved separately. |
| `resume_position` | `float` | Optional | `user_state.sessions[session_id].resume_position` Included only by explicit export choice; resume_driver_code maps to document driver_id. |
| `resume_driver_code` | `str \| None` | Optional | `user_state.sessions[session_id].resume_driver_code` Included only by explicit export choice; resume_driver_code maps to document driver_id. |
| `resume_speed` | `float` | Optional | `user_state.sessions[session_id].resume_speed` Included only by explicit export choice; resume_driver_code maps to document driver_id. |

## DriverReplaySeries

Source: [models/replay_loading.py](../../src/f1_replay/models/replay_loading.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `driver_code` | `str` | Preserve | `sessions[].drivers[].driver_code` Preserve display/source code separately from new document-local driver_id. |
| `driver_name` | `str` | Preserve | `sessions[].drivers[].driver_name` |
| `team_name` | `str` | Preserve | `sessions[].drivers[].team_name` |
| `team_colour` | `str \| None` | Preserve | `sessions[].drivers[].team_colour` |
| `samples` | `tuple[DriverReplaySample, ...]` | Preserve | `sessions[].drivers[].samples` |
| `grid_position` | `int \| None` | Preserve | `sessions[].drivers[].grid_position` |
| `driver_number` | `str` | Preserve | `sessions[].drivers[].driver_number` Keep string; distinct from driver code and document identifier. |
| `timing_updates` | `tuple[DriverTimingUpdate, ...]` | Preserve | `sessions[].drivers[].timing_updates` |
| `lap_completions` | `tuple[LapCompletion, ...]` | Preserve | `sessions[].drivers[].lap_completions` |
| `pit_visits` | `tuple[PitVisit, ...]` | Preserve | `sessions[].drivers[].pit_visits` |
| `status_events` | `tuple[DriverStatusEvent, ...]` | Preserve | `sessions[].drivers[].status_events` |
| `pit_lane_start` | `bool` | Preserve | `sessions[].drivers[].pit_lane_start` Do not infer from null grid position. |
| `did_not_start` | `bool` | Preserve | `sessions[].drivers[].did_not_start` May validly accompany empty samples. |
| `tyre_updates` | `tuple[TyreCompoundUpdate, ...]` | Preserve | `sessions[].drivers[].tyre_updates` |

## DriverReplaySample

Source: [models/replay_loading.py](../../src/f1_replay/models/replay_loading.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `timestamp` | `float` | Preserve | `sessions[].drivers[].samples[].timestamp` |
| `x_coordinate` | `float \| None` | Preserve | `sessions[].drivers[].samples[].x_coordinate` |
| `y_coordinate` | `float \| None` | Preserve | `sessions[].drivers[].samples[].y_coordinate` |
| `speed_kmh` | `float \| None` | Preserve | `sessions[].drivers[].samples[].speed_kmh` |
| `rpm` | `int \| None` | Preserve | `sessions[].drivers[].samples[].rpm` |
| `gear` | `int \| None` | Preserve | `sessions[].drivers[].samples[].gear` |
| `throttle_percent` | `float \| None` | Preserve | `sessions[].drivers[].samples[].throttle_percent` |
| `brake_applied` | `bool \| None` | Preserve | `sessions[].drivers[].samples[].brake_applied` |
| `drs` | `int \| None` | Preserve | `sessions[].drivers[].samples[].drs` |
| `lap_number` | `int \| None` | Preserve | `sessions[].drivers[].samples[].lap_number` |
| `race_position` | `int \| None` | Preserve | `sessions[].drivers[].samples[].race_position` |
| `last_lap_time_seconds` | `float \| None` | Preserve | `sessions[].drivers[].samples[].last_lap_time_seconds` |
| `position_estimated` | `bool` | Preserve | `sessions[].drivers[].samples[].position_estimated` Preserve exactly; false is not proof of raw/measured accuracy. |

## WeatherReplaySample

Source: [models/replay_loading.py](../../src/f1_replay/models/replay_loading.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `timestamp` | `float` | Preserve | `sessions[].weather_samples[].timestamp` |
| `air_temperature_c` | `float \| None` | Preserve | `sessions[].weather_samples[].air_temperature_c` |
| `track_temperature_c` | `float \| None` | Preserve | `sessions[].weather_samples[].track_temperature_c` |
| `humidity_percent` | `float \| None` | Preserve | `sessions[].weather_samples[].humidity_percent` |
| `wind_speed_kmh` | `float \| None` | Preserve | `sessions[].weather_samples[].wind_speed_kmh` |

## RaceControlReplayEvent

Source: [models/replay_loading.py](../../src/f1_replay/models/replay_loading.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `timestamp` | `float` | Preserve | `sessions[].race_control_events[].timestamp` |
| `category` | `str` | Preserve | `sessions[].race_control_events[].category` |
| `message` | `str` | Preserve | `sessions[].race_control_events[].message` |
| `flag` | `str` | Preserve | `sessions[].race_control_events[].flag` |
| `scope` | `str` | Preserve | `sessions[].race_control_events[].scope` |
| `sector` | `int \| None` | Preserve | `sessions[].race_control_events[].sector` |

## TrackStatusReplayEvent

Source: [models/replay_loading.py](../../src/f1_replay/models/replay_loading.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `timestamp` | `float` | Preserve | `sessions[].track_status_events[].timestamp` |
| `status` | `str` | Preserve | `sessions[].track_status_events[].status` |
| `message` | `str` | Preserve | `sessions[].track_status_events[].message` |

## SessionStatusReplayEvent

Source: [models/replay_loading.py](../../src/f1_replay/models/replay_loading.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `timestamp` | `float` | Preserve | `sessions[].session_status_events[].timestamp` |
| `status` | `str` | Preserve | `sessions[].session_status_events[].status` |

## WeekendReplayPlan

Source: [models/replay_session.py](../../src/f1_replay/models/replay_session.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `season` | `int` | Map | `event.season` |
| `round_number` | `int` | Map | `event.round_number` |
| `event_name` | `str` | Map | `event.event_name` |
| `scope` | `ReplayScope` | Preserve | `scope` |
| `sessions` | `tuple[ReplaySession, ...]` | Map | sessions[].scheduled_session, with existing order preserved. |
| `save_requested` | `bool` | Exclude | Acquisition/user-action intent; importing must not trigger these actions. |
| `saved_only` | `bool` | Exclude | Acquisition/user-action intent; importing must not trigger these actions. |
| `resume_requested` | `bool` | Exclude | Acquisition/user-action intent; importing must not trigger these actions. |
| `refresh_requested` | `bool` | Exclude | Acquisition/user-action intent; importing must not trigger these actions. |

## ReplaySession

Source: [models/replay_session.py](../../src/f1_replay/models/replay_session.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `session_type` | `ReplaySessionType` | Preserve | `sessions[].scheduled_session.session_type` |
| `session_number` | `int` | Preserve | `sessions[].scheduled_session.session_number` |
| `scheduled_start` | `datetime \| None` | Preserve | `sessions[].scheduled_session.scheduled_start` |

## SessionKey

Source: [models/session_identity.py](../../src/f1_replay/models/session_identity.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `provider` | `str` | Optional | `sessions[].source_identity.provider` Caller supplies known provenance; do not assume FastF1 for unknown sources. |
| `season` | `int` | Optional | `sessions[].source_identity.season` Caller supplies known provenance; do not assume FastF1 for unknown sources. |
| `round_number` | `int` | Optional | `sessions[].source_identity.round_number` Caller supplies known provenance; do not assume FastF1 for unknown sources. |
| `session_type` | `ReplaySessionType` | Optional | `sessions[].source_identity.session_type` Caller supplies known provenance; do not assume FastF1 for unknown sources. |
| `provider_event_id` | `str \| None` | Optional | `sessions[].source_identity.provider_event_id` Caller supplies known provenance; do not assume FastF1 for unknown sources. |
| `provider_session_id` | `str \| None` | Optional | `sessions[].source_identity.provider_session_id` Caller supplies known provenance; do not assume FastF1 for unknown sources. |

## DriverTimingUpdate

Source: [models/race_timing.py](../../src/f1_replay/models/race_timing.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `timestamp` | `float` | Preserve | `sessions[].drivers[].timing_updates[].timestamp` |
| `position` | `int \| None` | Preserve | `sessions[].drivers[].timing_updates[].position` |
| `gap_to_leader` | `str \| None` | Preserve | `sessions[].drivers[].timing_updates[].gap_to_leader` Keep string, including lap-based gaps; do not force seconds. |
| `interval_to_ahead` | `str \| None` | Preserve | `sessions[].drivers[].timing_updates[].interval_to_ahead` Keep string, including lap-based gaps; do not force seconds. |
| `completed_laps` | `int \| None` | Preserve | `sessions[].drivers[].timing_updates[].completed_laps` |
| `leader_number` | `str \| None` | Preserve | `sessions[].drivers[].timing_updates[].leader_number` |
| `ahead_number` | `str \| None` | Preserve | `sessions[].drivers[].timing_updates[].ahead_number` |
| `position_timestamp` | `float` | Preserve | `sessions[].drivers[].timing_updates[].position_timestamp` Preserve freshness clock separately from update time. |

## LapCompletion

Source: [models/race_timing.py](../../src/f1_replay/models/race_timing.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `lap_number` | `int` | Preserve | `sessions[].drivers[].lap_completions[].lap_number` |
| `timestamp` | `float` | Preserve | `sessions[].drivers[].lap_completions[].timestamp` |
| `position` | `int \| None` | Preserve | `sessions[].drivers[].lap_completions[].position` |
| `lap_time_seconds` | `float \| None` | Preserve | `sessions[].drivers[].lap_completions[].lap_time_seconds` |
| `counts_for_fastest` | `bool` | Preserve | `sessions[].drivers[].lap_completions[].counts_for_fastest` Preserve eligibility independently of lap duration. |
| `sector_1_seconds` | `float \| None` | Preserve | `sessions[].drivers[].lap_completions[].sector_1_seconds` |
| `sector_2_seconds` | `float \| None` | Preserve | `sessions[].drivers[].lap_completions[].sector_2_seconds` |
| `sector_3_seconds` | `float \| None` | Preserve | `sessions[].drivers[].lap_completions[].sector_3_seconds` |
| `counts_for_sector_records` | `bool` | Preserve | `sessions[].drivers[].lap_completions[].counts_for_sector_records` Preserve eligibility independently of sector duration. |
| `sector_1_timestamp` | `float \| None` | Preserve | `sessions[].drivers[].lap_completions[].sector_1_timestamp` |
| `sector_2_timestamp` | `float \| None` | Preserve | `sessions[].drivers[].lap_completions[].sector_2_timestamp` |
| `sector_3_timestamp` | `float \| None` | Preserve | `sessions[].drivers[].lap_completions[].sector_3_timestamp` |

## PitVisit

Source: [models/race_timing.py](../../src/f1_replay/models/race_timing.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `visit_id` | `int` | Preserve | `sessions[].drivers[].pit_visits[].visit_id` Driver/session-local visit identifier; uniqueness validated within its scope. |
| `entry_timestamp` | `float \| None` | Preserve | `sessions[].drivers[].pit_visits[].entry_timestamp` |
| `exit_timestamp` | `float \| None` | Preserve | `sessions[].drivers[].pit_visits[].exit_timestamp` |
| `entry_lap` | `int \| None` | Preserve | `sessions[].drivers[].pit_visits[].entry_lap` |
| `exit_lap` | `int \| None` | Preserve | `sessions[].drivers[].pit_visits[].exit_lap` |
| `source` | `str` | Preserve | `sessions[].drivers[].pit_visits[].source` |
| `active_from` | `float` | Preserve | `sessions[].drivers[].pit_visits[].active_from` Preserve evidence boundary; do not substitute entry time. |
| `observed_until` | `float \| None` | Preserve | `sessions[].drivers[].pit_visits[].observed_until` End of reliable evidence for an incomplete visit, not an invented exit. |

## TyreCompoundUpdate

Source: [models/race_timing.py](../../src/f1_replay/models/race_timing.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `timestamp` | `float` | Preserve | `sessions[].drivers[].tyre_updates[].timestamp` |
| `compound` | `str \| None` | Preserve | `sessions[].drivers[].tyre_updates[].compound` |
| `source` | `str` | Preserve | `sessions[].drivers[].tyre_updates[].source` |

## DriverStatusEvent

Source: [models/race_timing.py](../../src/f1_replay/models/race_timing.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `timestamp` | `float` | Preserve | `sessions[].drivers[].status_events[].timestamp` |
| `status` | `str` | Preserve | `sessions[].drivers[].status_events[].status` |
| `source` | `str` | Preserve | `sessions[].drivers[].status_events[].source` |

## FastestLapEvent

Source: [models/race_timing.py](../../src/f1_replay/models/race_timing.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `timestamp` | `float` | Derived | Rebuild from preserved lap/pit/status records; do not serialize runtime presentation state. |
| `driver_code` | `str` | Derived | Rebuild from preserved lap/pit/status records; do not serialize runtime presentation state. |
| `lap_number` | `int` | Derived | Rebuild from preserved lap/pit/status records; do not serialize runtime presentation state. |
| `lap_time_seconds` | `float` | Derived | Rebuild from preserved lap/pit/status records; do not serialize runtime presentation state. |

## PitTimer

Source: [models/race_timing.py](../../src/f1_replay/models/race_timing.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `label` | `str` | Derived | Rebuild from preserved lap/pit/status records; do not serialize runtime presentation state. |
| `elapsed_seconds` | `float \| None` | Derived | Rebuild from preserved lap/pit/status records; do not serialize runtime presentation state. |
| `visit_id` | `int \| None` | Derived | Rebuild from preserved lap/pit/status records; do not serialize runtime presentation state. |
| `entry_timestamp` | `float \| None` | Derived | Rebuild from preserved lap/pit/status records; do not serialize runtime presentation state. |
| `exit_timestamp` | `float \| None` | Derived | Rebuild from preserved lap/pit/status records; do not serialize runtime presentation state. |
| `duration_seconds` | `float \| None` | Derived | Rebuild from preserved lap/pit/status records; do not serialize runtime presentation state. |

## CircuitGeometry

Source: [track/circuit_geometry.py](../../src/f1_replay/track/circuit_geometry.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `source_points` | `tuple[tuple[float, float], ...]` | Preserve | `sessions[].circuit_geometry.source_points` Original world frame, unlike generated rotated arrays. |
| `track_width` | `float` | Preserve | `sessions[].circuit_geometry.track_width` |
| `rotation_degrees` | `float` | Preserve | `sessions[].circuit_geometry.rotation_degrees` |
| `rotation_origin` | `tuple[float, float]` | Preserve | `sessions[].circuit_geometry.rotation_origin` World-frame origin used by the existing rotation. |
| `centre_line` | `np.ndarray` | Preserve | `sessions[].circuit_geometry.centre_line` Preserve generated array in initial fidelity profile; do not regenerate using a newer algorithm. |
| `left_edge` | `np.ndarray` | Preserve | `sessions[].circuit_geometry.left_edge` Preserve generated array in initial fidelity profile; do not regenerate using a newer algorithm. |
| `right_edge` | `np.ndarray` | Preserve | `sessions[].circuit_geometry.right_edge` Preserve generated array in initial fidelity profile; do not regenerate using a newer algorithm. |
| `tangent_vectors` | `np.ndarray` | Preserve | `sessions[].circuit_geometry.tangent_vectors` Preserve generated array in initial fidelity profile; do not regenerate using a newer algorithm. |
| `normal_vectors` | `np.ndarray` | Preserve | `sessions[].circuit_geometry.normal_vectors` Preserve generated array in initial fidelity profile; do not regenerate using a newer algorithm. |
| `cumulative_distances` | `np.ndarray` | Preserve | `sessions[].circuit_geometry.cumulative_distances` Preserve generated array in initial fidelity profile; do not regenerate using a newer algorithm. |
| `corners` | `tuple[CircuitCorner, ...]` | Preserve | `sessions[].circuit_geometry.corners` |

## CircuitCorner

Source: [track/circuit_geometry.py](../../src/f1_replay/track/circuit_geometry.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `label` | `str` | Preserve | `sessions[].circuit_geometry.corners[].label` |
| `point` | `np.ndarray` | Preserve | `sessions[].circuit_geometry.corners[].point` Already rotated point; serialize two numeric elements and do not rotate again. |

## Circuit

Source: [models/circuit.py](../../src/f1_replay/models/circuit.py).

| Source field | Current type | Disposition | Document destination / rule |
| --- | --- | --- | --- |
| `circuit_id` | `int \| str` | Optional | `sessions[].circuit_metadata.circuit_id` Optional metadata; preserve type and declare identifier namespace; exclude unexplained local DB key. |
| `circuit_name` | `str` | Optional | `sessions[].circuit_metadata.circuit_name` |
| `country` | `str` | Optional | `sessions[].circuit_metadata.country` |
| `min_x` | `float` | Optional | `sessions[].circuit_metadata.min_x` |
| `max_x` | `float` | Optional | `sessions[].circuit_metadata.max_x` |
| `min_y` | `float` | Optional | `sessions[].circuit_metadata.min_y` |
| `max_y` | `float` | Optional | `sessions[].circuit_metadata.max_y` |
| `default_track_width` | `float` | Optional | `sessions[].circuit_metadata.default_track_width` |

## Other application state

Computed properties (`sample_count`, `includes_sprint`, `includes_main_race`, pit duration) are derived from preserved content. Playback/UI frames, indexes, caches, fonts, textures and generated display labels are excluded. The controller recomputes them; behavioural tests compare selected frames after import.

Loader progress/snapshots/presentations, request UUIDs, session acquisition decisions, catalogue availability, database health and job state are operational state, not replay content. Never restore network/save permissions from a file.

Legacy `ReplaySample` is an intermediate validation model used by v1. Its generated sample/race-entry IDs are not native v2 identifiers. Its `lap_time` maps to `last_lap_time_seconds`; `sector_time` has no reliable v1 round-trip mapping and must not silently become a new sector event. Use preserved LapCompletion fields for sector data where actually present.

## New metadata not present in the source object graph

Creator/version, document/session/driver identifiers, exported timestamp, capabilities, provenance, timebase description, coordinate units, geometry-generation metadata, extensions and optional user-state identifiers require explicit document conversion/caller context. They must not be fabricated from dataclass defaults. Definitions and blockers are in the draft contract.

## Maintenance and verification

This snapshot covers 21 explicitly listed classes and 151 annotated fields (including derived FastestLapEvent/PitTimer and optional Circuit/SessionKey). On source changes, compare class fields against each section and classify additions/removals before updating a codec. Inventory coverage is a documentation check, not proof that v2 serialization exists.
