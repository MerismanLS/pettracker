"""PostgreSQL connection configuration shared by the repository and seed script."""

import os

import psycopg

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5433/pet_tracker",
)


def connect() -> psycopg.Connection:
    """Open a PostgreSQL connection using the configured database URL."""
    return psycopg.connect(DATABASE_URL)
