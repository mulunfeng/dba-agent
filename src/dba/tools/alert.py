"""Alert Management Tools"""
from typing import List, Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass, field
import threading
from ..config import AlertConfig
from ..utils.logger import setup_logger

logger = setup_logger("dba.alert")


@dataclass
class Alert:
    """Alert data structure"""
    id: int
    name: str
    threshold: float
    actual_value: float
    level: str  # 'critical', 'warning', 'info'
    timestamp: str
    message: str
    status: str = 'active'  # 'active', 'cleared'


class AlertTool:
    """Alert Management Tool"""

    def __init__(self, config: AlertConfig = None, monitor_tool=None, storage=None):
        self.config = config or AlertConfig()
        self.monitor = monitor_tool
        self.storage = storage
        self._alerts: List[Alert] = []
        self._alert_counter = 0
        self._lock = threading.Lock()

    def check_thresholds(self) -> List[Alert]:
        """Check all thresholds against current metrics"""
        logger.info("Checking alert thresholds")

        if not self.monitor:
            logger.error("Monitor tool not configured")
            return []

        metrics = self.monitor.get_metrics_for_alerting()
        new_alerts = []

        with self._lock:
            for metric_name, threshold in self.config.thresholds.items():
                actual_value = metrics.get(metric_name, 0)

                alert = self._evaluate_threshold(metric_name, threshold, actual_value)

                if alert:
                    alert.id = self._alert_counter
                    self._alert_counter += 1
                    self._alerts.append(alert)
                    new_alerts.append(alert)

                    # Save to storage if available
                    if self.storage:
                        self.storage.save_alert(alert)

                    logger.warning(f"Alert triggered: {metric_name}={actual_value} > threshold={threshold}")

        return new_alerts

    def _evaluate_threshold(self, metric_name: str, threshold: float, actual_value: float) -> Optional[Alert]:
        """Evaluate if metric exceeds threshold"""
        # Determine alert level based on exceed amount
        exceed_percent = 0
        if threshold > 0:
            exceed_percent = (actual_value - threshold) / threshold * 100

        # Special handling for buffer hit rate (alert if below threshold)
        if metric_name == 'innodb_buffer_hit_rate':
            if actual_value < threshold:
                level = 'critical' if actual_value < threshold * 0.9 else 'warning'
                return Alert(
                    id=0,
                    name=metric_name,
                    threshold=threshold,
                    actual_value=actual_value,
                    level=level,
                    timestamp=datetime.now().isoformat(),
                    message=f"Buffer pool hit rate ({actual_value:.1f}%) below threshold ({threshold}%)"
                )
            return None

        # Standard threshold check (alert if above)
        if actual_value > threshold:
            level = 'critical' if exceed_percent > 20 else 'warning'
            return Alert(
                id=0,
                name=metric_name,
                threshold=threshold,
                actual_value=actual_value,
                level=level,
                timestamp=datetime.now().isoformat(),
                message=f"{metric_name} ({actual_value:.1f}) exceeds threshold ({threshold})"
            )

        return None

    def get_alerts(self, status: str = 'active') -> List[Dict[str, Any]]:
        """Get alerts by status"""
        with self._lock:
            alerts = [a for a in self._alerts if a.status == status]

            # Sort by timestamp (most recent first)
            alerts.sort(key=lambda x: x.timestamp, reverse=True)

            return [
                {
                    "id": a.id,
                    "name": a.name,
                    "threshold": a.threshold,
                    "actual_value": a.actual_value,
                    "level": a.level,
                    "timestamp": a.timestamp,
                    "message": a.message,
                    "status": a.status
                }
                for a in alerts
            ]

    def get_all_alerts(self) -> List[Dict[str, Any]]:
        """Get all alerts regardless of status"""
        with self._lock:
            return [
                {
                    "id": a.id,
                    "name": a.name,
                    "threshold": a.threshold,
                    "actual_value": a.actual_value,
                    "level": a.level,
                    "timestamp": a.timestamp,
                    "message": a.message,
                    "status": a.status
                }
                for a in self._alerts
            ]

    def clear_alert(self, alert_id: int) -> bool:
        """Mark alert as cleared"""
        with self._lock:
            for alert in self._alerts:
                if alert.id == alert_id:
                    alert.status = 'cleared'
                    logger.info(f"Alert {alert_id} cleared")
                    return True
            return False

    def set_threshold(self, name: str, value: float) -> Dict[str, Any]:
        """Set or update threshold"""
        old_value = self.config.thresholds.get(name)
        self.config.thresholds[name] = value

        logger.info(f"Threshold {name} updated: {old_value} -> {value}")

        return {
            "name": name,
            "old_value": old_value,
            "new_value": value,
            "timestamp": datetime.now().isoformat()
        }

    def get_thresholds(self) -> Dict[str, Any]:
        """Get all thresholds"""
        return {
            "thresholds": self.config.thresholds,
            "timestamp": datetime.now().isoformat()
        }

    def get_alert_summary(self) -> Dict[str, Any]:
        """Get summary of current alerts"""
        with self._lock:
            active_alerts = [a for a in self._alerts if a.status == 'active']

            critical_count = sum(1 for a in active_alerts if a.level == 'critical')
            warning_count = sum(1 for a in active_alerts if a.level == 'warning')

            return {
                "total_alerts": len(self._alerts),
                "active_alerts": len(active_alerts),
                "critical_count": critical_count,
                "warning_count": warning_count,
                "health_status": 'critical' if critical_count > 0 else 'warning' if warning_count > 0 else 'healthy',
                "recent_alerts": [
                    {
                        "name": a.name,
                        "message": a.message,
                        "level": a.level
                    }
                    for a in active_alerts[:5]
                ]
            }

    def run_continuous_check(self, interval_seconds: int = 60):
        """Run continuous threshold checking (background thread)"""
        import time

        def check_loop():
            while True:
                try:
                    self.check_thresholds()
                    time.sleep(interval_seconds)
                except Exception as e:
                    logger.error(f"Alert check failed: {e}")
                    time.sleep(interval_seconds)

        thread = threading.Thread(target=check_loop, daemon=True)
        thread.start()
        logger.info(f"Started continuous alert checking (interval={interval_seconds}s)")

        return thread

    def reset_alerts(self):
        """Clear all alerts"""
        with self._lock:
            self._alerts.clear()
            logger.info("All alerts cleared")