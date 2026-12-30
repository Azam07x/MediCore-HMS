"""Database layer for MediCore HMS: schema, connection handling and sample data."""

import datetime as dt
import hashlib
import secrets
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "hospital.db"
PASSWORD_ITERATIONS = 200_000

# Editable columns of each table. Only these names are ever placed into SQL;
# all values are passed as query parameters.
TABLES = {
    "patients": ("name", "age", "gender", "phone", "blood_group", "disease"),
    "doctors": ("name", "specialization", "phone", "fee", "status"),
    "rooms": ("room_no", "type", "charge", "patient_id", "admitted_on"),
    "appointments": ("patient_id", "doctor_id", "date", "time", "status"),
    "bills": ("patient_id", "description", "amount", "date", "status"),
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id        INTEGER PRIMARY KEY,
    username  TEXT NOT NULL UNIQUE,
    salt      BLOB NOT NULL,
    hash      BLOB NOT NULL
);

CREATE TABLE IF NOT EXISTS patients (
    id           INTEGER PRIMARY KEY,
    name         TEXT NOT NULL,
    age          INTEGER NOT NULL CHECK (age BETWEEN 0 AND 130),
    gender       TEXT NOT NULL,
    phone        TEXT NOT NULL,
    blood_group  TEXT,
    disease      TEXT
);

CREATE TABLE IF NOT EXISTS doctors (
    id              INTEGER PRIMARY KEY,
    name            TEXT NOT NULL,
    specialization  TEXT NOT NULL,
    phone           TEXT,
    fee             REAL NOT NULL CHECK (fee >= 0),
    status          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rooms (
    id           INTEGER PRIMARY KEY,
    room_no      TEXT NOT NULL UNIQUE,
    type         TEXT NOT NULL,
    charge       REAL NOT NULL CHECK (charge >= 0),
    patient_id   INTEGER UNIQUE REFERENCES patients(id) ON DELETE SET NULL,
    admitted_on  TEXT
);

CREATE TABLE IF NOT EXISTS appointments (
    id          INTEGER PRIMARY KEY,
    patient_id  INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    doctor_id   INTEGER NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    date        TEXT NOT NULL,
    time        TEXT NOT NULL,
    status      TEXT NOT NULL
);

-- A doctor cannot have two active appointments in the same slot.
CREATE UNIQUE INDEX IF NOT EXISTS unique_doctor_slot
    ON appointments (doctor_id, date, time) WHERE status != 'Cancelled';

CREATE TABLE IF NOT EXISTS bills (
    id           INTEGER PRIMARY KEY,
    patient_id   INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    description  TEXT NOT NULL,
    amount       REAL NOT NULL CHECK (amount >= 0),
    date         TEXT NOT NULL,
    status       TEXT NOT NULL
);
"""


def connect():
    """Open a connection with named-column access and foreign keys enabled."""
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def hash_password(password, salt):
    """Return the PBKDF2-SHA256 hash of a password."""
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PASSWORD_ITERATIONS)


def fetch_all(connection):
    """Return every record of every table, newest first."""
    return {
        table: [dict(row) for row in connection.execute(f"SELECT * FROM {table} ORDER BY id DESC")]
        for table in TABLES
    }


def insert(connection, table, values):
    columns = TABLES[table]
    placeholders = ", ".join("?" * len(columns))
    connection.execute(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})", values)


def update(connection, table, record_id, values):
    assignments = ", ".join(f"{column} = ?" for column in TABLES[table])
    connection.execute(f"UPDATE {table} SET {assignments} WHERE id = ?", (*values, record_id))


def delete(connection, table, record_id):
    connection.execute(f"DELETE FROM {table} WHERE id = ?", (record_id,))


def init_db():
    """Create the schema and, on first run only, load the sample data."""
    connection = connect()
    try:
        with connection:
            connection.executescript(SCHEMA)
            if connection.execute("SELECT 1 FROM users").fetchone() is None:
                _seed(connection)
    finally:
        connection.close()


def _seed(connection):
    """Insert the default administrator and fictitious demo records."""
    salt = secrets.token_bytes(16)
    connection.execute(
        "INSERT INTO users (username, salt, hash) VALUES (?, ?, ?)",
        ("admin", salt, hash_password("admin123", salt)),
    )

    today = dt.date.today()

    def days_ago(days):
        return (today - dt.timedelta(days=days)).isoformat()

    patients = [
        ("Rahul Sharma", 34, "Male", "90000 00001", "B+", "Fever"),
        ("Priya Verma", 28, "Female", "90000 00002", "O+", "Migraine"),
        ("Amit Kumar", 52, "Male", "90000 00003", "A+", "Diabetes"),
        ("Sneha Gupta", 41, "Female", "90000 00004", "AB+", "Fracture"),
        ("Imran Khan", 63, "Male", "90000 00005", "O-", "Heart checkup"),
        ("Anjali Singh", 9, "Female", "90000 00006", "B-", "Cough"),
    ]
    doctors = [
        ("Dr. Neha Kapoor", "Cardiology", "90000 10001", 800, "Available"),
        ("Dr. Arjun Mehta", "Neurology", "90000 10002", 900, "Available"),
        ("Dr. Farah Ali", "Pediatrics", "90000 10003", 500, "Available"),
        ("Dr. Vikram Rao", "Orthopedics", "90000 10004", 700, "On Leave"),
    ]
    # (patient_id, doctor_id, date, time, status)
    appointments = [
        (5, 1, days_ago(0), "10:00", "Scheduled"),
        (2, 2, days_ago(0), "11:30", "Scheduled"),
        (6, 3, days_ago(0), "12:15", "Completed"),
        (3, 1, days_ago(1), "09:30", "Completed"),
        (4, 4, days_ago(3), "16:00", "Cancelled"),
    ]

    for values in patients:
        insert(connection, "patients", values)
    for values in doctors:
        insert(connection, "doctors", values)
    for values in appointments:
        insert(connection, "appointments", values)

    occupied = {101: 1, 102: 4, 109: 5}  # room number -> patient id
    room_types = [("General", 1000), ("Private", 2500), ("ICU", 6000)]
    for index in range(12):
        number = 101 + index
        room_type, charge = room_types[index // 4]
        patient_id = occupied.get(number)
        admitted_on = days_ago(2) if patient_id else None
        insert(connection, "rooms", (str(number), room_type, charge, patient_id, admitted_on))

    for index, amount in enumerate([4200, 6800, 3500, 9100, 5600, 12400, 7800]):
        status = "Pending" if index in (2, 5) else "Paid"
        insert(connection, "bills",
               (index % 6 + 1, "Treatment charges", amount, days_ago(6 - index), status))
