from datetime import datetime
import platform
import re
import threading
from urllib.parse import urlparse
import customtkinter as ctk
import pyodbc


class ServerMonitorApp(ctk.CTk):
    def __init__(
        self,
        server: str = r"LAPTOP-NU0GKK53\SQLEXPRESS04",
        database: str = "ServerMonitorDB",
        driver: str = "ODBC Driver 18 for SQL Server",
    ):
        super().__init__()
        self.title("Monitor de Servidores")
        self.geometry("720x460")

        self.conn_str = (
            f"DRIVER={{{driver}}};"
            f"SERVER={server};"
            f"DATABASE={database};"
            "Trusted_Connection=yes;"
            "TrustServerCertificate=yes;"
        )
        self._db_lock = threading.Lock()
        self._is_checking = False

        self._build_ui()
        self._load_recent_logs()

    def _connect_db(self) -> pyodbc.Connection:
        return pyodbc.connect(self.conn_str, timeout=10)

    def _save_log(self, host: str, latency_ms: float | None, status: str) -> None:
        with self._db_lock:
            with self._connect_db() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO dbo.ping_logs (host, latency_ms, status)
                        VALUES (?, ?, ?)
                        """,
                        (host, latency_ms, status),
                    )
                conn.commit()
