"""Metrics History Storage (SQLite)"""
import sqlite3
import os
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from contextlib import contextmanager
from ..config import StorageConfig
from ..utils.logger import setup_logger

logger = setup_logger("dba.storage.history")


class MetricHistory:
    """SQLite-based metrics history storage"""

    def __init__(self, config: StorageConfig = None):
        self.config = config or StorageConfig()
        self._ensure_db_dir()
        self._initialize_db()

    def _ensure_db_dir(self):
        """Ensure database directory exists"""
        db_dir = os.path.dirname(self.config.db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir, exist_ok=True)

    def _initialize_db(self):
        """Initialize database tables"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Metrics history table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS metrics_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    metric_name TEXT NOT NULL,
                    metric_value REAL NOT NULL,
                    category TEXT NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Alerts history table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alerts_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alert_id INTEGER NOT NULL,
                    timestamp DATETIME NOT NULL,
                    alert_name TEXT NOT NULL,
                    threshold REAL NOT NULL,
                    actual_value REAL NOT NULL,
                    level TEXT NOT NULL,
                    message TEXT,
                    status TEXT NOT NULL
                )
            """)

            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_metrics_time ON metrics_history(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_metrics_name ON metrics_history(metric_name)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_alerts_time ON alerts_history(timestamp)")

            conn.commit()
            logger.info(f"Database initialized: {self.config.db_path}")

    @contextmanager
    def get_connection(self):
        """Get database connection"""
        conn = sqlite3.connect(self.config.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def save_metrics(self, metrics: Dict[str, Any]) -> int:
        """Save metrics to database"""
        timestamp = datetime.now()
        saved_count = 0

        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Flatten and save metrics
            for category, category_metrics in metrics.items():
                if isinstance(category_metrics, dict):
                    for metric_name, metric_value in category_metrics.items():
                        if isinstance(metric_value, (int, float)) and metric_name != 'timestamp':
                            cursor.execute("""
                                INSERT INTO metrics_history
                                (timestamp, metric_name, metric_value, category)
                                VALUES (?, ?, ?, ?)
                            """, (
                                timestamp.isoformat(),
                                f"{category}.{metric_name}",
                                float(metric_value),
                                category
                            ))
                            saved_count += 1

            conn.commit()

        logger.debug(f"Saved {saved_count} metrics at {timestamp}")
        return saved_count

    def save_single_metric(self, metric_name: str, metric_value: float, category: str) -> bool:
        """Save single metric"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO metrics_history
                (timestamp, metric_name, metric_value, category)
                VALUES (?, ?, ?, ?)
            """, (
                datetime.now().isoformat(),
                metric_name,
                metric_value,
                category
            ))
            conn.commit()
        return True

    def save_alert(self, alert: Any) -> bool:
        """Save alert to history"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO alerts_history
                (alert_id, timestamp, alert_name, threshold, actual_value, level, message, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                alert.id,
                alert.timestamp,
                alert.name,
                alert.threshold,
                alert.actual_value,
                alert.level,
                alert.message,
                alert.status
            ))
            conn.commit()
        return True

    def get_history(self, metric_name: str, hours: int = 24) -> List[Dict[str, Any]]:
        """Get metric history for specified time range"""
        start_time = datetime.now() - timedelta(hours=hours)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT timestamp, metric_name, metric_value, category
                FROM metrics_history
                WHERE metric_name = ?
                AND timestamp >= ?
                ORDER BY timestamp DESC
            """, (metric_name, start_time.isoformat()))

            rows = cursor.fetchall()
            return [
                {
                    "timestamp": row['timestamp'],
                    "metric_name": row['metric_name'],
                    "metric_value": row['metric_value'],
                    "category": row['category']
                }
                for row in rows
            ]

    def get_category_history(self, category: str, hours: int = 24) -> List[Dict[str, Any]]:
        """Get all metrics for a category in time range"""
        start_time = datetime.now() - timedelta(hours=hours)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT timestamp, metric_name, metric_value
                FROM metrics_history
                WHERE category = ?
                AND timestamp >= ?
                ORDER BY timestamp DESC
            """, (category, start_time.isoformat()))

            rows = cursor.fetchall()
            return [
                {
                    "timestamp": row['timestamp'],
                    "metric_name": row['metric_name'],
                    "metric_value": row['metric_value']
                }
                for row in rows
            ]

    def get_avg(self, metric_name: str, hours: int = 24) -> Optional[float]:
        """Calculate average for metric in time range"""
        start_time = datetime.now() - timedelta(hours=hours)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT AVG(metric_value) as avg_value
                FROM metrics_history
                WHERE metric_name = ?
                AND timestamp >= ?
            """, (metric_name, start_time.isoformat()))

            row = cursor.fetchone()
            if row and row['avg_value']:
                return round(row['avg_value'], 2)
            return None

    def get_max(self, metric_name: str, hours: int = 24) -> Optional[float]:
        """Get maximum value for metric in time range"""
        start_time = datetime.now() - timedelta(hours=hours)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT MAX(metric_value) as max_value
                FROM metrics_history
                WHERE metric_name = ?
                AND timestamp >= ?
            """, (metric_name, start_time.isoformat()))

            row = cursor.fetchone()
            if row and row['max_value']:
                return round(row['max_value'], 2)
            return None

    def get_min(self, metric_name: str, hours: int = 24) -> Optional[float]:
        """Get minimum value for metric in time range"""
        start_time = datetime.now() - timedelta(hours=hours)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT MIN(metric_value) as min_value
                FROM metrics_history
                WHERE metric_name = ?
                AND timestamp >= ?
            """, (metric_name, start_time.isoformat()))

            row = cursor.fetchone()
            if row and row['min_value']:
                return round(row['min_value'], 2)
            return None

    def get_alerts_history(self, hours: int = 24) -> List[Dict[str, Any]]:
        """Get alert history"""
        start_time = datetime.now() - timedelta(hours=hours)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT alert_id, timestamp, alert_name, threshold, actual_value, level, message, status
                FROM alerts_history
                WHERE timestamp >= ?
                ORDER BY timestamp DESC
            """, (start_time.isoformat()))

            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def cleanup_old_data(self) -> int:
        """Remove data older than retention period"""
        cutoff_time = datetime.now() - timedelta(hours=self.config.retention_hours)

        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Delete old metrics
            cursor.execute("""
                DELETE FROM metrics_history
                WHERE timestamp < ?
            """, (cutoff_time.isoformat()))
            metrics_deleted = cursor.rowcount

            # Delete old alerts
            cursor.execute("""
                DELETE FROM alerts_history
                WHERE timestamp < ?
            """, (cutoff_time.isoformat()))
            alerts_deleted = cursor.rowcount

            conn.commit()

        logger.info(f"Cleanup: deleted {metrics_deleted} metrics, {alerts_deleted} alerts")
        return metrics_deleted + alerts_deleted

    def get_db_size(self) -> Dict[str, Any]:
        """Get database size info"""
        if os.path.exists(self.config.db_path):
            size_bytes = os.path.getsize(self.config.db_path)

            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Count metrics
                cursor.execute("SELECT COUNT(*) as count FROM metrics_history")
                metrics_count = cursor.fetchone()['count']

                # Count alerts
                cursor.execute("SELECT COUNT(*) as count FROM alerts_history")
                alerts_count = cursor.fetchone()['count']

            return {
                "size_mb": round(size_bytes / 1024 / 1024, 2),
                "metrics_count": metrics_count,
                "alerts_count": alerts_count,
                "path": self.config.db_path
            }

        return {"size_mb": 0, "metrics_count": 0, "alerts_count": 0}