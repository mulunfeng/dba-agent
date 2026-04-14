"""Test Monitor Tools"""
import unittest
import sys
sys.path.insert(0, '/Users/yoshine/claude/github/dba-agent/src')

from dba.config import MySQLConfig
from dba.connection import MySQLConnection
from dba.tools.monitor import MonitorTool


class TestMonitor(unittest.TestCase):
    """Test Monitor Tools"""

    def setUp(self):
        """Setup test"""
        self.config = MySQLConfig()
        self.conn = MySQLConnection(self.config)
        self.tool = MonitorTool(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_get_system_metrics(self):
        """Test system metrics"""
        metrics = self.tool.get_system_metrics()
        self.assertIn('cpu', metrics)
        self.assertIn('memory', metrics)
        self.assertIn('disk', metrics)
        self.assertIn('io', metrics)
        print(f"✓ System metrics: CPU={metrics['cpu']['usage_percent']}%, "
              f"Memory={metrics['memory']['usage_percent']}%")

    def test_get_mysql_metrics(self):
        """Test MySQL metrics"""
        metrics = self.tool.get_mysql_metrics()
        self.assertIn('connections', metrics)
        self.assertIn('queries', metrics)
        self.assertIn('innodb', metrics)
        print(f"✓ MySQL metrics: connections_usage={metrics['connections']['connection_usage_percent']}%")

    def test_get_all_metrics(self):
        """Test all metrics"""
        metrics = self.tool.get_all_metrics()
        self.assertIn('system', metrics)
        self.assertIn('mysql', metrics)
        self.assertIn('summary', metrics)
        print(f"✓ All metrics collected: health_score={metrics['summary'].get('health_score')}")

    def test_get_performance_schema_metrics(self):
        """Test performance schema metrics"""
        metrics = self.tool.get_performance_schema_metrics()
        self.assertIn('enabled', metrics)
        print(f"✓ Performance schema: enabled={metrics.get('enabled')}")

    def test_get_mysql_variables(self):
        """Test MySQL variables"""
        variables = self.tool.get_mysql_variables()
        self.assertIn('variables', variables)
        print(f"✓ MySQL variables: {len(variables['variables'])} important variables")

    def test_get_metrics_for_alerting(self):
        """Test alerting metrics"""
        metrics = self.tool.get_metrics_for_alerting()
        self.assertIn('cpu_usage', metrics)
        self.assertIn('memory_usage', metrics)
        print(f"✓ Alerting metrics: cpu={metrics['cpu_usage']}%, mem={metrics['memory_usage']}%")


if __name__ == '__main__':
    unittest.main(verbosity=2)