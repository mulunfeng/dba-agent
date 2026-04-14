"""Test Analysis Tools"""
import unittest
import sys
sys.path.insert(0, '/Users/yoshine/claude/github/dba-agent/src')

from dba.config import MySQLConfig
from dba.connection import MySQLConnection
from dba.tools.analysis import AnalysisTool


class TestAnalysis(unittest.TestCase):
    """Test Analysis Tools"""

    def setUp(self):
        """Setup test"""
        self.config = MySQLConfig()
        self.conn = MySQLConnection(self.config)
        self.tool = AnalysisTool(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_analyze_slow_query(self):
        """Test slow query analysis"""
        sql = "SELECT * FROM mysql.user"
        result = self.tool.analyze_slow_query(sql)
        self.assertIn('sql', result)
        self.assertIn('root_cause', result)
        print(f"✓ Slow query analysis: {len(result.get('root_cause', []))} root causes")

    def test_analyze_memory_usage(self):
        """Test memory analysis"""
        result = self.tool.analyze_memory_usage()
        self.assertIn('global_buffers', result)
        print(f"✓ Memory usage analysis completed")

    def test_analyze_thread_activity(self):
        """Test thread analysis"""
        result = self.tool.analyze_thread_activity()
        self.assertIn('total_threads', result)
        print(f"✓ Thread activity: {result.get('total_threads')} threads")

    def test_get_blocking_sessions(self):
        """Test blocking sessions"""
        result = self.tool.get_blocking_sessions()
        self.assertIn('waiting_sessions', result)
        print(f"✓ Blocking sessions analysis completed")

    def test_analyze_bottleneck(self):
        """Test bottleneck analysis"""
        result = self.tool.analyze_bottleneck()
        self.assertIn('timestamp', result)
        self.assertIn('summary', result)
        print(f"✓ Bottleneck analysis: severity={result.get('summary', {}).get('severity')}")


if __name__ == '__main__':
    unittest.main(verbosity=2)