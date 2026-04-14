"""Test Alert and Storage"""
import unittest
import sys
import os
sys.path.insert(0, '/Users/yoshine/claude/github/dba-agent/src')

from dba.config import AlertConfig, StorageConfig, MySQLConfig
from dba.connection import MySQLConnection
from dba.tools.monitor import MonitorTool
from dba.tools.alert import AlertTool
from dba.storage.history import MetricHistory
from dba.storage.trend import TrendAnalyzer


class TestAlert(unittest.TestCase):
    """Test Alert Tools"""

    def setUp(self):
        """Setup test"""
        self.config = MySQLConfig()
        self.conn = MySQLConnection(self.config)
        self.monitor = MonitorTool(self.conn)
        self.alert_config = AlertConfig()
        self.storage = MetricHistory(StorageConfig(db_path="/tmp/test_metrics.db"))
        self.tool = AlertTool(self.alert_config, self.monitor, self.storage)

    def tearDown(self):
        self.conn.close()

    def test_get_thresholds(self):
        """Test threshold retrieval"""
        thresholds = self.tool.get_thresholds()
        self.assertIn('thresholds', thresholds)
        self.assertIn('cpu_usage', thresholds['thresholds'])
        print(f"✓ Thresholds retrieved: {len(thresholds['thresholds'])} thresholds")

    def test_set_threshold(self):
        """Test threshold setting"""
        result = self.tool.set_threshold('cpu_usage', 90.0)
        self.assertIn('new_value', result)
        self.assertEqual(result['new_value'], 90.0)
        print(f"✓ Threshold set: cpu_usage={result['new_value']}")

    def test_get_alert_summary(self):
        """Test alert summary"""
        summary = self.tool.get_alert_summary()
        self.assertIn('health_status', summary)
        print(f"✓ Alert summary: status={summary['health_status']}")

    def test_check_thresholds(self):
        """Test threshold checking"""
        alerts = self.tool.check_thresholds()
        self.assertIsInstance(alerts, list)
        print(f"✓ Threshold check: {len(alerts)} alerts triggered")


class TestStorage(unittest.TestCase):
    """Test Storage"""

    def setUp(self):
        """Setup test"""
        self.config = StorageConfig(db_path="/tmp/test_metrics_storage.db")
        self.storage = MetricHistory(self.config)
        self.trend = TrendAnalyzer(self.storage)

    def tearDown(self):
        """Cleanup"""
        if os.path.exists(self.config.db_path):
            os.remove(self.config.db_path)

    def test_save_single_metric(self):
        """Test saving metric"""
        result = self.storage.save_single_metric("test.cpu", 50.0, "system")
        self.assertTrue(result)
        print("✓ Single metric saved")

    def test_get_history(self):
        """Test history retrieval"""
        # Save some metrics first
        self.storage.save_single_metric("test.metric", 10.0, "test")
        self.storage.save_single_metric("test.metric", 20.0, "test")

        history = self.storage.get_history("test.metric", hours=1)
        self.assertIsInstance(history, list)
        print(f"✓ History retrieved: {len(history)} records")

    def test_get_avg(self):
        """Test average calculation"""
        self.storage.save_single_metric("test.avg", 10.0, "test")
        self.storage.save_single_metric("test.avg", 20.0, "test")
        self.storage.save_single_metric("test.avg", 30.0, "test")

        avg = self.storage.get_avg("test.avg", hours=1)
        self.assertEqual(avg, 20.0)
        print(f"✓ Average calculated: avg={avg}")

    def test_get_trend(self):
        """Test trend analysis"""
        # Save metrics with increasing values
        for i in range(10):
            self.storage.save_single_metric("test.trend", i * 10.0, "test")

        trend = self.trend.get_trend("test.trend", hours=1)
        self.assertIn('trend', trend)
        print(f"✓ Trend analysis: trend={trend['trend']}")

    def test_cleanup_old_data(self):
        """Test cleanup"""
        deleted = self.storage.cleanup_old_data()
        self.assertIsInstance(deleted, int)
        print(f"✓ Cleanup: {deleted} records deleted")


if __name__ == '__main__':
    unittest.main(verbosity=2)