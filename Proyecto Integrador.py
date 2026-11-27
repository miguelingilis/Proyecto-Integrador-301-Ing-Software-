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

    def _save_log(self, host: str, latency_ms: float | None, status: str) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO ping_logs (host, latency_ms, status) VALUES (?, ?, ?)",
                (host, latency_ms, status),
            )

    def _run_ping(self, host: str) -> tuple[float | None, str]:
        system = platform.system().lower()
        cmd = ["ping", "-n", "1", "-w", "1500", host] if system == "windows" else ["ping", "-c", "1", "-W", "2", host]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=4)
            output = f"{result.stdout}\n{result.stderr}"
            if result.returncode == 0:
                match = re.search(r"(?:time|tiempo)[=<]?\s*(\d+(?:\.\d+)?)\s*ms", output, re.IGNORECASE)
                latency = float(match.group(1)) if match else None
                return latency, "ONLINE"
            return None, "OFFLINE"
        except Exception:
            return None, "ERROR"

    def _build_ui(self) -> None:
        top_frame = ctk.CTkFrame(self)
        top_frame.pack(fill="x", padx=16, pady=16)

        self.host_entry = ctk.CTkEntry(top_frame, placeholder_text="Ej. 8.8.8.8 o google.com")
        self.host_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.check_btn = ctk.CTkButton(top_frame, text="Probar host", command=self._on_check_click)
        self.check_btn.pack(side="left")

        self.status_label = ctk.CTkLabel(self, text="Estado: En espera", font=("Arial", 16, "bold"))
        self.status_label.pack(pady=(8, 4))

        self.latency_label = ctk.CTkLabel(self, text="Latencia: -- ms")
        self.latency_label.pack(pady=(0, 12))

        self.log_box = ctk.CTkTextbox(self, height=220)
        self.log_box.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    def _on_check_click(self) -> None:
        host = self.host_entry.get().strip()
        if not host:
            self.status_label.configure(text="Estado: Ingresa un host")
            return

        self.check_btn.configure(state="disabled")
        self.status_label.configure(text="Estado: Consultando...")
        threading.Thread(target=self._worker, args=(host,), daemon=True).start()

    def _worker(self, host: str) -> None:
        latency, status = self._run_ping(host)
        self._save_log(host, latency, status)
        self.after(0, lambda: self._update_ui(host, latency, status))

    def _update_ui(self, host: str, latency: float | None, status: str) -> None:
        color = "#2ecc71" if status == "ONLINE" else "#e74c3c"
        latency_text = f"{latency:.2f} ms" if latency is not None else "N/A"

        self.status_label.configure(text=f"Estado: {status}", text_color=color)
        self.latency_label.configure(text=f"Latencia: {latency_text}")
        self.log_box.insert("end", f"{host} -> {status} ({latency_text})\n")
        self.log_box.see("end")
        self.check_btn.configure(state="normal")


if __name__ == "__main__":
    app = ServerMonitorApp()
    app.mainloop()