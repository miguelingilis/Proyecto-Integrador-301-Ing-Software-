from datetime import datetime
import platform
import re
import subprocess
import threading
from urllib.parse import urlparse
import customtkinter as ctk
import pyodbc


class ServerMonitorApp(ctk.CTk):
    def __init__(
        self,
        server: str = r"LAPTOP-NU0GKK53\SQLEXPRESS04",
        database: str = "ServerMonitorDB",
    ):
        super().__init__()
        self.title("Monitor de Servidores")
        self.geometry("700x450")

        self.server = server
        self.database = database
        self.driver = self._get_sql_driver()
        self.conn_str = (
            f"DRIVER={{{self.driver}}};"
            f"SERVER={self.server};"
            f"DATABASE={self.database};"
            "Trusted_Connection=yes;"
            "TrustServerCertificate=yes;"
        )

        self._db_lock = threading.Lock()
        self._is_checking = False

        self._build_ui()
        self._load_recent_logs()

    @staticmethod
    def _get_sql_driver() -> str:
        drivers = [d for d in pyodbc.drivers() if "SQL Server" in d]
        if not drivers:
            raise RuntimeError("No se encontró un ODBC Driver for SQL Server instalado.")
        for preferred in (
            "ODBC Driver 18 for SQL Server",
            "ODBC Driver 17 for SQL Server",
            "ODBC Driver 13 for SQL Server",
        ):
            if preferred in drivers:
                return preferred
        return drivers[-1]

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

    def _fetch_recent_logs(self, limit: int = 15) -> list[dict]:
        with self._db_lock:
            with self._connect_db() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT TOP (?) host, latency_ms, status, created_at
                        FROM dbo.ping_logs
                        ORDER BY id DESC
                        """,
                        (limit,),
                    )
                    rows = cursor.fetchall()

        return [
            {
                "host": r.host,
                "latency_ms": r.latency_ms,
                "status": r.status,
                "created_at": str(r.created_at),
            }
            for r in reversed(rows)
        ]

    @staticmethod
    def _normalize_host(raw_host: str) -> str | None:
        cleaned = raw_host.strip()
        if not cleaned:
            return None

        if "://" in cleaned:
            parsed = urlparse(cleaned)
            cleaned = parsed.hostname or ""
        else:
            cleaned = cleaned.split("/")[0].strip()

        if not cleaned or any(ch.isspace() for ch in cleaned):
            return None

        if not re.fullmatch(r"[A-Za-z0-9.-]+", cleaned):
            return None

        return cleaned

    def _run_ping(self, host: str) -> tuple[float | None, str]:
        system = platform.system().lower()
        if system == "windows":
            cmd = ["ping", "-n", "1", "-w", "1500", host]
        else:
            cmd = ["ping", "-c", "1", "-W", "2", host]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=5,
            )
            output = f"{result.stdout}\n{result.stderr}"

            if result.returncode == 0:
                match = re.search(
                    r"(?:time|tiempo)\s*(?:[=<]|is\s*)?\s*(\d+(?:[.,]\d+)?)\s*ms",
                    output,
                    re.IGNORECASE,
                )
                if match:
                    latency = float(match.group(1).replace(",", "."))
                    return latency, "ONLINE"

                if re.search(r"(?:time|tiempo)\s*<\s*1\s*ms", output, re.IGNORECASE):
                    return 0.5, "ONLINE"

                return None, "ONLINE"

            return None, "OFFLINE"
        except subprocess.TimeoutExpired:
            return None, "TIMEOUT"
        except Exception:
            return None, "ERROR"

    def _build_ui(self) -> None:
        top_frame = ctk.CTkFrame(self)
        top_frame.pack(fill="x", padx=16, pady=16)

        self.host_entry = ctk.CTkEntry(
            top_frame,
            placeholder_text="Ej. 8.8.8.8 o google.com",
        )
        self.host_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.host_entry.bind("<Return>", lambda _event: self._on_check_click())

        self.check_btn = ctk.CTkButton(
            top_frame,
            text="Probar host",
            command=self._on_check_click,
        )
        self.check_btn.pack(side="left")

        self.status_label = ctk.CTkLabel(
            self,
            text="Estado: En espera",
            font=("Arial", 16, "bold"),
        )
        self.status_label.pack(pady=(8, 4))

        self.latency_label = ctk.CTkLabel(self, text="Latencia: -- ms")
        self.latency_label.pack(pady=(0, 12))

        self.log_box = ctk.CTkTextbox(self, height=240)
        self.log_box.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    def _load_recent_logs(self) -> None:
        try:
            rows = self._fetch_recent_logs(limit=15)
        except Exception as exc:
            self.status_label.configure(
                text="Estado: Error de BD",
                text_color="#e74c3c",
            )
            self.log_box.insert("end", f"[ERROR BD] {exc}\n")
            return

        for row in rows:
            latency_text = (
                f"{row['latency_ms']:.2f} ms" if row["latency_ms"] is not None else "N/A"
            )
            line = (
                f"[{row['created_at']}] {row['host']} -> "
                f"{row['status']} ({latency_text})\n"
            )
            self.log_box.insert("end", line)
        self.log_box.see("end")

    def _on_check_click(self) -> None:
        if self._is_checking:
            return

        host = self._normalize_host(self.host_entry.get())
        if not host:
            self.status_label.configure(
                text="Estado: Host inválido (usa dominio o IP)",
                text_color="#f39c12",
            )
            return

        self._is_checking = True
        self.check_btn.configure(state="disabled")
        self.status_label.configure(
            text="Estado: Consultando...",
            text_color=("#1f2937", "#e5e7eb"),
        )

        threading.Thread(
            target=self._worker,
            args=(host,),
            daemon=True,
        ).start()

    def _worker(self, host: str) -> None:
        try:
            latency, status = self._run_ping(host)
            self._save_log(host, latency, status)
            db_error = None
        except Exception as exc:
            latency, status = None, "ERROR BD"
            db_error = str(exc)

        self.after(0, lambda: self._update_ui(host, latency, status, db_error))

    def _update_ui(
        self,
        host: str,
        latency: float | None,
        status: str,
        db_error: str | None = None,
    ) -> None:
        color = "#2ecc71" if status == "ONLINE" else "#e74c3c"
        latency_text = f"{latency:.2f} ms" if latency is not None else "N/A"
        now_str = datetime.now().strftime("%H:%M:%S")

        self.status_label.configure(text=f"Estado: {status}", text_color=color)
        self.latency_label.configure(text=f"Latencia: {latency_text}")

        if db_error:
            self.log_box.insert("end", f"[{now_str}] {host} -> ERROR BD: {db_error}\n")
        else:
            self.log_box.insert(
                "end",
                f"[{now_str}] {host} -> {status} ({latency_text})\n",
            )

        self.log_box.see("end")
        self._is_checking = False
        self.check_btn.configure(state="normal")


if __name__ == "__main__":
    app = ServerMonitorApp()
    app.mainloop()
