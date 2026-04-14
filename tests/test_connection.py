"""Test MySQL Connection"""
import unittest
import sys
sys.path.insert(0, '/Users/yoshine/claude/github/dba-agent/src')

from dba.config import MySQLConfig
from dba.connection import MySQLConnection


class TestConnection(unittest.TestCase):
    """Test MySQL Connection"""

    def setUp(self):
        """Setup test connection"""
        self.config = MySQLConfig(
            host="127.0.0.1",
            port=3306,
            user="root",
            password="zyy123"
        )
        self.conn = MySQLConnection(self.config)

    def tearDown(self):
        """Cleanup"""
        self.conn.close()

    def test_connection(self):
        """Test basic connection"""
        result = self.conn.test_connection()
        self.assertTrue(result['success'], f"Connection failed: {result.get('error', '')}")
        print(f"✓ Connection successful: MySQL {result.get('version', 'unknown')}")

    def test_execute_query(self):
        """Test query execution"""
        result = self.conn.execute_query("SELECT 1 as test")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['test'], 1)
        print("✓ Query execution successful")

    def test_get_status_vars(self):
        """Test status variables"""
        status = self.conn.get_status_vars()
        self.assertIn('Uptime', status)
        self.assertIn('Threads_connected', status)
        print(f"✓ Status variables retrieved: {len(status)} variables")

    def test_get_global_vars(self):
        """Test global variables"""
        global_vars = self.conn.get_global_vars()
        self.assertIn('version', global_vars)
        self.assertIn('max_connections', global_vars)
        print(f"✓ Global variables retrieved: {len(global_vars)} variables")

    def test_get_databases(self):
        """Test database list"""
        databases = self.conn.get_databases()
        self.assertIn('mysql', databases)
        self.assertIn('information_schema', databases)
        print(f"✓ Databases retrieved: {databases}")


if __name__ == '__main__':
    unittest.main(verbosity=2)