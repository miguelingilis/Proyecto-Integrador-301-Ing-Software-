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
