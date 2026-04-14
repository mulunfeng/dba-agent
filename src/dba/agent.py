"""DBA Agent Main Class"""
from typing import Dict, Any, Optional
from datetime import datetime
from .config import DBAConfig, MySQLConfig, LLMConfig, AlertConfig, StorageConfig
from .connection import MySQLConnection
from .tools.diagnostic import DiagnosticTool
from .tools.tuning import TuningTool
from .tools.analysis import AnalysisTool
from .tools.monitor import MonitorTool
from .tools.alert import AlertTool
from .storage.history import MetricHistory
from .storage.trend import TrendAnalyzer
from .llm.anthropic import AnthropicProvider
from .utils.logger import setup_logger

logger = setup_logger("dba.agent")


class DBAAgent:
    """DBA Agent - MySQL Database Assistant"""

    def __init__(self, config: DBAConfig = None, **kwargs):
        # Handle kwargs for backward compatibility
        if config is None:
            mysql_config = MySQLConfig(
                host=kwargs.get('mysql_host', '127.0.0.1'),
                port=kwargs.get('mysql_port', 3306),
                user=kwargs.get('mysql_user', 'root'),
                password=kwargs.get('mysql_password', 'zyy123')
            )
            config = DBAConfig(mysql=mysql_config)

        self.config = config
        self._initialize_components()

    def _initialize_components(self):
        """Initialize all components"""
        logger.info("Initializing DBA Agent components...")

        # MySQL connection
        self.conn = MySQLConnection(self.config.mysql)

        # Storage
        self.storage = MetricHistory(self.config.storage)
        self.trend_analyzer = TrendAnalyzer(self.storage)

        # LLM provider
        self.llm = None
        try:
            self.llm = AnthropicProvider(self.config.llm)
        except Exception as e:
            logger.warning(f"LLM provider initialization skipped: {e}")

        # Tools
        self.tools = type('Tools', (), {})()

        self.tools.diagnostic = DiagnosticTool(self.conn)
        self.tools.tuning = TuningTool(self.conn, self.llm)
        self.tools.analysis = AnalysisTool(self.conn, self.llm)
        self.tools.monitor = MonitorTool(self.conn)
        self.tools.alert = AlertTool(
            self.config.alert,
            self.tools.monitor,
            self.storage
        )

        logger.info("DBA Agent initialized successfully")

    def diagnose(self) -> Dict[str, Any]:
        """Run comprehensive diagnosis"""
        logger.info("Running comprehensive diagnosis")

        result = {
            "timestamp": datetime.now().isoformat(),
            "connection_status": self.conn.test_connection(),
            "diagnostic": self.tools.diagnostic.diagnose_all(),
            "critical_issues": self.tools.diagnostic.get_critical_issues()
        }

        # Save metrics to history
        metrics = self.tools.monitor.get_metrics_for_alerting()
        self.storage.save_metrics({"alert_metrics": metrics})

        return result

    def tune(self, sql: str, use_llm: bool = True) -> Dict[str, Any]:
        """Analyze and optimize SQL query"""
        logger.info(f"Running SQL tuning for: {sql[:50]}...")

        if use_llm and self.llm:
            return self.tools.tuning.optimize_query_with_llm(sql)
        else:
            return self.tools.tuning.explain_query(sql)

    def analyze(self) -> Dict[str, Any]:
        """Run performance analysis"""
        logger.info("Running performance analysis")

        return self.tools.analysis.analyze_bottleneck()

    def get_metrics(self) -> Dict[str, Any]:
        """Get all metrics"""
        logger.info("Collecting metrics")

        metrics = self.tools.monitor.get_all_metrics()

        # Save to history
        self.storage.save_metrics(metrics)

        return metrics

    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get metrics summary"""
        metrics = self.tools.monitor.get_all_metrics()
        return metrics.get('summary', {})

    def check_alerts(self) -> Dict[str, Any]:
        """Check and return alerts"""
        new_alerts = self.tools.alert.check_thresholds()
        summary = self.tools.alert.get_alert_summary()

        return {
            "new_alerts": new_alerts,
            "summary": summary,
            "timestamp": datetime.now().isoformat()
        }

    def get_table_info(self, table: str) -> Dict[str, Any]:
        """Get comprehensive table information"""
        return {
            "status": self.tools.tuning.show_table_status(table),
            "indexes": self.tools.tuning.show_indexes(table),
            "schema": self.tools.tuning.get_table_schema(table),
            "fragmentation": self.tools.tuning.check_table_fragmentation(table)
        }

    def optimize_table(self, table: str) -> Dict[str, Any]:
        """Optimize table"""
        return {
            "analyze": self.tools.tuning.analyze_table(table),
            "optimize": self.tools.tuning.optimize_table(table)
        }

    def analyze_slow_queries(self, limit: int = 10) -> Dict[str, Any]:
        """Analyze slow queries"""
        slow_queries = self.tools.tuning.capture_slow_queries(limit)
        batch_tune = self.tools.tuning.batch_tune_slow_queries(limit)

        return {
            "slow_queries": slow_queries,
            "tuning_suggestions": batch_tune
        }

    def get_replication_status(self) -> Dict[str, Any]:
        """Get replication status"""
        return self.tools.diagnostic.show_replication_status()

    def get_process_list(self) -> Dict[str, Any]:
        """Get process list with summary"""
        processes = self.tools.diagnostic.show_processlist()
        summary = self.tools.diagnostic.show_processlist_summary()

        return {
            "processes": processes,
            "summary": summary
        }

    def get_blocking_sessions(self) -> Dict[str, Any]:
        """Get blocking sessions"""
        return self.tools.analysis.get_blocking_sessions()

    def get_history(self, metric: str, hours: int = 24) -> Dict[str, Any]:
        """Get metric history"""
        return {
            "metric": metric,
            "data": self.storage.get_history(metric, hours),
            "avg": self.storage.get_avg(metric, hours),
            "max": self.storage.get_max(metric, hours),
            "min": self.storage.get_min(metric, hours)
        }

    def get_trend(self, metric: str, hours: int = 24) -> Dict[str, Any]:
        """Get metric trend"""
        return self.trend_analyzer.get_trend(metric, hours)

    def set_threshold(self, name: str, value: float) -> Dict[str, Any]:
        """Set alert threshold"""
        return self.tools.alert.set_threshold(name, value)

    def generate_report(self) -> Dict[str, Any]:
        """Generate comprehensive DBA report"""
        logger.info("Generating comprehensive report")

        report = {
            "timestamp": datetime.now().isoformat(),
            "connection": self.conn.test_connection(),
            "health_summary": self.get_metrics_summary(),
            "diagnostic_summary": self.tools.diagnostic.diagnose_all(),
            "critical_issues": self.tools.diagnostic.get_critical_issues(),
            "metrics": self.tools.monitor.get_all_metrics(),
            "alerts": self.tools.alert.get_alert_summary(),
            "replication": self.get_replication_status(),
            "performance_analysis": self.tools.analysis.analyze_bottleneck(),
            "recommendations": self._generate_recommendations()
        }

        return report

    def _generate_recommendations(self) -> list:
        """Generate recommendations based on current state"""
        recommendations = []

        # Check metrics
        metrics = self.tools.monitor.get_metrics_for_alerting()

        if metrics.get('cpu_usage', 0) > 70:
            recommendations.append({
                "priority": "high",
                "category": "system",
                "recommendation": "High CPU usage detected. Consider optimizing queries or scaling resources."
            })

        if metrics.get('memory_usage', 0) > 80:
            recommendations.append({
                "priority": "high",
                "category": "system",
                "recommendation": "High memory usage. Review buffer pool size and connection limits."
            })

        if metrics.get('innodb_buffer_hit_rate', 100) < 95:
            recommendations.append({
                "priority": "high",
                "category": "innodb",
                "recommendation": f"Buffer pool hit rate ({metrics.get('innodb_buffer_hit_rate')}%) is low. Consider increasing innodb_buffer_pool_size."
            })

        if metrics.get('connections_usage', 0) > 70:
            recommendations.append({
                "priority": "medium",
                "category": "connections",
                "recommendation": f"Connection usage ({metrics.get('connections_usage')}%) is high. Consider increasing max_connections or using connection pooling."
            })

        if metrics.get('temp_disk_ratio', 0) > 30:
            recommendations.append({
                "priority": "medium",
                "category": "performance",
                "recommendation": f"High temp disk table ratio ({metrics.get('temp_disk_ratio')}%). Consider increasing tmp_table_size and max_heap_table_size."
            })

        # Check critical issues
        issues = self.tools.diagnostic.get_critical_issues()
        for issue in issues:
            recommendations.append({
                "priority": issue.get('level', 'warning'),
                "category": issue.get('type', 'general'),
                "recommendation": f"Address {issue.get('type', 'issue')}: {issue}"
            })

        return recommendations

    def close(self):
        """Close connections"""
        self.conn.close()
        logger.info("DBA Agent closed")

    def __del__(self):
        self.close()