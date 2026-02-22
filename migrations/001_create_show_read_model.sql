-- Flattened show read model for deterministic SQL-backed projection reads.
-- Primary path: synchronous app-level updates.
-- Guardrail: nightly full rebuild script.

CREATE TABLE IF NOT EXISTS show_read_model (
    show_id BIGINT NOT NULL,
    show_name VARCHAR(255) NOT NULL,
    show_date DATE NOT NULL,
    show_time TIME NULL,
    status VARCHAR(50) NOT NULL,
    featured_flag TINYINT(1) NOT NULL DEFAULT 0,

    venue_id BIGINT NOT NULL,
    venue_name VARCHAR(255) NOT NULL,
    venue_city VARCHAR(120) NOT NULL,
    venue_state VARCHAR(120) NOT NULL,
    venue_latitude DECIMAL(10, 7) NULL,
    venue_longitude DECIMAL(10, 7) NULL,

    artist_id BIGINT NOT NULL,
    artist_name VARCHAR(255) NOT NULL,

    genre_ids_json JSON NOT NULL,
    genre_names_json JSON NOT NULL,

    hero_image_url TEXT NULL,
    ticket_url TEXT NULL,

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (show_id),
    KEY idx_show_date (show_date),
    KEY idx_featured_date (featured_flag, show_date),
    KEY idx_city_date (venue_city, show_date),
    KEY idx_geo (venue_latitude, venue_longitude)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
