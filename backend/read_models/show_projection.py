"""Deterministic show read-model projection.

This module implements Option A (synchronous projection updates) and provides
helpers for controlled fan-out updates.

Expected integration points:
- POST /show -> rebuild_show_projection(show_id)
- PATCH /show/{id} -> rebuild_show_projection(show_id)
- Media association handler -> rebuild_show_projection(show_id)
- Ticket URL update handler -> rebuild_show_projection(show_id)
"""

from __future__ import annotations

from dataclasses import dataclass
from json import dumps
from typing import Any, Optional, Protocol


class CursorLike(Protocol):
    def execute(self, operation: str, params: tuple[Any, ...] = ...) -> Any: ...

    def fetchone(self) -> Optional[dict[str, Any]]: ...

    def fetchall(self) -> list[dict[str, Any]]: ...


class ConnectionLike(Protocol):
    def cursor(self, dictionary: bool = ...) -> CursorLike: ...

    def commit(self) -> None: ...


@dataclass(frozen=True)
class FlattenedShow:
    show_id: int
    show_name: str
    show_date: Any
    show_time: Any
    status: str
    featured_flag: int
    venue_id: int
    venue_name: str
    venue_city: str
    venue_state: str
    venue_latitude: Optional[float]
    venue_longitude: Optional[float]
    artist_id: int
    artist_name: str
    genre_ids_json: str
    genre_names_json: str
    hero_image_url: Optional[str]
    ticket_url: Optional[str]


def _fetch_show_payload(connection: ConnectionLike, show_id: int) -> Optional[FlattenedShow]:
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT
            s.id AS show_id,
            s.name AS show_name,
            s.show_date,
            s.show_time,
            s.status,
            COALESCE(s.featured_flag, 0) AS featured_flag,
            s.ticket_url,
            v.id AS venue_id,
            v.name AS venue_name,
            v.city AS venue_city,
            v.state AS venue_state,
            v.latitude AS venue_latitude,
            v.longitude AS venue_longitude,
            a.id AS artist_id,
            a.name AS artist_name,
            (
                SELECT mi.url
                FROM media_associations ma
                JOIN media_items mi ON mi.id = ma.media_id
                WHERE ma.entity_type = 'show'
                  AND ma.entity_id = s.id
                  AND ma.is_hero = 1
                ORDER BY ma.updated_at DESC, ma.id DESC
                LIMIT 1
            ) AS hero_image_url
        FROM shows s
        JOIN venues v ON v.id = s.venue_id
        JOIN artists a ON a.id = s.artist_id
        WHERE s.id = %s
        """,
        (show_id,),
    )
    show_row = cursor.fetchone()
    if not show_row:
        return None

    cursor.execute(
        """
        SELECT g.id, g.name
        FROM show_genres sg
        JOIN genres g ON g.id = sg.genre_id
        WHERE sg.show_id = %s
        ORDER BY g.name ASC
        """,
        (show_id,),
    )
    genres = cursor.fetchall()

    genre_ids = [row["id"] for row in genres]
    genre_names = [row["name"] for row in genres]

    return FlattenedShow(
        show_id=show_row["show_id"],
        show_name=show_row["show_name"],
        show_date=show_row["show_date"],
        show_time=show_row["show_time"],
        status=show_row["status"],
        featured_flag=show_row["featured_flag"],
        venue_id=show_row["venue_id"],
        venue_name=show_row["venue_name"],
        venue_city=show_row["venue_city"],
        venue_state=show_row["venue_state"],
        venue_latitude=show_row["venue_latitude"],
        venue_longitude=show_row["venue_longitude"],
        artist_id=show_row["artist_id"],
        artist_name=show_row["artist_name"],
        genre_ids_json=dumps(genre_ids),
        genre_names_json=dumps(genre_names),
        hero_image_url=show_row["hero_image_url"],
        ticket_url=show_row["ticket_url"],
    )


def rebuild_show_projection(connection: ConnectionLike, show_id: int) -> bool:
    """Rebuild and upsert one show projection row.

    Returns False if the show no longer exists.
    """
    payload = _fetch_show_payload(connection, show_id)
    cursor = connection.cursor()

    if payload is None:
        cursor.execute("DELETE FROM show_read_model WHERE show_id = %s", (show_id,))
        connection.commit()
        return False

    cursor.execute(
        """
        INSERT INTO show_read_model (
            show_id, show_name, show_date, show_time, status, featured_flag,
            venue_id, venue_name, venue_city, venue_state, venue_latitude, venue_longitude,
            artist_id, artist_name,
            genre_ids_json, genre_names_json,
            hero_image_url, ticket_url
        )
        VALUES (
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s,
            %s, %s,
            %s, %s,
            %s, %s
        )
        ON DUPLICATE KEY UPDATE
            show_name = VALUES(show_name),
            show_date = VALUES(show_date),
            show_time = VALUES(show_time),
            status = VALUES(status),
            featured_flag = VALUES(featured_flag),
            venue_id = VALUES(venue_id),
            venue_name = VALUES(venue_name),
            venue_city = VALUES(venue_city),
            venue_state = VALUES(venue_state),
            venue_latitude = VALUES(venue_latitude),
            venue_longitude = VALUES(venue_longitude),
            artist_id = VALUES(artist_id),
            artist_name = VALUES(artist_name),
            genre_ids_json = VALUES(genre_ids_json),
            genre_names_json = VALUES(genre_names_json),
            hero_image_url = VALUES(hero_image_url),
            ticket_url = VALUES(ticket_url),
            updated_at = CURRENT_TIMESTAMP
        """,
        (
            payload.show_id,
            payload.show_name,
            payload.show_date,
            payload.show_time,
            payload.status,
            payload.featured_flag,
            payload.venue_id,
            payload.venue_name,
            payload.venue_city,
            payload.venue_state,
            payload.venue_latitude,
            payload.venue_longitude,
            payload.artist_id,
            payload.artist_name,
            payload.genre_ids_json,
            payload.genre_names_json,
            payload.hero_image_url,
            payload.ticket_url,
        ),
    )
    connection.commit()
    return True


def fanout_update_venue_name(connection: ConnectionLike, venue_id: int, venue_name: str) -> None:
    cursor = connection.cursor()
    cursor.execute(
        "UPDATE show_read_model SET venue_name = %s WHERE venue_id = %s",
        (venue_name, venue_id),
    )
    connection.commit()


def fanout_update_artist_name(connection: ConnectionLike, artist_id: int, artist_name: str) -> None:
    cursor = connection.cursor()
    cursor.execute(
        "UPDATE show_read_model SET artist_name = %s WHERE artist_id = %s",
        (artist_name, artist_id),
    )
    connection.commit()


def fanout_update_genre_name(connection: ConnectionLike, genre_id: int, genre_name: str) -> None:
    """Recompute only rows containing a specific genre ID.

    JSON update can vary by SQL dialect and existing format conventions, so we do
    a deterministic scoped rebuild based on the normalized relation.
    """
    del genre_name  # Included for handler parity and future structured JSON patching.
    cursor = connection.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT DISTINCT sg.show_id
        FROM show_genres sg
        WHERE sg.genre_id = %s
        """,
        (genre_id,),
    )
    rows = cursor.fetchall()

    for row in rows:
        rebuild_show_projection(connection, row["show_id"])
