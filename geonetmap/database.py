"""
SQLite persistence layer for GeoNetMap lookup history and mapped endpoints.
Author: Stephen Penuela (Scrum Leader & Systems Architect)
"""

import contextlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional


class HistoryDatabase:
    """Lightweight SQLite store for IP geolocation history and NETCONF snapshots."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextlib.contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS lookups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ip TEXT NOT NULL,
                    version TEXT NOT NULL,
                    hostname TEXT,
                    city TEXT,
                    region TEXT,
                    country TEXT,
                    country_code TEXT,
                    latitude REAL,
                    longitude REAL,
                    asn TEXT,
                    org TEXT,
                    provider TEXT,
                    latency_ms REAL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_lookups_created_at
                ON lookups(created_at DESC)
                """
            )

    def save_lookup(self, record: Dict[str, Any]) -> int:
        """Persist a geolocation lookup record and return its row ID."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO lookups (
                    ip, version, hostname, city, region, country, country_code,
                    latitude, longitude, asn, org, provider, latency_ms,
                    payload_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.get("ip", ""),
                    record.get("version", "IPv4"),
                    record.get("hostname", ""),
                    record.get("city", ""),
                    record.get("region", ""),
                    record.get("country", ""),
                    record.get("country_code", ""),
                    record.get("latitude"),
                    record.get("longitude"),
                    record.get("asn", ""),
                    record.get("org", ""),
                    record.get("provider", ""),
                    record.get("latency_ms"),
                    json.dumps(record),
                    now_iso,
                ),
            )
            return int(cursor.lastrowid)

    def get_recent_lookups(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Retrieve most recent geolocation lookups."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, payload_json, created_at
                FROM lookups
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        results: List[Dict[str, Any]] = []
        for row in rows:
            item = json.loads(row["payload_json"])
            item["id"] = row["id"]
            item["created_at"] = row["created_at"]
            results.append(item)
        return results

    def get_unique_mapped_nodes(self, limit: int = 30) -> List[Dict[str, Any]]:
        """Return latest unique IP records that contain geographic coordinates."""
        recent = self.get_recent_lookups(limit=limit * 3)
        seen = set()
        unique: List[Dict[str, Any]] = []
        for rec in recent:
            ip = rec.get("ip")
            if ip and ip not in seen:
                seen.add(ip)
                unique.append(rec)
            if len(unique) >= limit:
                break
        return unique

    def clear_history(self) -> int:
        """Delete all stored lookup records and return deleted row count."""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM lookups")
            return cursor.rowcount

    def count_lookups(self) -> int:
        """Return total stored lookup records."""
        with self._connect() as conn:
            row: Optional[sqlite3.Row] = conn.execute(
                "SELECT COUNT(*) AS total FROM lookups"
            ).fetchone()
            return int(row["total"]) if row else 0
