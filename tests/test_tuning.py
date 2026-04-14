"""Test Tuning Tools"""
import unittest
import sys
sys.path.insert(0, '/Users/yoshine/claude/github/dba-agent/src')

from dba.config import MySQLConfig
from dba.connection import MySQLConnection
from dba.tools.tuning import TuningTool


class TestTuning(unittest.TestCase):
    """Test Tuning Tools"""

    def setUp(self):
        """Setup test"""
        self.config = MySQLConfig()
        self.conn = MySQLConnection(self.config)
        self.tool = TuningTool(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_explain_query(self):
        """Test EXPLAIN analysis"""
        sql = "SELECT * FROM mysql.user LIMIT 1"
        result = self.tool.explain_query(sql)
        self.assertIn('explain_result', result)
        self.assertIn('score', result)
        print(f"✓ EXPLAIN analysis: score={result.get('score', 'N/A')}")

    def test_show_indexes(self):
        """Test index retrieval"""
        indexes = self.tool.show_indexes('user', 'mysql')
        self.assertIsInstance(indexes, list)
        print(f"✓ Indexes retrieved for mysql.user: {len(indexes)} indexes")

    def test_show_table_status(self):
        """Test table status"""
        status = self.tool.show_table_status('user', 'mysql')
        self.assertIn('name', status)
        print(f"✓ Table status: name={status.get('name')}, rows={status.get('rows')}")

    def test_get_table_schema(self):
        """Test table schema"""
        schema = self.tool.get_table_schema('user', 'mysql')
        self.assertIsInstance(schema, list)
        self.assertGreater(len(schema), 0)
        print(f"✓ Table schema: {len(schema)} columns")

    def test_suggest_indexes(self):
        """Test index suggestions"""
        sql = "SELECT Host, User FROM mysql.user WHERE User = 'root'"
        result = self.tool.suggest_indexes(sql)
        self.assertIn('suggestions', result)
        print(f"✓ Index suggestions: {len(result.get('suggestions', []))} suggestions")

    def test_check_table_fragmentation(self):
        """Test fragmentation check"""
        result = self.tool.check_table_fragmentation('user', 'mysql')
        self.assertIn('fragmentation_ratio', result)
        print(f"✓ Fragmentation: ratio={result.get('fragmentation_ratio')}%")

    def test_analyze_table(self):
        """Test ANALYZE TABLE"""
        result = self.tool.analyze_table('user', 'mysql')
        self.assertTrue(result.get('success', False))
        print(f"✓ ANALYZE TABLE completed")


if __name__ == '__main__':
    unittest.main(verbosity=2)