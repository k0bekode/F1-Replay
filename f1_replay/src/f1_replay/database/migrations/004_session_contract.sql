-- Additive migration. Existing replay data remains readable as legacy data.
ALTER TABLE f1_replay.replay_session
    ADD COLUMN contract_version INTEGER,
    ADD COLUMN payload_fingerprint CHAR(64),
    ADD COLUMN save_token UUID;

ALTER TABLE f1_replay.session_entry
    ADD COLUMN driver_code_snapshot VARCHAR(10),
    ADD COLUMN driver_name_snapshot VARCHAR(160),
    ADD COLUMN driver_number_snapshot VARCHAR(10),
    ADD COLUMN team_name_snapshot VARCHAR(160),
    ADD COLUMN team_colour_snapshot VARCHAR(20);

-- This preserves the currently known display metadata, not lost historical facts.
UPDATE f1_replay.session_entry se SET
    driver_code_snapshot=d.driver_code, driver_name_snapshot=d.driver_name,
    driver_number_snapshot=d.driver_number, team_name_snapshot=t.team_name,
    team_colour_snapshot=t.team_colour
FROM f1_replay.driver d, f1_replay.team t
WHERE se.driver_id=d.driver_id AND se.team_id=t.team_id;
