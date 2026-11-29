import platform
import re
import sqlite3
import subprocess
import threading
import customtkinter as ctk


class ServerMonitorApp(ctk.CTk):
    def __init__(self, db_path: str = "server_monitor.db"):
        super().__init__()
        self.title("Monitor de Servidores")
        self.geometry("680x420")
        self.db_path = db_path
        self._init_db()
        self._build_ui()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ping_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    host TEXT NOT NULL,
                    latency_ms REAL,
                    status TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
