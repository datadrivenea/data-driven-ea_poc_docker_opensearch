#!/usr/bin/env python3
"""Nightly guardrail: fully rebuild show_read_model."""

from __future__ import annotations

import os

import mysql.connector

from backend.read_models.show_projection import rebuild_show_projection


def get_connection() -> mysql.connector.MySQLConnection:
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "music360"),
    )


def rebuild_all_shows() -> int:
    connection = get_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT id FROM shows ORDER BY id ASC")
        show_rows = cursor.fetchall()

        cursor = connection.cursor()
        cursor.execute("TRUNCATE TABLE show_read_model")
        connection.commit()

        count = 0
        for row in show_rows:
            if rebuild_show_projection(connection, row["id"]):
                count += 1
        return count
    finally:
        connection.close()


if __name__ == "__main__":
    total = rebuild_all_shows()
    print(f"Rebuilt show_read_model rows: {total}")
