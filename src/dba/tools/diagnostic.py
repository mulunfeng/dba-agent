"""Diagnostic Tools for MySQL Problem Analysis"""
from typing import List, Dict, Any, Optional
from datetime import datetime
import re
from ..connection import MySQLConnection
from ..utils.logger import setup_logger

logger = setup_logger("dba.diagnostic")


class DiagnosticTool:
    """MySQL Diagnostic Tools"""

    def __init__(self, connection: MySQLConnection):
        self.conn = connection

    def show_processlist(self) -> List[Dict[str, Any]]:
        """Show current MySQL process list"""
        logger.info("Fetching process list")
        return self.conn.execute_query("SHOW FULL PROCESSLIST")

    def show_processlist_summary(self) -> Dict[str, Any]:
        """Get summary of current processes"""
        processes = self.show_processlist()
        summary = {
            "total": len(processes),
            "by_state": {},
            "by_command": {},
            "long_running": [],
            "locked": []
        }

        for proc in processes:
            state = proc.get('State', 'NULL') or 'NULL'
            command = proc.get('Command', 'NULL') or 'NULL'

            summary['by_state'][state] = summary['by_state'].get(state, 0) + 1
            summary['by_command'][command] = summary['by_command'].get(command, 0) + 1

            # Check for long running queries (>60s)
            time_val = proc.get('Time', 0)
            if time_val and time_val > 60:
                summary['long_running'].append({
                    "id": proc['Id'],
                    "user": proc['User'],
                    "time": time_val,
                    "info": proc.get('Info', '')[:100] if proc.get('Info') else ''
                })

            # Check for locked processes
            if state in ('Waiting for table metadata lock', 'Waiting for table level lock',
                         'Locked', 'Waiting for lock'):
                summary['locked'].append(proc)

        return summary

    def show_locks(self) -> List[Dict[str, Any]]:
        """Show tables with locks"""
        logger.info("Fetching lock information")
        return self.conn.execute_query(
            "SHOW OPEN TABLES WHERE In_use > 0"
        )

    def show_table_locks_status(self) -> Dict[str, Any]:
        """Get table lock status from status variables"""
        return {
            "table_locks_waited": self.conn.get_status_var('Table_locks_waited'),
            "table_locks_immediate": self.conn.get_status_var('Table_locks_immediate'),
            "lock_wait_timeout": self.conn.get_global_var('lock_wait_timeout')
        }

    def detect_deadlocks(self) -> Dict[str, Any]:
        """Detect deadlocks from InnoDB status"""
        logger.info("Checking for deadlocks")
        result = self.conn.execute_one("SHOW ENGINE INNODB STATUS")

        innodb_status = result.get('Status', '') if result else ''

        deadlock_info = {
            "has_deadlock": False,
            "last_deadlock": None,
            "transactions": [],
            "locks_waiting": []
        }

        # Parse deadlock information from InnoDB status
        if 'LATEST DETECTED DEADLOCK' in innodb_status:
            deadlock_info['has_deadlock'] = True

            # Extract deadlock details
            deadlock_section = innodb_status.split('LATEST DETECTED DEADLOCK')[1]
            deadlock_section = deadlock_section.split('***')[0] if '***' in deadlock_section else deadlock_section

            deadlock_info['last_deadlock'] = {
                "time": datetime.now().isoformat(),
                "details": deadlock_section[:500]
            }

            # Parse involved transactions
            tx_pattern = re.findall(r'\*\*\* \(1\) TRANSACTION:.*?ACTIVE.*?sec', innodb_status)
            for tx in tx_pattern[:2]:
                deadlock_info['transactions'].append(tx[:200])

        return deadlock_info

    def show_innodb_status(self) -> Dict[str, Any]:
        """Get full InnoDB status"""
        result = self.conn.execute_one("SHOW ENGINE INNODB STATUS")
        status_text = result.get('Status', '') if result else ''

        return {
            "raw_status": status_text,
            "sections": self._parse_innodb_sections(status_text)
        }

    def _parse_innodb_sections(self, status_text: str) -> Dict[str, str]:
        """Parse InnoDB status into sections"""
        sections = {}
        section_names = [
            'BACKGROUND THREAD',
            'FILE I/O',
            'INSERT BUFFER AND ADAPTIVE HASH INDEX',
            'LOG',
            'BUFFER POOL AND MEMORY',
            'ROW OPERATIONS',
            'TRANSACTIONS',
            'LATEST DETECTED DEADLOCK'
        ]

        for name in section_names:
            if name in status_text:
                start = status_text.find(name)
                # Find next section or end
                next_start = len(status_text)
                for other in section_names:
                    other_pos = status_text.find(other, start + len(name))
                    if other_pos > start and other_pos < next_start:
                        next_start = other_pos

                sections[name] = status_text[start:next_start].strip()

        return sections

    def show_slow_queries(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Show slow queries from slow log"""
        logger.info(f"Fetching slow queries (limit={limit})")

        # Check if slow log is enabled
        slow_log_on = self.conn.get_global_var('slow_query_log')
        if slow_log_on != 'ON':
            logger.warning("Slow query log is not enabled")
            return []

        # Try to query from mysql.slow_log (requires slow_log table enabled)
        try:
            queries = self.conn.execute_query(
                f"""
                SELECT start_time, query_time, lock_time, rows_sent, rows_examined, sql_text
                FROM mysql.slow_log
                ORDER BY start_time DESC
                LIMIT {limit}
                """
            )
            return queries
        except Exception as e:
            logger.error(f"Failed to query slow_log table: {e}")
            return []

    def analyze_slow_query_stats(self) -> Dict[str, Any]:
        """Analyze slow query statistics"""
        slow_queries = self.conn.get_status_var('Slow_queries')

        return {
            "slow_queries_total": slow_queries,
            "slow_launch_time": self.conn.get_global_var('long_query_time'),
            "slow_log_enabled": self.conn.get_global_var('slow_query_log'),
            "log_queries_not_using_indexes": self.conn.get_global_var('log_queries_not_using_indexes')
        }

    def analyze_waiting_threads(self) -> List[Dict[str, Any]]:
        """Analyze waiting threads from performance_schema"""
        logger.info("Analyzing waiting threads")

        # Check if performance_schema is enabled
        perf_on = self.conn.get_global_var('performance_schema')
        if perf_on != 'ON':
            logger.warning("Performance schema is not enabled")
            return []

        try:
            # Query from performance_schema
            return self.conn.execute_query(
                """
                SELECT
                    THREAD_ID,
                    PROCESSLIST_ID,
                    PROCESSLIST_USER,
                    PROCESSLIST_HOST,
                    PROCESSLIST_DB,
                    PROCESSLIST_COMMAND,
                    PROCESSLIST_STATE,
                    PROCESSLIST_INFO,
                    PROCESSLIST_TIME
                FROM performance_schema.threads
                WHERE PROCESSLIST_STATE IS NOT NULL
                AND PROCESSLIST_STATE LIKE '%Waiting%'
                ORDER BY PROCESSLIST_TIME DESC
                """
            )
        except Exception as e:
            logger.error(f"Failed to query threads: {e}")
            return []

    def get_innodb_lock_waits(self) -> List[Dict[str, Any]]:
        """Get InnoDB lock wait information"""
        logger.info("Fetching InnoDB lock waits")

        try:
            # MySQL 8.4 uses performance_schema.data_lock_waits with different column names
            return self.conn.execute_query(
                """
                SELECT
                    OBJECT_INSTANCE_BEGIN,
                    REQUESTING_THREAD_ID,
                    REQUESTING_TRANSACTION_ID,
                    REQUESTING_TRANSACTION_LOCK_MODE,
                    REQUESTING_TRANSACTION_LOCK_TYPE,
                    REQUESTING_TRANSACTION_LOCK_DATA,
                    BLOCKING_THREAD_ID,
                    BLOCKING_TRANSACTION_ID,
                    BLOCKING_TRANSACTION_LOCK_MODE,
                    BLOCKING_TRANSACTION_LOCK_TYPE,
                    BLOCKING_TRANSACTION_LOCK_DATA
                FROM performance_schema.data_lock_waits
                """
            )
        except Exception as e:
            logger.error(f"Failed to query lock waits: {e}")
            return []
            logger.error(f"Failed to query lock waits: {e}")
            return []

    def show_replication_status(self) -> Dict[str, Any]:
        """Show replication status (master and slave)"""
        logger.info("Checking replication status")

        replication = {
            "is_master": False,
            "is_slave": False,
            "master_status": {},
            "slave_status": {}
        }

        # Check master/binary log status (MySQL 8.4+ uses SHOW BINARY LOG STATUS)
        try:
            # Try new syntax first (MySQL 8.4+)
            master_status = self.conn.execute_query("SHOW BINARY LOG STATUS")
            if master_status:
                replication['is_master'] = True
                replication['master_status'] = master_status[0]
        except Exception as e:
            # Fall back to old syntax for older MySQL versions
            try:
                master_status = self.conn.execute_query("SHOW MASTER STATUS")
                if master_status:
                    replication['is_master'] = True
                    replication['master_status'] = master_status[0]
            except Exception as e2:
                logger.debug(f"Master status check failed: {e2}")

        # Check slave/replica status (MySQL 8.4+ uses SHOW REPLICA STATUS)
        try:
            # Try new syntax first (MySQL 8.4+)
            slave_status = self.conn.execute_query("SHOW REPLICA STATUS")
            if slave_status:
                replication['is_slave'] = True
                replication['slave_status'] = slave_status[0]

                # Parse key replication metrics
                if slave_status:
                    status = slave_status[0]
                    replication['slave_metrics'] = {
                        "io_running": status.get('Replica_IO_Running', status.get('Slave_IO_Running', 'No')),
                        "sql_running": status.get('Replica_SQL_Running', status.get('Slave_SQL_Running', 'No')),
                        "seconds_behind_master": status.get('Seconds_Behind_Source', status.get('Seconds_Behind_Master', None)),
                        "last_error": status.get('Last_Error', ''),
                        "master_host": status.get('Source_Host', status.get('Master_Host', '')),
                        "master_port": status.get('Source_Port', status.get('Master_Port', ''))
                    }
        except Exception as e:
            # Fall back to old syntax for older MySQL versions
            try:
                slave_status = self.conn.execute_query("SHOW SLAVE STATUS")
                if slave_status:
                    replication['is_slave'] = True
                    replication['slave_status'] = slave_status[0]

                    # Parse key replication metrics
                    if slave_status:
                        status = slave_status[0]
                        replication['slave_metrics'] = {
                            "io_running": status.get('Slave_IO_Running', 'No'),
                            "sql_running": status.get('Slave_SQL_Running', 'No'),
                            "seconds_behind_master": status.get('Seconds_Behind_Master', None),
                            "last_error": status.get('Last_Error', ''),
                            "master_host": status.get('Master_Host', ''),
                            "master_port": status.get('Master_Port', '')
                        }
            except Exception as e2:
                logger.debug(f"Slave status check failed: {e2}")

        return replication

    def diagnose_all(self) -> Dict[str, Any]:
        """Run all diagnostic checks"""
        logger.info("Running full diagnostic")

        return {
            "timestamp": datetime.now().isoformat(),
            "connection_status": self.conn.test_connection(),
            "process_list": self.show_processlist_summary(),
            "locks": self.show_locks(),
            "table_lock_status": self.show_table_locks_status(),
            "deadlocks": self.detect_deadlocks(),
            "slow_query_stats": self.analyze_slow_query_stats(),
            "innodb_status": self.show_innodb_status(),
            "replication": self.show_replication_status(),
            "waiting_threads": self.analyze_waiting_threads(),
            "innodb_lock_waits": self.get_innodb_lock_waits()
        }

    def get_critical_issues(self) -> List[Dict[str, Any]]:
        """Identify critical issues from diagnostics"""
        issues = []

        # Check process list for issues
        process_summary = self.show_processlist_summary()

        if len(process_summary['long_running']) > 0:
            issues.append({
                "level": "warning",
                "type": "long_running_queries",
                "count": len(process_summary['long_running']),
                "details": process_summary['long_running']
            })

        if len(process_summary['locked']) > 0:
            issues.append({
                "level": "critical",
                "type": "locked_processes",
                "count": len(process_summary['locked']),
                "details": process_summary['locked'][:5]
            })

        # Check deadlocks
        deadlock_info = self.detect_deadlocks()
        if deadlock_info['has_deadlock']:
            issues.append({
                "level": "critical",
                "type": "deadlock_detected",
                "details": deadlock_info['last_deadlock']
            })

        # Check replication
        replication = self.show_replication_status()
        if replication['is_slave']:
            slave_metrics = replication.get('slave_metrics', {})
            if slave_metrics.get('io_running') != 'Yes' or slave_metrics.get('sql_running') != 'Yes':
                issues.append({
                    "level": "critical",
                    "type": "replication_stopped",
                    "details": slave_metrics
                })
            elif slave_metrics.get('seconds_behind_master', 0) > 60:
                issues.append({
                    "level": "warning",
                    "type": "replication_lag",
                    "lag_seconds": slave_metrics.get('seconds_behind_master')
                })

        return issues