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
