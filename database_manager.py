from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from settings import DATABASE_PATH, DEFAULT_ACTIONS, RuntimeSettings, ensure_directories


class DatabaseManager:
    def __init__(self, db_path: Path = DATABASE_PATH) -> None:
        ensure_directories()
        self.db_path = db_path
        self.initialize()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT,
                    face_encoding BLOB,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS gesture_profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    actions_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS gesture_samples (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_name TEXT NOT NULL,
                    gesture_name TEXT NOT NULL,
                    features_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS custom_actions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    gesture_name TEXT NOT NULL,
                    action_name TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS usage_statistics (
                    key TEXT PRIMARY KEY,
                    value INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS gesture_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    gesture_name TEXT NOT NULL,
                    action_name TEXT,
                    confidence REAL,
                    created_at TEXT NOT NULL
                );
                """
            )
            existing = conn.execute(
                "SELECT id FROM gesture_profiles WHERE name = ?", ("Default",)
            ).fetchone()
            if not existing:
                now = datetime.utcnow().isoformat()
                conn.execute(
                    """
                    INSERT INTO gesture_profiles (name, actions_json, created_at, updated_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    ("Default", json.dumps(DEFAULT_ACTIONS), now, now),
                )

    def load_settings(self) -> RuntimeSettings:
        with self.connect() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
        data: dict[str, Any] = {}
        for row in rows:
            try:
                data[row["key"]] = json.loads(row["value"])
            except json.JSONDecodeError:
                data[row["key"]] = row["value"]
        return RuntimeSettings(**{k: v for k, v in data.items() if k in RuntimeSettings.__annotations__})

    def save_settings(self, settings: RuntimeSettings) -> None:
        with self.connect() as conn:
            for key, value in settings.__dict__.items():
                conn.execute(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                    (key, json.dumps(value)),
                )

    def load_profile_actions(self, profile_name: str = "Default") -> dict[str, str]:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT actions_json FROM gesture_profiles WHERE name = ?", (profile_name,)
            ).fetchone()
        if not row:
            return dict(DEFAULT_ACTIONS)
        return json.loads(row["actions_json"])

    def save_profile(self, name: str, actions: dict[str, str]) -> None:
        now = datetime.utcnow().isoformat()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO gesture_profiles (name, actions_json, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET actions_json = excluded.actions_json,
                updated_at = excluded.updated_at
                """,
                (name, json.dumps(actions), now, now),
            )

    def add_gesture_sample(self, profile_name: str, gesture_name: str, features: Iterable[float]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO gesture_samples (profile_name, gesture_name, features_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (profile_name, gesture_name, json.dumps(list(features)), datetime.utcnow().isoformat()),
            )

    def load_samples(self, profile_name: str) -> tuple[list[list[float]], list[str]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT gesture_name, features_json FROM gesture_samples
                WHERE profile_name = ?
                """,
                (profile_name,),
            ).fetchall()
        features = [json.loads(row["features_json"]) for row in rows]
        labels = [row["gesture_name"] for row in rows]
        return features, labels

    def add_history(self, gesture_name: str, action_name: str | None, confidence: float | None) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO gesture_history (gesture_name, action_name, confidence, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (gesture_name, action_name, confidence, datetime.utcnow().isoformat()),
            )
            conn.execute(
                """
                INSERT INTO usage_statistics (key, value) VALUES (?, 1)
                ON CONFLICT(key) DO UPDATE SET value = value + 1
                """,
                (f"gesture:{gesture_name}",),
            )

    def recent_history(self, limit: int = 25) -> list[sqlite3.Row]:
        with self.connect() as conn:
            return conn.execute(
                """
                SELECT gesture_name, action_name, confidence, created_at
                FROM gesture_history
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
