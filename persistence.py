import os
import sqlite3
from contextlib import contextmanager

import pandas as pd

try:
    from pymongo import MongoClient
except ImportError:
    MongoClient = None


class LocalStore:
    def __init__(self, project_dir):
        self.project_dir = project_dir
        self.database_path = os.path.join(project_dir, "earthscape.db")

    @contextmanager
    def connection(self):
        connection = sqlite3.connect(self.database_path)
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def initialize(self):
        with self.connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS climate_readings (
                    Date TEXT,
                    Station TEXT,
                    Temperature_C REAL,
                    CO2_ppm REAL,
                    Humidity_Pct REAL,
                    Wind_kmh REAL
                );
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    Time TEXT,
                    Station TEXT,
                    Metric TEXT,
                    Value TEXT,
                    Severity TEXT
                );
                CREATE TABLE IF NOT EXISTS tickets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id TEXT,
                    submitted_by TEXT,
                    category TEXT,
                    priority TEXT,
                    message TEXT,
                    status TEXT
                );
                """
            )

    def load_climate(self):
        with self.connection() as connection:
            table = connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='climate_readings'"
            ).fetchone()
            if not table:
                return pd.DataFrame()
            frame = pd.read_sql_query("SELECT * FROM climate_readings LIMIT 100000", connection)
        if not frame.empty:
            frame["Date"] = pd.to_datetime(frame["Date"])
        return frame

    def save_climate(self, frame):
        with self.connection() as connection:
            connection.execute("DELETE FROM climate_readings")
            frame.to_sql("climate_readings", connection, if_exists="append", index=False)

    def load_alerts(self):
        with self.connection() as connection:
            frame = pd.read_sql_query(
                "SELECT Time, Station, Metric, Value, Severity FROM alerts ORDER BY id DESC",
                connection,
            )
        return frame.to_dict("records") if not frame.empty else []

    def save_alert(self, alert):
        with self.connection() as connection:
            connection.execute(
                "INSERT INTO alerts (Time, Station, Metric, Value, Severity) VALUES (?, ?, ?, ?, ?)",
                (
                    alert["Time"],
                    alert["Station"],
                    alert["Metric"],
                    alert["Value"],
                    alert["Severity"],
                ),
            )

    def load_tickets(self):
        with self.connection() as connection:
            frame = pd.read_sql_query(
                "SELECT ticket_id, submitted_by, category, priority, message, status "
                "FROM tickets ORDER BY id DESC",
                connection,
            )
        if frame.empty:
            return []
        frame = frame.rename(
            columns={
                "ticket_id": "Ticket ID",
                "submitted_by": "Submitted By",
                "category": "Category",
                "priority": "Priority",
                "message": "Message",
                "status": "Status",
            }
        )
        return frame.to_dict("records")

    def save_ticket(self, ticket):
        with self.connection() as connection:
            connection.execute(
                "INSERT INTO tickets "
                "(ticket_id, submitted_by, category, priority, message, status) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    ticket["Ticket ID"],
                    ticket["Submitted By"],
                    ticket["Category"],
                    ticket["Priority"],
                    ticket["Message"],
                    ticket["Status"],
                ),
            )


class MongoStore:
    def __init__(self, uri=None, database=None):
        if MongoClient is None:
            raise RuntimeError("pymongo is not installed")
        self.client = MongoClient(uri or os.getenv("MONGODB_URI"), serverSelectionTimeoutMS=5000)
        self.database = self.client[database or os.getenv("MONGODB_DATABASE", "earthscape")]

    def initialize(self):
        self.database["alerts"].create_index([("Time", -1)])
        self.database["tickets"].create_index([("Ticket ID", 1)], unique=True)
        self.database["climate_readings"].create_index([("Station", 1), ("Date", -1)])
        self.database["climate_readings"].create_index([("Date", -1)])

    def load_climate(self):
        records = list(self.database["climate_readings"].find({}, {"_id": 0}).limit(100000))
        frame = pd.DataFrame(records)
        if not frame.empty:
            frame["Date"] = pd.to_datetime(frame["Date"])
        return frame

    def save_climate(self, frame):
        collection = self.database["climate_readings"]
        records = frame.copy()
        records["Date"] = records["Date"].astype(str)
        collection.delete_many({})
        if not records.empty:
            collection.insert_many(records.to_dict("records"))

    def load_alerts(self):
        return list(self.database["alerts"].find({}, {"_id": 0}).sort("Time", -1).limit(1000))

    def save_alert(self, alert):
        self.database["alerts"].insert_one(dict(alert))

    def load_tickets(self):
        return list(self.database["tickets"].find({}, {"_id": 0}).sort("_id", -1).limit(1000))

    def save_ticket(self, ticket):
        self.database["tickets"].insert_one(dict(ticket))
