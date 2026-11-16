"""Retain locally saved events when the online schedule is unavailable."""

from dataclasses import replace, asdict
from datetime import date
import logging
import json
from pathlib import Path
from f1_replay.database import DatabaseConfig, database_read_transaction
from f1_replay.importers.race_catalog import RaceSummary, RaceCatalogError


# 
# - start_menu.py ("from f1_replay.importers.saved_race_catalog import SavedRaceCatalog")


LOGGER = logging.getLogger(__name__)


class SavedRaceCatalog:
    def __init__(self, config_path, online):
        self.config_path = config_path
        self.online = online

    def races_for_season(self, season):
        local = {}
        try:
            config = DatabaseConfig.from_file(self.config_path)
            with database_read_transaction(config, statement_timeout_ms=5000) as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT rw.round_number,rw.event_name,c.circuit_name,c.country_name,"
                        "rs.session_type,rs.session_number,rs.scheduled_start "
                        "FROM f1_replay.race_weekend rw JOIN f1_replay.replay_session rs USING(race_weekend_id) "
                        "LEFT JOIN f1_replay.circuit c USING(circuit_id) "
                        "WHERE rw.season=%s AND rs.is_complete ORDER BY rw.round_number,rs.session_number",
                        (season,),
                    )
                    for row in cursor.fetchall():
                        number = row["round_number"]
                        if number not in local:
                            start = row["scheduled_start"]
                            local[number] = RaceSummary(season, number, row["event_name"],
                                start.date() if start else date(season, 1, 1),
                                row["country_name"] or "Unknown", row["circuit_name"] or "Unknown",
                                session_names=("",) * 9)
                        race = local[number]
                        names = list(race.session_names)
                        names[row["session_number"] - 1] = row["session_type"].title()
                        local[number] = replace(race, session_names=tuple(names))
        except Exception as error:
            LOGGER.warning("Saved catalogue unavailable (%s)", type(error).__name__)
        try:
            online = self.online.races_for_season(season)
        except RaceCatalogError:
            if local:
                self._save_snapshot(season,list(local.values()))
                return list(local.values())
            snapshot = self._read_snapshot(season)
            if snapshot:
                return snapshot
            raise
        merged = {race.round_number: race for race in online}
        for number, saved in local.items():
            remote = merged.get(number)
            if remote is None:
                merged[number] = saved
                continue
            names = list(remote.session_names) + [""] * (9 - len(remote.session_names))
            for index, name in enumerate(saved.session_names):
                if name and name.casefold() not in [n.casefold() for n in names]:
                    if not names[index]:
                        names[index] = name
                    else:
                        LOGGER.warning("Schedule slot conflict for %s round %s", season, number)
                        # Saved identities are authoritative for saved playback.
                        names = list(saved.session_names)
                        break
            merged[number] = replace(remote, session_names=tuple(names))
        result = sorted(merged.values(), key=lambda race: race.round_number)
        self._save_snapshot(season,result)
        return result

    def _snapshot_path(self,season):
        return Path(self.config_path).parent / "cache" / "catalogue" / f"{int(season)}.json"

    def _save_snapshot(self,season,races):
        try:
            path=self._snapshot_path(season)
            path.parent.mkdir(parents=True,exist_ok=True)
            rows=[dict(asdict(race),event_date=race.event_date.isoformat()) for race in races]
            temporary=path.with_suffix(".temporary")
            temporary.write_text(json.dumps({"version":1,"races":rows}),encoding="utf-8")
            temporary.replace(path)
        except OSError:
            LOGGER.warning("Could not update local schedule snapshot")

    def _read_snapshot(self,season):
        try:
            path=self._snapshot_path(season)
            if path.stat().st_size > 1024*1024:
                return []
            payload=json.loads(path.read_text(encoding="utf-8"))
            if payload["version"] != 1 or len(payload["races"]) > 100:
                return []
            races=[]
            for row in payload["races"]:
                if row["season"] != season or not 1<=row["round_number"]<=100:
                    return []
                row["event_date"]=date.fromisoformat(row["event_date"])
                row["session_names"]=tuple(row["session_names"])
                races.append(RaceSummary(**row))
            return races
        except (OSError,ValueError,KeyError,TypeError):
            return []
