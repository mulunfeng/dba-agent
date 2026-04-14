"""Monitoring Tools for MySQL and System Metrics"""
import psutil
from typing import List, Dict, Any, Optional
from datetime import datetime
from ..connection import MySQLConnection
from ..utils.logger import setup_logger

logger = setup_logger("dba.monitor")


class MonitorTool:
    """MySQL and System Monitoring Tools"""

    def __init__(self, connection: MySQLConnection):
        self.conn = connection

    def get_system_metrics(self) -> Dict[str, Any]:
        """Get system metrics: CPU, memory, IO, disk"""
        logger.info("Collecting system metrics")

        metrics = {
            "timestamp": datetime.now().isoformat(),
            "cpu": {},
            "memory": {},
            "disk": {},
            "io": {}
        }

        # CPU metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        cpu_count = psutil.cpu_count()
        cpu_times = psutil.cpu_times()
        load_avg = psutil.getloadavg() if hasattr(psutil, 'getloadavg') else (0, 0, 0)

        metrics['cpu'] = {
            "usage_percent": cpu_percent,
            "count": cpu_count,
            "user": round(cpu_times.user, 2),
            "system": round(cpu_times.system, 2),
            "idle": round(cpu_times.idle, 2),
            "load_1m": load_avg[0],
            "load_5m": load_avg[1],
            "load_15m": load_avg[2]
        }

        # Memory metrics
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()

        metrics['memory'] = {
            "total_gb": round(mem.total / 1024 / 1024 / 1024, 2),
            "available_gb": round(mem.available / 1024 / 1024 / 1024, 2),
            "used_gb": round(mem.used / 1024 / 1024 / 1024, 2),
            "usage_percent": mem.percent,
            "swap_total_gb": round(swap.total / 1024 / 1024 / 1024, 2),
            "swap_used_gb": round(swap.used / 1024 / 1024 / 1024, 2),
            "swap_percent": swap.percent
        }

        # Disk metrics
        disk_usage = psutil.disk_usage('/')
        metrics['disk'] = {
            "total_gb": round(disk_usage.total / 1024 / 1024 / 1024, 2),
            "used_gb": round(disk_usage.used / 1024 / 1024 / 1024, 2),
            "free_gb": round(disk_usage.free / 1024 / 1024 / 1024, 2),
            "usage_percent": disk_usage.percent
        }

        # Try to get MySQL data directory disk usage
        try:
            datadir = self.conn.get_global_var('datadir')
            if datadir:
                # Get disk usage for MySQL data directory
                data_disk = psutil.disk_usage(datadir)
                metrics['disk']['mysql_data_dir'] = {
                    "path": datadir,
                    "used_gb": round(data_disk.used / 1024 / 1024 / 1024, 2),
                    "free_gb": round(data_disk.free / 1024 / 1024 / 1024, 2),
                    "usage_percent": data_disk.percent
                }
        except Exception as e:
            logger.debug(f"Could not get MySQL datadir disk usage: {e}")

        # IO metrics
        io_counters = psutil.disk_io_counters()
        if io_counters:
            metrics['io'] = {
                "read_bytes_mb": round(io_counters.read_bytes / 1024 / 1024, 2),
                "write_bytes_mb": round(io_counters.write_bytes / 1024 / 1024, 2),
                "read_count": io_counters.read_count,
                "write_count": io_counters.write_count,
                "read_time_ms": io_counters.read_time,
                "write_time_ms": io_counters.write_time
            }

        return metrics

    def get_mysql_metrics(self) -> Dict[str, Any]:
        """Get MySQL status metrics"""
        logger.info("Collecting MySQL metrics")

        metrics = {
            "timestamp": datetime.now().isoformat(),
            "connections": {},
            "queries": {},
            "innodb": {},
            "locks": {},
            "threads": {},
            "io": {},
            "temp_tables": {},
            "aborted": {},
            "commands": {},
            "network": {},
            "buffer_pool": {}
        }

        # Get all status variables
        status_vars = self.conn.get_status_vars()
        global_vars = self.conn.get_global_vars()

        # Connection metrics
        metrics['connections'] = {
            "threads_connected": self._safe_int(status_vars.get('Threads_connected', 0)),
            "max_used_connections": self._safe_int(status_vars.get('Max_used_connections', 0)),
            "max_connections": self._safe_int(global_vars.get('max_connections', 151)),
            "connections": self._safe_int(status_vars.get('Connections', 0)),
            "connection_usage_percent": round(
                self._safe_int(status_vars.get('Threads_connected', 0)) /
                self._safe_int(global_vars.get('max_connections', 151)) * 100, 2
            ) if self._safe_int(global_vars.get('max_connections', 151)) > 0 else 0
        }

        # Query metrics
        metrics['queries'] = {
            "queries": self._safe_int(status_vars.get('Queries', 0)),
            "questions": self._safe_int(status_vars.get('Questions', 0)),
            "slow_queries": self._safe_int(status_vars.get('Slow_queries', 0)),
            "uptime": self._safe_int(status_vars.get('Uptime', 0)),
            "queries_per_second": round(
                self._safe_int(status_vars.get('Queries', 0)) /
                self._safe_int(status_vars.get('Uptime', 1)), 2
            ) if self._safe_int(status_vars.get('Uptime', 1)) > 0 else 0
        }

        # InnoDB metrics
        innodb_reads = self._safe_int(status_vars.get('Innodb_rows_read', 0))
        innodb_inserts = self._safe_int(status_vars.get('Innodb_rows_inserted', 0))
        innodb_updates = self._safe_int(status_vars.get('Innodb_rows_updated', 0))
        innodb_deletes = self._safe_int(status_vars.get('Innodb_rows_deleted', 0))

        metrics['innodb'] = {
            "rows_read": innodb_reads,
            "rows_inserted": innodb_inserts,
            "rows_updated": innodb_updates,
            "rows_deleted": innodb_deletes,
            "rows_total_ops": innodb_reads + innodb_inserts + innodb_updates + innodb_deletes,
            "buffer_pool_reads": self._safe_int(status_vars.get('Innodb_buffer_pool_reads', 0)),
            "buffer_pool_read_requests": self._safe_int(status_vars.get('Innodb_buffer_pool_read_requests', 0)),
            "buffer_pool_hit_rate": self._calc_hit_rate(
                status_vars.get('Innodb_buffer_pool_read_requests', 0),
                status_vars.get('Innodb_buffer_pool_reads', 0)
            ),
            "data_reads": self._safe_int(status_vars.get('Innodb_data_reads', 0)),
            "data_writes": self._safe_int(status_vars.get('Innodb_data_writes', 0)),
            "data_read_bytes": self._safe_int(status_vars.get('Innodb_data_read', 0)),
            "data_written_bytes": self._safe_int(status_vars.get('Innodb_data_written', 0)),
            "os_log_written": self._safe_int(status_vars.get('Innodb_os_log_written', 0)),
            "pages_created": self._safe_int(status_vars.get('Innodb_pages_created', 0)),
            "pages_read": self._safe_int(status_vars.get('Innodb_pages_read', 0)),
            "pages_written": self._safe_int(status_vars.get('Innodb_pages_written', 0))
        }

        # Lock metrics
        metrics['locks'] = {
            "table_locks_waited": self._safe_int(status_vars.get('Table_locks_waited', 0)),
            "table_locks_immediate": self._safe_int(status_vars.get('Table_locks_immediate', 0)),
            "innodb_row_lock_waits": self._safe_int(status_vars.get('Innodb_row_lock_waits', 0)),
            "innodb_row_lock_time": self._safe_int(status_vars.get('Innodb_row_lock_time', 0)),
            "innodb_row_lock_time_avg": self._safe_int(status_vars.get('Innodb_row_lock_time_avg', 0)),
            "innodb_row_lock_current_waits": self._safe_int(status_vars.get('Innodb_row_lock_current_waits', 0))
        }

        # Thread metrics
        metrics['threads'] = {
            "threads_running": self._safe_int(status_vars.get('Threads_running', 0)),
            "threads_cached": self._safe_int(status_vars.get('Threads_cached', 0)),
            "threads_created": self._safe_int(status_vars.get('Threads_created', 0)),
            "thread_cache_size": self._safe_int(global_vars.get('thread_cache_size', 0))
        }

        # Network IO
        metrics['network'] = {
            "bytes_received": self._safe_int(status_vars.get('Bytes_received', 0)),
            "bytes_sent": self._safe_int(status_vars.get('Bytes_sent', 0)),
            "bytes_received_mb": round(self._safe_int(status_vars.get('Bytes_received', 0)) / 1024 / 1024, 2),
            "bytes_sent_mb": round(self._safe_int(status_vars.get('Bytes_sent', 0)) / 1024 / 1024, 2)
        }

        # Temporary tables
        metrics['temp_tables'] = {
            "created_tmp_tables": self._safe_int(status_vars.get('Created_tmp_tables', 0)),
            "created_tmp_disk_tables": self._safe_int(status_vars.get('Created_tmp_disk_tables', 0)),
            "tmp_disk_ratio": round(
                self._safe_int(status_vars.get('Created_tmp_disk_tables', 0)) /
                (self._safe_int(status_vars.get('Created_tmp_tables', 0)) +
                 self._safe_int(status_vars.get('Created_tmp_disk_tables', 0)) + 1) * 100, 2
            )
        }

        # Aborted connections
        metrics['aborted'] = {
            "aborted_connects": self._safe_int(status_vars.get('Aborted_connects', 0)),
            "aborted_clients": self._safe_int(status_vars.get('Aborted_clients', 0))
        }

        # Command counters
        metrics['commands'] = {
            "select": self._safe_int(status_vars.get('Com_select', 0)),
            "insert": self._safe_int(status_vars.get('Com_insert', 0)),
            "update": self._safe_int(status_vars.get('Com_update', 0)),
            "delete": self._safe_int(status_vars.get('Com_delete', 0)),
            "replace": self._safe_int(status_vars.get('Com_replace', 0)),
            "load": self._safe_int(status_vars.get('Com_load', 0)),
            "begin": self._safe_int(status_vars.get('Com_begin', 0)),
            "commit": self._safe_int(status_vars.get('Com_commit', 0)),
            "rollback": self._safe_int(status_vars.get('Com_rollback', 0))
        }

        # Buffer pool details
        metrics['buffer_pool'] = {
            "size_mb": round(
                self._safe_int(global_vars.get('innodb_buffer_pool_size', 0)) / 1024 / 1024, 2
            ),
            "instances": self._safe_int(global_vars.get('innodb_buffer_pool_instances', 1)),
            "dirty_pages_percent": round(
                self._safe_int(status_vars.get('Innodb_buffer_pool_pages_dirty', 0)) /
                (self._safe_int(status_vars.get('Innodb_buffer_pool_pages_total', 1)) + 1) * 100, 2
            )
        }

        return metrics

    def _safe_int(self, value: Any) -> int:
        """Convert value to int safely"""
        if value is None:
            return 0
        try:
            return int(value)
        except (ValueError, TypeError):
            return 0

    def _calc_hit_rate(self, requests: Any, reads: Any) -> float:
        """Calculate buffer pool hit rate"""
        requests = self._safe_int(requests)
        reads = self._safe_int(reads)

        if requests <= 0:
            return 0

        return round((requests - reads) / requests * 100, 2)

    def get_performance_schema_metrics(self) -> Dict[str, Any]:
        """Get metrics from performance_schema"""
        logger.info("Collecting performance_schema metrics")

        metrics = {
            "timestamp": datetime.now().isoformat(),
            "statement_summary": [],
            "file_io_summary": [],
            "memory_summary": [],
            "wait_events": []
        }

        # Check if performance_schema is enabled
        perf_on = self.conn.get_global_var('performance_schema')
        if perf_on != 'ON':
            metrics['enabled'] = False
            metrics['message'] = "Performance schema is not enabled"
            return metrics

        metrics['enabled'] = True

        try:
            # Statement execution summary
            metrics['statement_summary'] = self.conn.execute_query(
                """
                SELECT
                    DIGEST_TEXT,
                    COUNT_STAR,
                    AVG_TIMER_WAIT / 1000000000 as AVG_TIME_MS,
                    SUM_TIMER_WAIT / 1000000000 as TOTAL_TIME_MS,
                    SUM_ROWS_EXAMINED,
                    SUM_ROWS_SENT,
                    SUM_NO_INDEX_USED
                FROM performance_schema.events_statements_summary_by_digest
                ORDER BY SUM_TIMER_WAIT DESC
                LIMIT 20
                """
            )
        except Exception as e:
            logger.debug(f"Statement summary query failed: {e}")

        try:
            # File IO summary
            metrics['file_io_summary'] = self.conn.execute_query(
                """
                SELECT
                    FILE_NAME,
                    EVENT_NAME,
                    COUNT_READ,
                    COUNT_WRITE,
                    SUM_NUMBER_OF_BYTES_READ,
                    SUM_NUMBER_OF_BYTES_WRITE
                FROM performance_schema.file_summary_by_instance
                ORDER BY COUNT_READ + COUNT_WRITE DESC
                LIMIT 20
                """
            )
        except Exception as e:
            logger.debug(f"File IO summary query failed: {e}")

        try:
            # Memory summary
            metrics['memory_summary'] = self.conn.execute_query(
                """
                SELECT
                    EVENT_NAME,
                    CURRENT_NUMBER_OF_BYTES_USED / 1024 / 1024 as USED_MB,
                    HIGH_NUMBER_OF_BYTES_USED / 1024 / 1024 as HIGH_MB
                FROM performance_schema.memory_summary_global_by_event_name
                WHERE CURRENT_NUMBER_OF_BYTES_USED > 1024 * 1024
                ORDER BY CURRENT_NUMBER_OF_BYTES_USED DESC
                LIMIT 20
                """
            )
        except Exception as e:
            logger.debug(f"Memory summary query failed: {e}")

        try:
            # Wait events
            metrics['wait_events'] = self.conn.execute_query(
                """
                SELECT
                    EVENT_NAME,
                    COUNT_STAR,
                    SUM_TIMER_WAIT / 1000000000000 as TOTAL_TIME_SEC,
                    AVG_TIMER_WAIT / 1000000 as AVG_TIME_MS
                FROM performance_schema.events_waits_summary_global_by_event_name
                WHERE COUNT_STAR > 100
                ORDER BY SUM_TIMER_WAIT DESC
                LIMIT 20
                """
            )
        except Exception as e:
            logger.debug(f"Wait events query failed: {e}")

        return metrics

    def get_all_metrics(self) -> Dict[str, Any]:
        """Collect all metrics"""
        logger.info("Collecting all metrics")

        return {
            "timestamp": datetime.now().isoformat(),
            "system": self.get_system_metrics(),
            "mysql": self.get_mysql_metrics(),
            "performance_schema": self.get_performance_schema_metrics(),
            "summary": self._get_metrics_summary()
        }

    def _get_metrics_summary(self) -> Dict[str, Any]:
        """Generate metrics summary with key indicators"""
        system = self.get_system_metrics()
        mysql = self.get_mysql_metrics()

        summary = {
            "health_score": 100,  # Start with 100, reduce for issues
            "issues": [],
            "warnings": []
        }

        # Check CPU
        cpu_usage = system['cpu']['usage_percent']
        if cpu_usage > 80:
            summary['issues'].append(f"High CPU usage: {cpu_usage}%")
            summary['health_score'] -= 20
        elif cpu_usage > 60:
            summary['warnings'].append(f"Moderate CPU usage: {cpu_usage}%")
            summary['health_score'] -= 10

        # Check memory
        mem_usage = system['memory']['usage_percent']
        if mem_usage > 85:
            summary['issues'].append(f"High memory usage: {mem_usage}%")
            summary['health_score'] -= 20
        elif mem_usage > 70:
            summary['warnings'].append(f"Moderate memory usage: {mem_usage}%")
            summary['health_score'] -= 10

        # Check disk
        disk_usage = system['disk']['usage_percent']
        if disk_usage > 90:
            summary['issues'].append(f"High disk usage: {disk_usage}%")
            summary['health_score'] -= 25
        elif disk_usage > 80:
            summary['warnings'].append(f"Moderate disk usage: {disk_usage}%")
            summary['health_score'] -= 10

        # Check MySQL connections
        conn_usage = mysql['connections']['connection_usage_percent']
        if conn_usage > 80:
            summary['issues'].append(f"High connection usage: {conn_usage}%")
            summary['health_score'] -= 15

        # Check InnoDB buffer pool hit rate
        hit_rate = mysql['innodb']['buffer_pool_hit_rate']
        if hit_rate < 95:
            summary['issues'].append(f"Low buffer pool hit rate: {hit_rate}%")
            summary['health_score'] -= 15

        # Check temp disk table ratio
        tmp_ratio = mysql['temp_tables']['tmp_disk_ratio']
        if tmp_ratio > 50:
            summary['warnings'].append(f"High temp disk table ratio: {tmp_ratio}%")
            summary['health_score'] -= 10

        # Check InnoDB row lock waits
        lock_waits = mysql['locks']['innodb_row_lock_waits']
        if lock_waits > 100:
            summary['issues'].append(f"High InnoDB row lock waits: {lock_waits}")
            summary['health_score'] -= 10

        summary['health_score'] = max(0, summary['health_score'])

        return summary

    def get_mysql_variables(self) -> Dict[str, Any]:
        """Get important MySQL global variables"""
        logger.info("Getting MySQL global variables")

        important_vars = [
            'max_connections',
            'max_connect_errors',
            'wait_timeout',
            'interactive_timeout',
            'innodb_buffer_pool_size',
            'innodb_buffer_pool_instances',
            'innodb_log_file_size',
            'innodb_log_buffer_size',
            'innodb_flush_log_at_trx_commit',
            'innodb_lock_wait_timeout',
            'innodb_flush_method',
            'innodb_file_per_table',
            'innodb_io_capacity',
            'innodb_io_capacity_max',
            'key_buffer_size',
            'query_cache_type',
            'query_cache_size',
            'tmp_table_size',
            'max_heap_table_size',
            'sort_buffer_size',
            'join_buffer_size',
            'read_buffer_size',
            'read_rnd_buffer_size',
            'table_open_cache',
            'table_definition_cache',
            'thread_cache_size',
            'slow_query_log',
            'long_query_time',
            'log_queries_not_using_indexes',
            'performance_schema',
            'datadir',
            'version',
            'version_comment'
        ]

        global_vars = self.conn.get_global_vars()

        return {
            "timestamp": datetime.now().isoformat(),
            "variables": {
                var: global_vars.get(var, 'N/A')
                for var in important_vars
            }
        }

    def get_metrics_for_alerting(self) -> Dict[str, Any]:
        """Get metrics in format suitable for alerting"""
        system = self.get_system_metrics()
        mysql = self.get_mysql_metrics()

        return {
            "cpu_usage": system['cpu']['usage_percent'],
            "memory_usage": system['memory']['usage_percent'],
            "disk_usage": system['disk']['usage_percent'],
            "connections_usage": mysql['connections']['connection_usage_percent'],
            "slow_queries_per_min": round(
                mysql['queries']['slow_queries'] / max(1, mysql['queries']['uptime'] / 60), 2
            ),
            "innodb_buffer_hit_rate": mysql['innodb']['buffer_pool_hit_rate'],
            "innodb_lock_waits": mysql['locks']['innodb_row_lock_waits'],
            "threads_running": mysql['threads']['threads_running'],
            "temp_disk_ratio": mysql['temp_tables']['tmp_disk_ratio']
        }