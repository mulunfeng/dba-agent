"""Test Diagnostic Tools"""
import unittest
import sys
sys.path.insert(0, '/Users/yoshine/claude/github/dba-agent/src')

from dba.config import MySQLConfig
from dba.connection import MySQLConnection
from dba.tools.diagnostic import DiagnosticTool


class TestDiagnostic(unittest.TestCase):
    """Test Diagnostic Tools"""

    def setUp(self):
        """Setup test"""
        self.config = MySQLConfig()
        self.conn = MySQLConnection(self.config)
        self.tool = DiagnosticTool(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_show_processlist(self):
        """Test process list"""
        processes = self.tool.show_processlist()
        self.assertIsInstance(processes, list)
        self.assertGreater(len(processes), 0)
        print(f"✓ Process list retrieved: {len(processes)} processes")

    def test_show_processlist_summary(self):
        """Test process summary"""
        summary = self.tool.show_processlist_summary()
        self.assertIn('total', summary)
        self.assertIn('by_state', summary)
        print(f"✓ Process summary: total={summary['total']}")

    def test_show_locks(self):
        """Test lock information"""
        locks = self.tool.show_locks()
        self.assertIsInstance(locks, list)
        print(f"✓ Lock information retrieved")

    def test_detect_deadlocks(self):
        """Test deadlock detection"""
        deadlock_info = self.tool.detect_deadlocks()
        self.assertIn('has_deadlock', deadlock_info)
        print(f"✓ Deadlock detection: has_deadlock={deadlock_info['has_deadlock']}")

    def test_show_innodb_status(self):
        """Test InnoDB status"""
        status = self.tool.show_innodb_status()
        self.assertIn('raw_status', status)
        print(f"✓ InnoDB status retrieved")

    def test_analyze_slow_query_stats(self):
        """Test slow query statistics"""
        stats = self.tool.analyze_slow_query_stats()
        self.assertIn('slow_queries_total', stats)
        print(f"✓ Slow query stats: total={stats['slow_queries_total']}")

    def test_show_replication_status(self):
        """Test replication status"""
        replication = self.tool.show_replication_status()
        self.assertIn('is_master', replication)
        self.assertIn('is_slave', replication)
        print(f"✓ Replication status: master={replication['is_master']}, slave={replication['is_slave']}")

    def test_diagnose_all(self):
        """Test comprehensive diagnosis"""
        result = self.tool.diagnose_all()
        self.assertIn('timestamp', result)
        self.assertIn('connection_status', result)
        print(f"✓ Full diagnosis completed")

    def test_get_critical_issues(self):
        """Test critical issues detection"""
        issues = self.tool.get_critical_issues()
        self.assertIsInstance(issues, list)
        print(f"✓ Critical issues: {len(issues)} issues found")


if __name__ == '__main__':
    unittest.main(verbosity=2)