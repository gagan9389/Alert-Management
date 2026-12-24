from contextlib import contextmanager
import ctypes
from datetime import datetime
import os
import subprocess
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
import mysql.connector
import psutil
from mysql.connector import Error
from config import DBConfig


class DatabaseManager:
    """Manages MySQL connections, schema initialization, and alert queries."""

    def __init__(self, config: Optional[DBConfig] = None) -> None:
        self.config = config or DBConfig()

    def _connect(self, include_db: bool = True):
        kwargs: Dict[str, Any] = {
            "host": self.config.host,
            "port": self.config.port,
            "user": self.config.user,
            "password": self.config.password,
            "connection_timeout": 5,
        }
        if include_db:
            kwargs["database"] = self.config.database
        return mysql.connector.connect(**kwargs)

    @contextmanager
    def cursor(self, dictionary: bool = True):
        conn = self._connect(include_db=True)
        try:
            cur = conn.cursor(dictionary=dictionary)
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()
            conn.close()

    def test_connection(self) -> Tuple[bool, str]:
        try:
            conn = self._connect(include_db=True)
            conn.close()
            return True, "Connected to Database"
        except Error as exc:
            return False, f"Disconnected: {exc.msg}"

    def initialize_schema_and_seed(self) -> None:
        """Create database, tables, and seed initial data if empty."""
        conn = self._connect(include_db=False)
        try:
            cur = conn.cursor()
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{self.config.database}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            conn.commit()
            cur.close()
        finally:
            conn.close()

        with self.cursor(dictionary=False) as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS applications (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL UNIQUE,
                    status ENUM('Running', 'Stopped', 'Error') NOT NULL DEFAULT 'Running',
                    last_heartbeat DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    process_match VARCHAR(255) NULL
                )
                """
            )
            cur.execute("SHOW COLUMNS FROM applications LIKE 'process_match'")
            if not cur.fetchone():
                cur.execute("ALTER TABLE applications ADD COLUMN process_match VARCHAR(255) NULL")
            for col, col_def in [
                ("launch_cmd", "VARCHAR(500) NULL"),
                ("working_dir", "VARCHAR(500) NULL"),
                ("pid", "INT NULL"),
                ("sound_enabled", "TINYINT(1) NOT NULL DEFAULT 1"),
                ("sound_type", "VARCHAR(255) NOT NULL DEFAULT 'Siren (Two-Tone)'"),
                ("sound_volume", "INT NOT NULL DEFAULT 100"),
            ]:
                cur.execute(f"SHOW COLUMNS FROM applications LIKE '{col}'")
                if not cur.fetchone():
                    cur.execute(f"ALTER TABLE applications ADD COLUMN {col} {col_def}")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS cameras (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL UNIQUE,
                    stream_url VARCHAR(255) NOT NULL,
                    is_active TINYINT(1) NOT NULL DEFAULT 1
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS alerts (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    application_id INT NOT NULL,
                    camera_id INT NOT NULL,
                    alert_type VARCHAR(50) NOT NULL,
                    details VARCHAR(255) NOT NULL,
                    status ENUM('Active', 'Acknowledged', 'Resolved') NOT NULL DEFAULT 'Active',
                    snapshot_path VARCHAR(255) NULL,
                    snapshot_blob LONGBLOB NULL,
                    video_stream_url VARCHAR(255) NULL,
                    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
                    FOREIGN KEY (camera_id) REFERENCES cameras(id) ON DELETE CASCADE
                )
                """
            )
            cur.execute("ALTER TABLE alerts MODIFY alert_type VARCHAR(50) NOT NULL")
            cur.execute("SHOW COLUMNS FROM alerts LIKE 'snapshot_blob'")
            if not cur.fetchone():
                cur.execute("ALTER TABLE alerts ADD COLUMN snapshot_blob LONGBLOB NULL AFTER snapshot_path")
            cur.execute("SHOW COLUMNS FROM alerts LIKE 'action_taken'")
            if not cur.fetchone():
                cur.execute("ALTER TABLE alerts ADD COLUMN action_taken VARCHAR(500) NULL AFTER status")

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS sync_state (
                    source_name VARCHAR(100) PRIMARY KEY,
                    last_id INT NOT NULL DEFAULT 0
                )
                """
            )

        self._seed_if_empty()

    def _seed_if_empty(self) -> None:
        with self.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM applications")
            if cur.fetchone()["cnt"] == 0:
                cur.executemany(
                    "INSERT INTO applications (name, status) VALUES (%s, %s)",
                    [
                        ("Restricted Area Detection", "Running"),
                        ("Crowd Detection", "Running"),
                    ],
                )

            cur.execute("SELECT COUNT(*) AS cnt FROM cameras")
            if cur.fetchone()["cnt"] == 0:
                cur.executemany(
                    "INSERT INTO cameras (name, stream_url, is_active) VALUES (%s, %s, %s)",
                    [
                        ("Camera 1", "rtsp://localhost:8554/cam1", 1),
                        ("Camera 2", "rtsp://localhost:8554/cam2", 1),
                        ("Camera 3", "rtsp://localhost:8554/cam3", 1),
                        ("Camera 4", "rtsp://localhost:8554/cam4", 1),
                    ],
                )

    def get_kpis(self) -> Dict[str, int]:
        with self.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*) AS total_alerts,
                    SUM(CASE WHEN status = 'Active' THEN 1 ELSE 0 END) AS active_alerts,
                    SUM(CASE WHEN status = 'Resolved' THEN 1 ELSE 0 END) AS resolved_alerts,
                    SUM(CASE WHEN status IN ('Active', 'Acknowledged') THEN 1 ELSE 0 END) AS pending_alerts
                FROM alerts
                """
            )
            row = cur.fetchone() or {}
            return {
                "active": int(row.get("active_alerts") or 0),
                "total": int(row.get("total_alerts") or 0),
                "resolved": int(row.get("resolved_alerts") or 0),
                "pending": int(row.get("pending_alerts") or 0),
            }

    def get_alerts(
        self,
        limit: Optional[int] = None,
        status_filter: Optional[str] = None,
        type_filter: Optional[str] = None,
        search_text: Optional[str] = None,
        date_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT
                a.id,
                a.timestamp,
                app.name AS application,
                cam.name AS camera,
                a.alert_type,
                a.details,
                a.status,
                a.snapshot_path,
                a.video_stream_url
            FROM alerts a
            JOIN applications app ON a.application_id = app.id
            JOIN cameras cam ON a.camera_id = cam.id
            WHERE 1=1
        """
        params: List[Any] = []
        if status_filter and status_filter != "All":
            query += " AND a.status = %s"
            params.append(status_filter)
        if type_filter and type_filter != "All":
            query += " AND a.alert_type = %s"
            params.append(type_filter)
        if search_text:
            query += " AND (a.details LIKE %s OR app.name LIKE %s OR cam.name LIKE %s)"
            like = f"%{search_text}%"
            params.extend([like, like, like])
        if date_filter:
            query += " AND DATE(a.timestamp) = %s"
            params.append(date_filter)

        query += " ORDER BY a.timestamp DESC, a.id DESC"
        if limit is not None:
            query += " LIMIT %s"
            params.append(limit)

        with self.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall()

    def get_alert_analytics(self) -> Dict[str, List[Dict[str, Any]]]:
        """Return alert counts grouped by camera and by alert_type."""
        with self.cursor() as cur:
            cur.execute(
                """
                SELECT cam.name AS label, COUNT(*) AS cnt
                FROM alerts a
                JOIN cameras cam ON a.camera_id = cam.id
                GROUP BY cam.name
                ORDER BY cnt DESC
                LIMIT 6
                """
            )
            by_camera = cur.fetchall()

            cur.execute(
                """
                SELECT alert_type AS label, COUNT(*) AS cnt
                FROM alerts
                GROUP BY alert_type
                ORDER BY cnt DESC
                LIMIT 6
                """
            )
            by_type = cur.fetchall()

        return {"by_camera": by_camera, "by_type": by_type}

    def get_applications(self) -> List[Dict[str, Any]]:
        with self.cursor() as cur:
            cur.execute(
                "SELECT id, name, status, last_heartbeat, launch_cmd, sound_enabled, sound_type, sound_volume FROM applications ORDER BY id"
            )
            return cur.fetchall()

    def update_app_sound(
        self, app_id: int, enabled: bool, sound_type: str = "Siren (Two-Tone)", volume: int = 100
    ) -> None:
        with self.cursor() as cur:
            cur.execute(
                "UPDATE applications SET sound_enabled = %s, sound_type = %s, sound_volume = %s WHERE id = %s",
                (1 if enabled else 0, sound_type, max(0, min(100, int(volume))), app_id),
            )

    def add_application(self, name: str, db_name: str, exe_path: str) -> Tuple[bool, str]:
        """Insert a new application into alert_monitor.applications and append db_name:name to .env."""
        if not name:
            return False, "Application Name is required."

        working_dir = os.path.dirname(exe_path) if exe_path else None
        process_match = os.path.basename(exe_path) if exe_path else None

        try:
            with self.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO applications (name, status, launch_cmd, working_dir, process_match)
                    VALUES (%s, 'Stopped', %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        launch_cmd = VALUES(launch_cmd),
                        working_dir = VALUES(working_dir),
                        process_match = VALUES(process_match)
                    """,
                    (name, exe_path or None, working_dir, process_match),
                )
        except Error as exc:
            return False, f"Database error: {exc.msg}"

        if db_name:
            env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
            try:
                lines = []
                if os.path.isfile(env_path):
                    with open(env_path, "r", encoding="utf-8") as f:
                        lines = f.read().splitlines()
                entry = f"{db_name}:{name}"
                updated = False
                for i, line in enumerate(lines):
                    if line.startswith("SOURCE_DATABASES="):
                        val = line.split("=", 1)[1].strip()
                        if db_name not in val:
                            lines[i] = f"SOURCE_DATABASES={val},{entry}" if val else f"SOURCE_DATABASES={entry}"
                        updated = True
                        break
                if not updated:
                    lines.append(f"SOURCE_DATABASES={entry}")
                with open(env_path, "w", encoding="utf-8") as f:
                    f.write("\n".join(lines) + "\n")
            except OSError as exc:
                return True, f"Added '{name}' to database, but failed to update .env: {exc}"

        return True, f"Added application '{name}' successfully."

    def remove_application(self, app_id: int, app_name: str) -> Tuple[bool, str]:
        """Remove an application from alert_monitor.applications and .env SOURCE_DATABASES."""
        try:
            with self.cursor() as cur:
                cur.execute("DELETE FROM applications WHERE id = %s", (app_id,))
        except Error as exc:
            return False, f"Database error: {exc.msg}"

        env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
        if os.path.isfile(env_path):
            try:
                with open(env_path, "r", encoding="utf-8") as f:
                    lines = f.read().splitlines()
                for i, line in enumerate(lines):
                    if line.startswith("SOURCE_DATABASES="):
                        val = line.split("=", 1)[1].strip()
                        kept = [
                            item.strip()
                            for item in val.split(",")
                            if item.strip() and not item.strip().endswith(f":{app_name}")
                        ]
                        lines[i] = f"SOURCE_DATABASES={','.join(kept)}"
                        break
                with open(env_path, "w", encoding="utf-8") as f:
                    f.write("\n".join(lines) + "\n")
            except OSError as exc:
                return True, f"Removed '{app_name}' from database, but failed to update .env: {exc}"

        return True, f"Removed application '{app_name}' successfully."

    def get_camera_count(self) -> int:
        with self.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM cameras WHERE is_active = 1")
            return int(cur.fetchone()["cnt"])

    def get_cameras(self) -> List[Dict[str, Any]]:
        with self.cursor() as cur:
            cur.execute("SELECT id, name, stream_url, is_active FROM cameras ORDER BY id")
            return cur.fetchall()

    def get_all_source_cameras(self) -> List[Dict[str, Any]]:
        """Fetch cameras from all configured SOURCE_DATABASES."""
        all_cams: List[Dict[str, Any]] = []
        for source_db, app_name in self.config.get_source_databases():
            try:
                conn = mysql.connector.connect(
                    host=self.config.host,
                    port=self.config.port,
                    user=self.config.user,
                    password=self.config.password,
                    database=source_db,
                    connection_timeout=3,
                )
                cur = conn.cursor(dictionary=True)
                cur.execute("SELECT cameName, location, status FROM camera ORDER BY id")
                for row in cur.fetchall():
                    all_cams.append({
                        "app": app_name,
                        "name": row["cameName"],
                        "location": row.get("location") or "",
                        "is_active": int(row.get("status") or 0) == 1,
                    })
                cur.close()
                conn.close()
            except Error:
                continue
        return all_cams or self.get_cameras()

    def get_latest_active_alert(self) -> Optional[Dict[str, Any]]:
        with self.cursor() as cur:
            cur.execute(
                """
                SELECT
                    a.id, a.timestamp, app.name AS application, cam.name AS camera,
                    a.alert_type, a.details, a.status, a.snapshot_path, a.snapshot_blob, a.video_stream_url
                FROM alerts a
                JOIN applications app ON a.application_id = app.id
                JOIN cameras cam ON a.camera_id = cam.id
                WHERE a.status = 'Active'
                ORDER BY a.timestamp DESC, a.id DESC
                LIMIT 1
                """
            )
            return cur.fetchone()

    def update_alert_status(self, alert_id: int, new_status: str, action_taken: Optional[str] = None) -> None:
        with self.cursor() as cur:
            if action_taken is not None:
                cur.execute(
                    "UPDATE alerts SET status = %s, action_taken = %s WHERE id = %s",
                    (new_status, action_taken.strip() or None, alert_id),
                )
            else:
                cur.execute("UPDATE alerts SET status = %s WHERE id = %s", (new_status, alert_id))

    def mark_all_alerts_read(self, action_taken: Optional[str] = None) -> int:
        with self.cursor() as cur:
            if action_taken is not None:
                cur.execute(
                    "UPDATE alerts SET status = 'Acknowledged', action_taken = %s WHERE status = 'Active'",
                    (action_taken.strip() or None,),
                )
            else:
                cur.execute("UPDATE alerts SET status = 'Acknowledged' WHERE status = 'Active'")
            return cur.rowcount

    def cleanup_old_alerts(self) -> int:
        """Delete alerts older than retention_hours (default 24h)."""
        hours = self.config.retention_hours
        if hours <= 0:
            return 0
        with self.cursor() as cur:
            cur.execute(
                "DELETE FROM alerts WHERE timestamp < NOW() - INTERVAL %s HOUR",
                (hours,),
            )
            return cur.rowcount

    def update_application_statuses(self) -> None:
        """Check local running processes against applications.launch_cmd / process_match."""
        with self.cursor() as cur:
            cur.execute(
                "SELECT id, process_match, launch_cmd FROM applications "
                "WHERE (process_match IS NOT NULL AND process_match != '') "
                "OR (launch_cmd IS NOT NULL AND launch_cmd != '')"
            )
            apps = cur.fetchall()

        if not apps:
            return

        running_exes = set()
        running_names = set()
        for proc in psutil.process_iter(["name", "exe"]):
            try:
                name = proc.info.get("name")
                exe = proc.info.get("exe")
                if name:
                    running_names.add(name.lower())
                if exe:
                    running_exes.add(os.path.normpath(exe).lower())
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        with self.cursor() as cur:
            for app in apps:
                cmd = (app.get("launch_cmd") or "").strip()
                needle = (app.get("process_match") or "").strip().lower()
                if cmd and cmd.lower().endswith(".exe"):
                    norm_cmd = os.path.normpath(cmd).lower()
                    is_running = norm_cmd in running_exes
                else:
                    is_running = bool(needle) and any(needle in n for n in running_names)

                if is_running:
                    cur.execute(
                        "UPDATE applications SET status = 'Running', last_heartbeat = NOW() WHERE id = %s",
                        (app["id"],),
                    )
                else:
                    cur.execute(
                        "UPDATE applications SET status = 'Stopped' WHERE id = %s",
                        (app["id"],),
                    )

    def _find_app_pids(self, pid: Optional[int], process_match: str) -> set:
        target_pids = set()
        if pid:
            target_pids.add(int(pid))
        needle = (process_match or "").strip().lower()
        if needle:
            for proc in psutil.process_iter(["pid", "name"]):
                try:
                    if needle in (proc.info.get("name") or "").lower():
                        target_pids.add(proc.info["pid"])
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
        return target_pids

    def _hide_app_windows_async(self, pid: int, process_match: str) -> None:
        """Poll briefly after launch and hide the app's window from the taskbar."""
        def _worker():
            user32 = ctypes.windll.user32
            GWL_EXSTYLE = -20
            WS_EX_TOOLWINDOW = 0x00000080
            WS_EX_APPWINDOW = 0x00040000
            for _ in range(30):
                time.sleep(0.5)
                pids = self._find_app_pids(pid, process_match)
                if not pids:
                    continue

                @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
                def _cb(hwnd, _lparam):
                    p = ctypes.c_ulong()
                    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
                    if p.value in pids and user32.GetWindowTextLengthW(hwnd) > 0:
                        user32.ShowWindow(hwnd, 0)  # SW_HIDE
                        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, (style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW)
                    return True

                user32.EnumWindows(_cb, 0)

        threading.Thread(target=_worker, daemon=True).start()

    def start_application(self, app_id: int) -> Tuple[bool, str]:
        """Launch an application using its configured launch_cmd and working_dir."""
        with self.cursor() as cur:
            cur.execute("SELECT name, launch_cmd, working_dir, process_match FROM applications WHERE id = %s", (app_id,))
            app = cur.fetchone()
        if not app or not (app.get("launch_cmd") or "").strip():
            return False, "No launch_cmd configured in alert_monitor.applications for this app."

        cmd = app["launch_cmd"].strip()
        cwd = (app.get("working_dir") or "").strip() or None
        try:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0  # SW_HIDE: run in background without showing on taskbar
            if cmd.lower().endswith(".exe"):
                proc = subprocess.Popen(
                    [cmd],
                    cwd=cwd,
                    shell=False,
                    startupinfo=si,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            else:
                proc = subprocess.Popen(
                    cmd,
                    cwd=cwd,
                    shell=True,
                    startupinfo=si,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            with self.cursor() as cur:
                cur.execute(
                    "UPDATE applications SET status = 'Running', pid = %s, last_heartbeat = NOW() WHERE id = %s",
                    (proc.pid, app_id),
                )
            self._hide_app_windows_async(proc.pid, app.get("process_match") or "")
            return True, f"Started {app['name']} (PID {proc.pid})"
        except Exception as exc:
            return False, f"Failed to start {app['name']}: {exc}"

    def stop_application(self, app_id: int) -> Tuple[bool, str]:
        """Stop an application by pid or process_match."""
        with self.cursor() as cur:
            cur.execute("SELECT name, pid, process_match FROM applications WHERE id = %s", (app_id,))
            app = cur.fetchone()
        if not app:
            return False, "Application not found."

        killed = 0
        pid = app.get("pid")
        needle = (app.get("process_match") or "").strip().lower()

        for proc in psutil.process_iter(["pid", "name", "exe", "cmdline"]):
            try:
                if pid and proc.info["pid"] == pid:
                    proc.terminate()
                    killed += 1
                    continue
                if needle:
                    parts = [
                        proc.info.get("name") or "",
                        proc.info.get("exe") or "",
                        " ".join(proc.info.get("cmdline") or []),
                    ]
                    if needle in " ".join(parts).lower():
                        proc.terminate()
                        killed += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        with self.cursor() as cur:
            cur.execute("UPDATE applications SET status = 'Stopped', pid = NULL WHERE id = %s", (app_id,))
        return True, f"Stopped {app['name']} ({killed} process(es) terminated)"

    def focus_application(self, app_id: int) -> Tuple[bool, str]:
        """Restore and bring an application's window to the foreground."""
        with self.cursor() as cur:
            cur.execute("SELECT name, pid, process_match FROM applications WHERE id = %s", (app_id,))
            app = cur.fetchone()
        if not app:
            return False, "Application not found."

        target_pids = set()
        if app.get("pid"):
            target_pids.add(int(app["pid"]))
        needle = (app.get("process_match") or "").strip().lower()
        if needle:
            for proc in psutil.process_iter(["pid", "name"]):
                try:
                    if needle in (proc.info.get("name") or "").lower():
                        target_pids.add(proc.info["pid"])
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

        if not target_pids:
            return False, f"{app['name']} is not running."

        user32 = ctypes.windll.user32
        found_hwnd = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def _enum_cb(hwnd, _lparam):
            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            length = user32.GetWindowTextLengthW(hwnd)
            if pid.value in target_pids and length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value.strip()
                if title in ("QTrayIconMessageWindow", "Default IME", "MSCTFIME UI", "CicMarshalWnd"):
                    return True
                found_hwnd.append(hwnd)
                return False
            return True

        user32.EnumWindows(_enum_cb, 0)
        if found_hwnd:
            hwnd = found_hwnd[0]
            GWL_EXSTYLE = -20
            WS_EX_TOOLWINDOW = 0x00000080
            WS_EX_APPWINDOW = 0x00040000
            style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if user32.IsWindowVisible(hwnd):
                user32.ShowWindow(hwnd, 0)  # SW_HIDE
                user32.SetWindowLongW(hwnd, GWL_EXSTYLE, (style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW)
                return True, f"Hidden {app['name']}"
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, (style & ~WS_EX_TOOLWINDOW) | WS_EX_APPWINDOW)
            user32.ShowWindow(hwnd, 5)  # SW_SHOW
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
            return True, f"Focused {app['name']}"
        return False, f"No window found for {app['name']}."

    def get_fire_threshold(self) -> int:
        """Read active fire detection threshold (0-100) from talabira_fire_and_smoke_detection.model_config."""
        try:
            conn = mysql.connector.connect(
                host=self.config.host,
                port=self.config.port,
                user=self.config.user,
                password=self.config.password,
                database="talabira_fire_and_smoke_detection",
                connection_timeout=5,
            )
            cur = conn.cursor(dictionary=True)
            cur.execute("SELECT threshold FROM model_config WHERE is_active = 1 ORDER BY id LIMIT 1")
            row = cur.fetchone()
            cur.close()
            conn.close()
            if row and row.get("threshold") is not None:
                return int(round(float(row["threshold"]) * 100))
        except Error:
            pass
        return 85

    def update_fire_threshold(self, pct: int) -> Tuple[bool, str]:
        """Update active fire detection threshold in talabira_fire_and_smoke_detection.model_config."""
        val = round(pct / 100.0, 2)
        try:
            conn = mysql.connector.connect(
                host=self.config.host,
                port=self.config.port,
                user=self.config.user,
                password=self.config.password,
                database="talabira_fire_and_smoke_detection",
                connection_timeout=5,
            )
            cur = conn.cursor()
            cur.execute("UPDATE model_config SET threshold = %s WHERE is_active = 1", (val,))
            conn.commit()
            cur.close()
            conn.close()
            return True, f"Updated Fire & Smoke Detection threshold to {pct}% ({val})"
        except Error as exc:
            return False, f"Failed to update model_config: {exc.msg}"

    def get_telegram_config(self) -> Tuple[str, str]:
        """Read telegram_id and chat_id from talabira_fire_and_smoke_detection.model_config."""
        try:
            conn = mysql.connector.connect(
                host=self.config.host,
                port=self.config.port,
                user=self.config.user,
                password=self.config.password,
                database="talabira_fire_and_smoke_detection",
                connection_timeout=5,
            )
            cur = conn.cursor(dictionary=True)
            for col in ("telegram_id", "chat_id"):
                cur.execute(f"SHOW COLUMNS FROM model_config LIKE '{col}'")
                if not cur.fetchone():
                    cur.execute(f"ALTER TABLE model_config ADD COLUMN {col} VARCHAR(255) NULL")
            conn.commit()
            cur.execute("SELECT telegram_id, chat_id FROM model_config WHERE is_active = 1 ORDER BY id LIMIT 1")
            row = cur.fetchone()
            cur.close()
            conn.close()
            if row:
                return (row.get("telegram_id") or "", row.get("chat_id") or "")
        except Error:
            pass
        return ("", "")

    def update_telegram_config(self, telegram_id: str, chat_id: str) -> Tuple[bool, str]:
        """Update telegram_id and chat_id in model_config across all connected databases."""
        self.config = DBConfig.from_env()
        tid = telegram_id.strip()
        cid = chat_id.strip()

        source_dbs = []
        for entry in (self.config.source_databases or ()):
            db_name = entry[0] if isinstance(entry, (tuple, list)) else str(entry).split(":", 1)[0].strip()
            if db_name and db_name not in source_dbs:
                source_dbs.append(db_name)
        if "talabira_fire_and_smoke_detection" not in source_dbs:
            source_dbs.insert(0, "talabira_fire_and_smoke_detection")

        updated = []
        errors = []
        for db_name in source_dbs:
            try:
                conn = mysql.connector.connect(
                    host=self.config.host,
                    port=self.config.port,
                    user=self.config.user,
                    password=self.config.password,
                    database=db_name,
                    connection_timeout=5,
                )
                cur = conn.cursor()
                cur.execute("SHOW TABLES LIKE 'model_config'")
                if not cur.fetchone():
                    cur.close()
                    conn.close()
                    continue

                for col in ("telegram_id", "chat_id"):
                    cur.execute(f"SHOW COLUMNS FROM model_config LIKE '{col}'")
                    if not cur.fetchone():
                        cur.execute(f"ALTER TABLE model_config ADD COLUMN {col} VARCHAR(255) NULL")

                cur.execute("SHOW COLUMNS FROM model_config LIKE 'is_active'")
                has_is_active = cur.fetchone() is not None
                if has_is_active:
                    cur.execute(
                        "UPDATE model_config SET telegram_id = %s, chat_id = %s WHERE is_active = 1",
                        (tid, cid),
                    )
                else:
                    cur.execute(
                        "UPDATE model_config SET telegram_id = %s, chat_id = %s",
                        (tid, cid),
                    )
                conn.commit()
                cur.close()
                conn.close()
                updated.append(db_name)
            except Error as exc:
                errors.append(f"{db_name}: {exc.msg}")

        if updated:
            msg = f"Updated Telegram ID & Chat ID in {len(updated)} database(s): {', '.join(updated)}."
            if errors:
                msg += f" Skipped/Errors: {'; '.join(errors)}"
            return True, msg
        if errors:
            return False, f"Failed to update Telegram config: {'; '.join(errors)}"
        return False, "No connected databases with a model_config table were found."

    def get_model_path(self, source_db: str = "talabira_fire_and_smoke_detection") -> str:
        """Read model_path from model_config."""
        try:
            conn = mysql.connector.connect(
                host=self.config.host,
                port=self.config.port,
                user=self.config.user,
                password=self.config.password,
                database=source_db,
                connection_timeout=5,
            )
            cur = conn.cursor(dictionary=True)
            cur.execute("SHOW TABLES LIKE 'model_config'")
            if not cur.fetchone():
                cur.close()
                conn.close()
                return ""
            cur.execute("SHOW COLUMNS FROM model_config LIKE 'model_path'")
            if not cur.fetchone():
                cur.close()
                conn.close()
                return ""
            cur.execute("SHOW COLUMNS FROM model_config LIKE 'is_active'")
            has_is_active = cur.fetchone() is not None
            if has_is_active:
                cur.execute("SELECT model_path FROM model_config WHERE is_active = 1 ORDER BY id LIMIT 1")
            else:
                cur.execute("SELECT model_path FROM model_config ORDER BY id LIMIT 1")
            row = cur.fetchone()
            cur.close()
            conn.close()
            if row and row.get("model_path"):
                return str(row["model_path"])
        except Error:
            pass
        return ""

    def update_model_path(self, model_path: str, source_db: str = "talabira_fire_and_smoke_detection") -> Tuple[bool, str]:
        """Update model_path in model_config."""
        try:
            conn = mysql.connector.connect(
                host=self.config.host,
                port=self.config.port,
                user=self.config.user,
                password=self.config.password,
                database=source_db,
                connection_timeout=5,
            )
            cur = conn.cursor()
            cur.execute("SHOW TABLES LIKE 'model_config'")
            if not cur.fetchone():
                cur.close()
                conn.close()
                return False, f"Table 'model_config' not found in {source_db}."
            cur.execute("SHOW COLUMNS FROM model_config LIKE 'model_path'")
            if not cur.fetchone():
                cur.execute("ALTER TABLE model_config ADD COLUMN model_path VARCHAR(255) NULL")
            cur.execute("SHOW COLUMNS FROM model_config LIKE 'is_active'")
            has_is_active = cur.fetchone() is not None
            if has_is_active:
                cur.execute("UPDATE model_config SET model_path = %s WHERE is_active = 1", (model_path.strip(),))
            else:
                cur.execute("UPDATE model_config SET model_path = %s", (model_path.strip(),))
            conn.commit()
            cur.close()
            conn.close()
            return True, f"Updated model_path in {source_db}.model_config."
        except Error as exc:
            return False, f"Failed to update model_path: {exc.msg}"

    def get_icon_path(self) -> str:
        """Read report_logo_path from talabira_fire_and_smoke_detection.model_config."""
        try:
            conn = mysql.connector.connect(
                host=self.config.host,
                port=self.config.port,
                user=self.config.user,
                password=self.config.password,
                database="talabira_fire_and_smoke_detection",
                connection_timeout=5,
            )
            cur = conn.cursor(dictionary=True)
            cur.execute("SHOW COLUMNS FROM model_config LIKE 'report_logo_path'")
            if not cur.fetchone():
                cur.execute("ALTER TABLE model_config ADD COLUMN report_logo_path VARCHAR(255) NULL")
                conn.commit()
            cur.execute("SELECT report_logo_path FROM model_config WHERE is_active = 1 ORDER BY id LIMIT 1")
            row = cur.fetchone()
            cur.close()
            conn.close()
            if row and row.get("report_logo_path"):
                return row["report_logo_path"]
        except Error:
            pass
        return ""

    def update_icon_path(self, icon_path: str) -> Tuple[bool, str]:
        """Update report_logo_path in talabira_fire_and_smoke_detection.model_config."""
        try:
            conn = mysql.connector.connect(
                host=self.config.host,
                port=self.config.port,
                user=self.config.user,
                password=self.config.password,
                database="talabira_fire_and_smoke_detection",
                connection_timeout=5,
            )
            cur = conn.cursor()
            cur.execute("UPDATE model_config SET report_logo_path = %s WHERE is_active = 1", (icon_path.strip(),))
            conn.commit()
            cur.close()
            conn.close()
            return True, "Updated report_logo_path in model_config."
        except Error as exc:
            return False, f"Failed to update report_logo_path: {exc.msg}"

    def sync_from_fire_smoke_db(self) -> int:
        """Sync new detections and cameras from all configured SOURCE_DATABASES."""
        total_inserted = 0
        for source_db, app_name in self.config.get_source_databases():
            total_inserted += self._sync_single_source_db(source_db, app_name)
        return total_inserted

    def _sync_single_source_db(self, source_db: str, app_name: str) -> int:
        """Sync new detections and cameras from one source database."""
        if not source_db:
            return 0

        try:
            src_conn = mysql.connector.connect(
                host=self.config.host,
                port=self.config.port,
                user=self.config.user,
                password=self.config.password,
                database=source_db,
                connection_timeout=5,
            )
        except Error:
            return 0

        inserted = 0
        try:
            src_cur = src_conn.cursor(dictionary=True)
            src_cur.execute("SELECT cameName, camUrl, status FROM camera")
            src_cameras = src_cur.fetchall()

            with self.cursor() as cur:
                cur.execute(
                    "INSERT IGNORE INTO applications (name, status) VALUES (%s, %s)",
                    (app_name, "Stopped"),
                )
                cur.execute("SELECT id FROM applications WHERE name = %s", (app_name,))
                app_id = cur.fetchone()["id"]

                cam_map: Dict[str, Tuple[int, str]] = {}
                for sc in src_cameras:
                    cname = sc["cameName"]
                    curl = sc["camUrl"]
                    cstatus = int(sc.get("status") or 1)
                    cur.execute(
                        """
                        INSERT INTO cameras (name, stream_url, is_active)
                        VALUES (%s, %s, %s)
                        ON DUPLICATE KEY UPDATE stream_url = VALUES(stream_url), is_active = VALUES(is_active)
                        """,
                        (cname, curl, cstatus),
                    )
                    cur.execute("SELECT id FROM cameras WHERE name = %s", (cname,))
                    cam_map[cname] = (cur.fetchone()["id"], curl)

                src_cur.execute("SHOW TABLES LIKE 'detection'")
                has_detection = src_cur.fetchone() is not None
                if not has_detection:
                    src_cur.execute("SHOW TABLES LIKE 'lprtable'")
                    has_lpr = src_cur.fetchone() is not None
                    if not has_lpr:
                        src_cur.close()
                        return 0
                    det_table = "lprtable"
                else:
                    det_table = "detection"

                cur.execute("SELECT last_id FROM sync_state WHERE source_name = %s", (source_db,))
                row = cur.fetchone()
                if row is None:
                    src_cur.execute(f"SELECT COALESCE(MAX(id), 0) AS max_id FROM {det_table}")
                    max_id = int(src_cur.fetchone()["max_id"])
                    last_id = max(0, max_id - 10)
                    cur.execute(
                        "INSERT INTO sync_state (source_name, last_id) VALUES (%s, %s)",
                        (source_db, last_id),
                    )
                else:
                    last_id = int(row["last_id"])

                if det_table == "lprtable":
                    src_cur.execute(
                        """
                        SELECT
                            id,
                            COALESCE(name, '') AS camloc,
                            camera,
                            COALESCE(NULLIF(objectname, ''), NULLIF(vehicalType, ''), 'ANPR') AS objectname,
                            FullDateTime,
                            COALESCE(vehicalImg, imagedata) AS snapshot,
                            NULL AS snap_path
                        FROM lprtable
                        WHERE id > %s
                        ORDER BY id ASC
                        LIMIT 50
                        """,
                        (last_id,),
                    )
                else:
                    src_cur.execute("SHOW COLUMNS FROM detection LIKE 'snap_path'")
                    has_snap_path = src_cur.fetchone() is not None
                    snap_col = "snap_path" if has_snap_path else "NULL AS snap_path"

                    src_cur.execute(
                        f"""
                        SELECT id, camloc, camera, objectname, FullDateTime, snapshot, {snap_col}
                        FROM detection
                        WHERE id > %s
                        ORDER BY id ASC
                        LIMIT 50
                        """,
                        (last_id,),
                    )
                new_rows = src_cur.fetchall()

                for d in new_rows:
                    cam_name = d.get("camera") or "Camera 1"
                    if cam_name not in cam_map:
                        cur.execute(
                            "INSERT IGNORE INTO cameras (name, stream_url, is_active) VALUES (%s, %s, 1)",
                            (cam_name, ""),
                        )
                        cur.execute("SELECT id, stream_url FROM cameras WHERE name = %s", (cam_name,))
                        c_row = cur.fetchone()
                        cam_map[cam_name] = (c_row["id"], c_row["stream_url"])

                    cam_id, stream_url = cam_map[cam_name]
                    obj_name = (d.get("objectname") or "Fire").strip().title()
                    camloc = d.get("camloc") or "Unknown"
                    details = f"{obj_name} detected at {camloc} ({cam_name})"
                    ts = d.get("FullDateTime") or datetime.now()

                    snap_path = d.get("snap_path")
                    if (not snap_path or not os.path.isfile(snap_path)) and d.get("snapshot"):
                        os.makedirs("snapshots", exist_ok=True)
                        snap_path = os.path.join("snapshots", f"{source_db}_{d['id']}.jpg")
                        with open(snap_path, "wb") as f:
                            f.write(bytes(d["snapshot"]))

                    cur.execute(
                        """
                        INSERT INTO alerts
                        (timestamp, application_id, camera_id, alert_type, details, status, snapshot_path, snapshot_blob, video_stream_url)
                        VALUES (%s, %s, %s, %s, %s, 'Active', %s, %s, %s)
                        """,
                        (
                            ts,
                            app_id,
                            cam_id,
                            obj_name,
                            details,
                            snap_path,
                            None,
                            stream_url,
                        ),
                    )
                    last_id = int(d["id"])
                    inserted += 1

                if inserted > 0:
                    cur.execute(
                        "UPDATE sync_state SET last_id = %s WHERE source_name = %s",
                        (last_id, source_db),
                    )
        finally:
            src_cur.close()
            src_conn.close()

        return inserted
