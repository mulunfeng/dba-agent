"""MySQL Connection Pool Management"""
import pymysql
from pymysql.cursors import DictCursor
from dbutils.pooled_db import PooledDB
from typing import List, Dict, Any, Optional, Union
from contextlib import contextmanager
import threading
from .config import MySQLConfig
from .utils.logger import setup_logger

logger = setup_logger("dba.connection")


class MySQLConnection:
    """MySQL Connection Pool Manager"""

    def __init__(self, config: MySQLConfig = None):
        if config is None:
            config = MySQLConfig()
        self.config = config
        self._pool = None
        self._lock = threading.Lock()
        self._initialize_pool()

    def _initialize_pool(self):
        """Initialize connection pool"""
        try:
            self._pool = PooledDB(
                creator=pymysql,
                maxconnections=self.config.pool_size,
                mincached=2,
                maxcached=5,
                maxshared=3,
                blocking=True,
                maxusage=None,
                setsession=[],
                ping=1,  # Check connection before use
                host=self.config.host,
                port=self.config.port,
                user=self.config.user,
                password=self.config.password,
                database=self.config.database,
                charset=self.config.charset,
                connect_timeout=self.config.connect_timeout,
                cursorclass=DictCursor
            )
            logger.info(f"Connection pool initialized: {self.config.host}:{self.config.port}")
        except Exception as e:
            logger.error(f"Failed to initialize connection pool: {e}")
            raise

    @contextmanager
    def get_connection(self):
        """Get connection from pool (context manager)"""
        conn = None
        try:
            conn = self._pool.connection()
            yield conn
        except Exception as e:
            logger.error(f"Connection error: {e}")
            raise
        finally:
            if conn:
                conn.close()

    def execute_query(self, sql: str, params: tuple = None) -> List[Dict[str, Any]]:
        """Execute SQL query and return results"""
        with self.get_connection() as conn:
            with conn.cursor() as cursor:
                try:
                    cursor.execute(sql, params)
                    result = cursor.fetchall()
                    logger.debug(f"Query executed: {sql[:100]}...")
                    return result
                except Exception as e:
                    logger.error(f"Query execution error: {sql[:100]}... - {e}")
                    raise

    def execute_show(self, command: str) -> List[Dict[str, Any]]:
        """Execute SHOW command"""
        return self.execute_query(command)

    def execute_one(self, sql: str, params: tuple = None) -> Optional[Dict[str, Any]]:
        """Execute SQL query and return single result"""
        with self.get_connection() as conn:
            with conn.cursor() as cursor:
                try:
                    cursor.execute(sql, params)
                    result = cursor.fetchone()
                    return result
                except Exception as e:
                    logger.error(f"Query execution error: {sql[:100]}... - {e}")
                    raise

    def execute_write(self, sql: str, params: tuple = None) -> int:
        """Execute INSERT/UPDATE/DELETE and return affected rows"""
        with self.get_connection() as conn:
            with conn.cursor() as cursor:
                try:
                    affected = cursor.execute(sql, params)
                    conn.commit()
                    logger.debug(f"Write executed: {sql[:100]}... affected={affected}")
                    return affected
                except Exception as e:
                    conn.rollback()
                    logger.error(f"Write execution error: {sql[:100]}... - {e}")
                    raise

    def get_status_vars(self) -> Dict[str, Any]:
        """Get MySQL status variables"""
        results = self.execute_query("SHOW STATUS")
        return {row['Variable_name']: row['Value'] for row in results}

    def get_global_vars(self) -> Dict[str, Any]:
        """Get MySQL global variables"""
        results = self.execute_query("SHOW GLOBAL VARIABLES")
        return {row['Variable_name']: row['Value'] for row in results}

    def get_status_var(self, name: str) -> Union[str, int, float]:
        """Get specific status variable value"""
        result = self.execute_one(f"SHOW STATUS LIKE '{name}'")
        if result:
            value = result['Value']
            # Try to convert to number
            try:
                return int(value)
            except ValueError:
                try:
                    return float(value)
                except ValueError:
                    return value
        return None

    def get_global_var(self, name: str) -> Union[str, int, float]:
        """Get specific global variable value"""
        result = self.execute_one(f"SHOW GLOBAL VARIABLES LIKE '{name}'")
        if result:
            value = result['Value']
            try:
                return int(value)
            except ValueError:
                try:
                    return float(value)
                except ValueError:
                    return value
        return None

    def test_connection(self) -> Dict[str, Any]:
        """Test connection and return server info"""
        try:
            result = self.execute_one("SELECT VERSION() as version, NOW() as time")
            status = self.get_status_vars()
            return {
                "success": True,
                "version": result['version'],
                "time": result['time'],
                "uptime": status.get('Uptime', 0),
                "threads_connected": status.get('Threads_connected', 0)
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    def get_databases(self) -> List[str]:
        """Get list of databases"""
        results = self.execute_query("SHOW DATABASES")
        return [row['Database'] for row in results]

    def get_tables(self, database: str = None) -> List[str]:
        """Get list of tables in database"""
        if database:
            self.execute_write(f"USE `{database}`")
        results = self.execute_query("SHOW TABLES")
        key = list(results[0].keys())[0] if results else 'Tables_in_mysql'
        return [row[key] for row in results]

    def close(self):
        """Close all connections in pool"""
        if self._pool:
            self._pool.close()
            logger.info("Connection pool closed")

    def __del__(self):
        self.close()