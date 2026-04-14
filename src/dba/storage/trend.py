"""Trend Analysis Tools"""
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from .history import MetricHistory
from ..utils.logger import setup_logger

logger = setup_logger("dba.storage.trend")


class TrendAnalyzer:
    """Analyze trends in metrics history"""

    def __init__(self, history: MetricHistory):
        self.history = history

    def get_trend(self, metric_name: str, hours: int = 24) -> Dict[str, Any]:
        """Get trend analysis for a metric"""
        history_data = self.history.get_history(metric_name, hours)

        if not history_data:
            return {
                "metric": metric_name,
                "data_points": 0,
                "trend": "no_data",
                "message": "No historical data available"
            }

        values = [d['metric_value'] for d in history_data]
        timestamps = [d['timestamp'] for d in history_data]

        # Calculate statistics
        avg = sum(values) / len(values)
        min_val = min(values)
        max_val = max(values)
        current = values[0] if values else 0  # Most recent

        # Calculate trend direction
        if len(values) >= 5:
            recent_avg = sum(values[:5]) / 5
            older_avg = sum(values[-5:]) / 5

            if recent_avg > older_avg * 1.1:
                trend = "increasing"
            elif recent_avg < older_avg * 0.9:
                trend = "decreasing"
            else:
                trend = "stable"
        else:
            trend = "insufficient_data"

        # Calculate change rate
        change_rate = 0
        if len(values) >= 2 and values[-1] != 0:
            change_rate = (values[0] - values[-1]) / values[-1] * 100

        return {
            "metric": metric_name,
            "data_points": len(values),
            "time_range_hours": hours,
            "current_value": round(current, 2),
            "average": round(avg, 2),
            "min": round(min_val, 2),
            "max": round(max_val, 2),
            "trend": trend,
            "change_rate_percent": round(change_rate, 2),
            "recent_values": values[:10],
            "timestamps": timestamps[:10]
        }

    def get_multi_metric_trends(self, metric_names: List[str], hours: int = 24) -> Dict[str, Any]:
        """Get trends for multiple metrics"""
        trends = {}

        for name in metric_names:
            trends[name] = self.get_trend(name, hours)

        # Overall summary
        increasing = sum(1 for t in trends.values() if t['trend'] == 'increasing')
        decreasing = sum(1 for t in trends.values() if t['trend'] == 'decreasing')
        stable = sum(1 for t in trends.values() if t['trend'] == 'stable')

        return {
            "metrics": trends,
            "summary": {
                "total_metrics": len(metric_names),
                "increasing": increasing,
                "decreasing": decreasing,
                "stable": stable,
                "time_range_hours": hours
            }
        }

    def predict_threshold_breach(self, metric_name: str, threshold: float, hours: int = 24) -> Dict[str, Any]:
        """Predict if metric will breach threshold based on trend"""
        trend_data = self.get_trend(metric_name, hours)

        if trend_data['trend'] == 'no_data':
            return {"prediction": "unknown", "reason": "No data"}

        current = trend_data['current_value']
        change_rate = trend_data['change_rate_percent']

        # Simple linear extrapolation
        if change_rate > 0 and current < threshold:
            # Calculate hours until breach (assuming linear change)
            hours_to_breach = None
            if change_rate > 0.1:  # More than 0.1% change per data point
                # Estimate time to breach
                remaining_percent = (threshold - current) / current * 100
                hours_to_breach = remaining_percent / change_rate * hours / len(trend_data['recent_values'])

            return {
                "prediction": "will_breach",
                "current_value": current,
                "threshold": threshold,
                "change_rate_percent": change_rate,
                "estimated_hours_to_breach": round(hours_to_breach, 1) if hours_to_breach else None,
                "confidence": "low"  # Simple model, low confidence
            }

        if current >= threshold:
            return {
                "prediction": "already_breached",
                "current_value": current,
                "threshold": threshold
            }

        return {
            "prediction": "safe",
            "current_value": current,
            "threshold": threshold,
            "change_rate_percent": change_rate
        }

    def get_anomaly_scores(self, metric_name: str, hours: int = 24) -> Dict[str, Any]:
        """Detect anomalies in metric history"""
        trend_data = self.get_trend(metric_name, hours)

        if trend_data['data_points'] < 10:
            return {"anomaly_detected": False, "reason": "Insufficient data"}

        values = trend_data['recent_values']
        avg = trend_data['average']

        # Calculate standard deviation
        variance = sum((v - avg) ** 2 for v in values) / len(values)
        std_dev = variance ** 0.5

        # Detect anomalies (values > 2 std deviations from mean)
        anomalies = []
        for i, v in enumerate(values):
            if abs(v - avg) > 2 * std_dev:
                anomalies.append({
                    "value": v,
                    "timestamp": trend_data['timestamps'][i],
                    "deviation": round(abs(v - avg) / std_dev, 2)
                })

        return {
            "metric": metric_name,
            "anomaly_detected": len(anomalies) > 0,
            "anomaly_count": len(anomalies),
            "anomalies": anomalies[:5],
            "average": avg,
            "std_deviation": round(std_dev, 2)
        }

    def compare_periods(self, metric_name: str, period1_hours: int, period2_hours: int) -> Dict[str, Any]:
        """Compare metric between two time periods"""
        period1_avg = self.history.get_avg(metric_name, period1_hours)
        period2_avg = self.history.get_avg(metric_name, period2_hours)

        if period1_avg is None or period2_avg is None:
            return {"comparison": "incomplete", "reason": "Missing data for one period"}

        change_percent = 0
        if period2_avg != 0:
            change_percent = (period1_avg - period2_avg) / period2_avg * 100

        return {
            "metric": metric_name,
            "period1": {
                "hours": period1_hours,
                "average": period1_avg,
                "label": "recent"
            },
            "period2": {
                "hours": period2_hours,
                "average": period2_avg,
                "label": "previous"
            },
            "change_percent": round(change_percent, 2),
            "direction": "increased" if change_percent > 5 else "decreased" if change_percent < -5 else "stable"
        }

    def get_system_health_trend(self, hours: int = 24) -> Dict[str, Any]:
        """Get overall system health trend"""
        key_metrics = [
            'system.cpu.usage_percent',
            'system.memory.usage_percent',
            'system.disk.usage_percent',
            'mysql.connections.connection_usage_percent',
            'mysql.innodb.buffer_pool_hit_rate'
        ]

        trends = self.get_multi_metric_trends(key_metrics, hours)

        # Calculate health score trend
        health_metrics = trends['metrics']

        critical_count = 0
        warning_count = 0

        for name, data in health_metrics.items():
            if data['trend'] == 'increasing':
                if name in ['system.cpu.usage_percent', 'system.memory.usage_percent', 'system.disk.usage_percent']:
                    if data['current_value'] > 80:
                        critical_count += 1
                    elif data['current_value'] > 60:
                        warning_count += 1
                elif name == 'mysql.innodb.buffer_pool_hit_rate':
                    if data['current_value'] < 90:
                        warning_count += 1

        return {
            "health_status": "critical" if critical_count > 0 else "warning" if warning_count > 0 else "healthy",
            "critical_trends": critical_count,
            "warning_trends": warning_count,
            "metrics_analysis": trends,
            "recommendations": self._generate_trend_recommendations(health_metrics)
        }

    def _generate_trend_recommendations(self, metrics: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on trends"""
        recommendations = []

        for name, data in metrics.items():
            # Skip if data has no current_value (no_data or insufficient_data)
            if 'current_value' not in data:
                continue

            current_value = data.get('current_value', 0)
            trend = data.get('trend', 'unknown')

            if trend == 'increasing':
                if 'cpu' in name and current_value > 70:
                    recommendations.append("CPU usage trending up. Consider optimizing queries or scaling.")

                if 'memory' in name and current_value > 75:
                    recommendations.append("Memory usage trending up. Check for memory leaks or increase allocation.")

                if 'disk' in name and current_value > 80:
                    recommendations.append("Disk usage trending up. Plan for storage expansion or cleanup.")

            if 'buffer_pool' in name and current_value < 95:
                recommendations.append("Buffer pool hit rate below optimal. Consider increasing buffer pool size.")

        return recommendations