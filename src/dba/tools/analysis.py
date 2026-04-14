"""Performance Analysis Tools for MySQL Bottleneck Detection"""
from typing import List, Dict, Any, Optional
from datetime import datetime
import re
from ..connection import MySQLConnection
from ..utils.logger import setup_logger

logger = setup_logger("dba.analysis")


class AnalysisTool:
    """MySQL Performance Analysis Tools"""

    def __init__(self, connection: MySQLConnection, llm_provider=None):
        self.conn = connection
        self.llm = llm_provider

    def analyze_slow_query(self, sql: str) -> Dict[str, Any]:
        """Comprehensive slow query analysis"""
        logger.info("Analyzing slow query")

        analysis = {
            "timestamp": datetime.now().isoformat(),
            "sql": sql[:500],
            "explain_analysis": {},
            "index_suggestions": [],
            "table_info": {},
            "root_cause": [],
            "recommendations": []
        }

        # Get EXPLAIN analysis
        try:
            explain = self.conn.execute_query(f"EXPLAIN {sql}")
            analysis['explain_analysis'] = self._analyze_explain_deep(explain)
        except Exception as e:
            logger.error(f"EXPLAIN failed: {e}")
            analysis['explain_error'] = str(e)

        # Get table information
        tables = self._extract_tables_from_sql(sql)
        for table in tables[:5]:  # Limit to 5 tables
            try:
                # Handle table names with database prefix (e.g., mysql.user)
                if '.' in table:
                    db, tbl = table.split('.')
                    analysis['table_info'][table] = {
                        "status": self.conn.execute_one(f"SHOW TABLE STATUS FROM `{db}` LIKE '{tbl}'"),
                        "indexes": self.conn.execute_query(f"SHOW INDEX FROM `{db}`.`{tbl}`")
                    }
                else:
                    analysis['table_info'][table] = {
                        "status": self.conn.execute_one(f"SHOW TABLE STATUS LIKE '{table}'"),
                        "indexes": self.conn.execute_query(f"SHOW INDEX FROM `{table}`")
                    }
            except Exception as e:
                logger.debug(f"Table info failed for {table}: {e}")

        # Identify root causes
        analysis['root_cause'] = self._identify_root_causes(analysis)

        # Generate recommendations
        analysis['recommendations'] = self._generate_recommendations(analysis)

        return analysis

    def _analyze_explain_deep(self, explain_result: List[Dict]) -> Dict[str, Any]:
        """Deep analysis of EXPLAIN result"""
        analysis = {
            "tables": [],
            "total_rows_examined": 0,
            "uses_temporary": False,
            "uses_filesort": False,
            "join_issues": [],
            "index_usage": {}
        }

        for row in explain_result:
            table = row.get('table', '')
            type_val = row.get('type', '')
            key = row.get('key', 'NULL')
            rows_val = row.get('rows', 0) or 0
            extra = row.get('Extra', '')

            analysis['total_rows_examined'] += rows_val

            table_analysis = {
                "table": table,
                "access_type": type_val,
                "key_used": key,
                "rows_examined": rows_val,
                "issues": []
            }

            # Check access type
            if type_val == 'ALL':
                table_analysis['issues'].append({
                    "severity": "high",
                    "issue": "full_table_scan",
                    "impact": f"Scanning all {rows_val} rows"
                })

            elif type_val == 'index':
                table_analysis['issues'].append({
                    "severity": "medium",
                    "issue": "full_index_scan"
                })

            elif type_val in ('ref', 'eq_ref', 'const', 'system'):
                table_analysis['issues'].append({
                    "severity": "low",
                    "issue": "efficient_access"
                })

            # Check Extra
            if 'Using temporary' in extra:
                analysis['uses_temporary'] = True
                table_analysis['issues'].append({
                    "severity": "medium",
                    "issue": "temporary_table"
                })

            if 'Using filesort' in extra:
                analysis['uses_filesort'] = True
                table_analysis['issues'].append({
                    "severity": "medium",
                    "issue": "filesort"
                })

            if 'Using join buffer' in extra:
                analysis['join_issues'].append({
                    "table": table,
                    "issue": "missing_join_index"
                })

            analysis['tables'].append(table_analysis)
            analysis['index_usage'][table] = key != 'NULL'

        return analysis

    def _extract_tables_from_sql(self, sql: str) -> List[str]:
        """Extract table names from SQL"""
        tables = []

        # FROM clause
        from_match = re.findall(r'FROM\s+`?(\w+)`?', sql, re.IGNORECASE)
        tables.extend(from_match)

        # JOIN clauses
        join_match = re.findall(r'JOIN\s+`?(\w+)`?', sql, re.IGNORECASE)
        tables.extend(join_match)

        return list(set(tables))

    def _identify_root_causes(self, analysis: Dict) -> List[Dict]:
        """Identify root causes of slow query"""
        root_causes = []

        explain = analysis.get('explain_analysis', {})

        # High rows examined
        if explain.get('total_rows_examined', 0) > 10000:
            root_causes.append({
                "cause": "high_rows_examined",
                "severity": "high",
                "value": explain.get('total_rows_examined'),
                "description": f"Query examines {explain.get('total_rows_examined')} rows"
            })

        # Full table scan
        for table in explain.get('tables', []):
            if table.get('access_type') == 'ALL':
                root_causes.append({
                    "cause": "full_table_scan",
                    "severity": "high",
                    "table": table.get('table'),
                    "description": f"Full scan on table {table.get('table')}"
                })

        # Temporary table
        if explain.get('uses_temporary'):
            root_causes.append({
                "cause": "temporary_table",
                "severity": "medium",
                "description": "Query creates temporary table"
            })

        # Filesort
        if explain.get('uses_filesort'):
            root_causes.append({
                "cause": "filesort",
                "severity": "medium",
                "description": "Query requires filesort operation"
            })

        # Missing join index
        if explain.get('join_issues'):
            root_causes.append({
                "cause": "missing_join_index",
                "severity": "medium",
                "tables": [j['table'] for j in explain['join_issues']],
                "description": "Join without proper index"
            })

        return root_causes

    def _generate_recommendations(self, analysis: Dict) -> List[Dict]:
        """Generate optimization recommendations"""
        recommendations = []

        for cause in analysis.get('root_cause', []):
            if cause['cause'] == 'full_table_scan':
                table = cause.get('table')
                if table:
                    # Get WHERE columns
                    recommendations.append({
                        "action": "add_index",
                        "table": table,
                        "suggestion": f"Add index on {table} for WHERE clause columns",
                        "priority": "high"
                    })

            elif cause['cause'] == 'high_rows_examined':
                recommendations.append({
                    "action": "optimize_query",
                    "suggestion": "Add WHERE conditions to reduce rows examined",
                    "priority": "high"
                })

            elif cause['cause'] == 'filesort':
                recommendations.append({
                    "action": "add_index",
                    "suggestion": "Add index on ORDER BY columns",
                    "priority": "medium"
                })

            elif cause['cause'] == 'temporary_table':
                recommendations.append({
                    "action": "optimize_query",
                    "suggestion": "Review GROUP BY or DISTINCT to avoid temporary table",
                    "priority": "medium"
                })

        return recommendations

    def analyze_io_wait(self) -> Dict[str, Any]:
        """Analyze IO wait events from performance_schema"""
        logger.info("Analyzing IO wait events")

        try:
            # Check if performance_schema is enabled
            perf_on = self.conn.get_global_var('performance_schema')
            if perf_on != 'ON':
                return {"error": "Performance schema not enabled", "suggestion": "Enable performance_schema"}

            # Get file IO summary
            file_io = self.conn.execute_query(
                """
                SELECT
                    FILE_NAME,
                    COUNT_READ,
                    COUNT_WRITE,
                    SUM_NUMBER_OF_BYTES_READ,
                    SUM_NUMBER_OF_BYTES_WRITE,
                    SUM_TIMER_READ / 1000000000000 as READ_TIME_SEC,
                    SUM_TIMER_WRITE / 1000000000000 as WRITE_TIME_SEC
                FROM performance_schema.file_summary_by_instance
                ORDER BY SUM_TIMER_READ + SUM_TIMER_WRITE DESC
                LIMIT 20
                """
            )

            # Get IO wait events
            io_waits = self.conn.execute_query(
                """
                SELECT
                    EVENT_NAME,
                    COUNT_STAR,
                    SUM_TIMER_WAIT / 1000000000000 as TOTAL_TIME_SEC,
                    AVG_TIMER_WAIT / 1000000 as AVG_TIME_MS
                FROM performance_schema.events_waits_summary_global_by_event_name
                WHERE EVENT_NAME LIKE 'wait/io/%'
                ORDER BY SUM_TIMER_WAIT DESC
                LIMIT 10
                """
            )

            return {
                "file_io_summary": file_io,
                "io_wait_events": io_waits,
                "analysis": self._analyze_io_patterns(file_io, io_waits)
            }

        except Exception as e:
            logger.error(f"IO wait analysis failed: {e}")
            return {"error": str(e)}

    def _analyze_io_patterns(self, file_io: List, io_waits: List) -> Dict[str, Any]:
        """Analyze IO patterns and identify bottlenecks"""
        analysis = {
            "slow_files": [],
            "high_activity_files": [],
            "io_bottleneck": False
        }

        for file in file_io[:10]:
            read_time = file.get('READ_TIME_SEC', 0) or 0
            write_time = file.get('WRITE_TIME_SEC', 0) or 0
            total_time = read_time + write_time

            if total_time > 1.0:  # More than 1 second total wait
                analysis['slow_files'].append({
                    "file": file.get('FILE_NAME', ''),
                    "total_wait_sec": round(total_time, 3),
                    "reads": file.get('COUNT_READ', 0),
                    "writes": file.get('COUNT_WRITE', 0)
                })

            read_count = file.get('COUNT_READ', 0) or 0
            write_count = file.get('COUNT_WRITE', 0) or 0
            if read_count + write_count > 10000:
                analysis['high_activity_files'].append({
                    "file": file.get('FILE_NAME', ''),
                    "total_ops": read_count + write_count
                })

        # Check if IO is bottleneck
        for wait in io_waits:
            if wait.get('TOTAL_TIME_SEC', 0) > 10:
                analysis['io_bottleneck'] = True
                analysis['bottleneck_event'] = wait.get('EVENT_NAME')

        return analysis

    def analyze_lock_wait(self) -> Dict[str, Any]:
        """Analyze lock wait events"""
        logger.info("Analyzing lock wait events")

        try:
            # Get lock wait summary (MySQL 8.4 compatible)
            # table_lock_waits_summary_by_table doesn't have LOCK_TYPE/LOCK_MODE in MySQL 8.4
            lock_waits = self.conn.execute_query(
                """
                SELECT
                    OBJECT_SCHEMA,
                    OBJECT_NAME,
                    COUNT_STAR,
                    COUNT_READ,
                    COUNT_WRITE,
                    SUM_TIMER_WAIT / 1000000000000 as TOTAL_WAIT_SEC,
                    AVG_TIMER_WAIT / 1000000 as AVG_WAIT_MS
                FROM performance_schema.table_lock_waits_summary_by_table
                WHERE COUNT_STAR > 0
                ORDER BY SUM_TIMER_WAIT DESC
                LIMIT 20
                """
            )

            # Get InnoDB lock waits (MySQL 8.4 compatible)
            # data_locks table structure changed in MySQL 8.4
            innodb_locks = self.conn.execute_query(
                """
                SELECT
                    ENGINE_LOCK_ID,
                    ENGINE_TRANSACTION_ID,
                    LOCK_MODE,
                    LOCK_TYPE,
                    OBJECT_SCHEMA,
                    OBJECT_NAME,
                    INDEX_NAME,
                    LOCK_DATA
                FROM performance_schema.data_locks
                WHERE LOCK_STATUS = 'WAITING'
                """
            )

            return {
                "table_lock_waits": lock_waits,
                "innodb_waiting_locks": innodb_locks,
                "analysis": self._analyze_lock_patterns(lock_waits, innodb_locks)
            }

        except Exception as e:
            logger.error(f"Lock wait analysis failed: {e}")
            return {"error": str(e)}

    def _analyze_lock_patterns(self, lock_waits: List, innodb_locks: List) -> Dict[str, Any]:
        """Analyze lock patterns"""
        analysis = {
            "hot_tables": [],
            "lock_conflicts": len(innodb_locks),
            "recommendations": []
        }

        for wait in lock_waits[:10]:
            total_wait = wait.get('TOTAL_WAIT_SEC', 0) or 0
            if total_wait > 0.1:
                analysis['hot_tables'].append({
                    "table": f"{wait.get('OBJECT_SCHEMA', '')}.{wait.get('OBJECT_NAME', '')}",
                    "lock_type": wait.get('LOCK_TYPE', ''),
                    "wait_count": wait.get('COUNT_STAR', 0),
                    "total_wait_sec": round(total_wait, 4)
                })

        if len(innodb_locks) > 5:
            analysis['recommendations'].append({
                "action": "optimize_transactions",
                "suggestion": "Multiple lock conflicts detected. Review transaction isolation and commit timing"
            })

        return analysis

    def analyze_memory_usage(self) -> Dict[str, Any]:
        """Analyze MySQL memory usage"""
        logger.info("Analyzing memory usage")

        analysis = {
            "global_buffers": {},
            "thread_buffers": {},
            "memory_summary": [],
            "recommendations": []
        }

        # Get global buffer sizes
        analysis['global_buffers'] = {
            "innodb_buffer_pool_size": self._parse_size(
                self.conn.get_global_var('innodb_buffer_pool_size')
            ),
            "key_buffer_size": self._parse_size(
                self.conn.get_global_var('key_buffer_size')
            ),
            "query_cache_size": self._parse_size(
                self.conn.get_global_var('query_cache_size')
            ),
            "tmp_table_size": self._parse_size(
                self.conn.get_global_var('tmp_table_size')
            ),
            "max_heap_table_size": self._parse_size(
                self.conn.get_global_var('max_heap_table_size')
            )
        }

        # Get buffer pool status
        innodb_status = self.conn.execute_one("SHOW ENGINE INNODB STATUS")
        if innodb_status:
            status_text = innodb_status.get('Status', '')
            analysis['innodb_buffer_pool'] = self._parse_buffer_pool_status(status_text)

        # Get performance_schema memory summary
        try:
            perf_on = self.conn.get_global_var('performance_schema')
            if perf_on == 'ON':
                analysis['memory_summary'] = self.conn.execute_query(
                    """
                    SELECT
                        EVENT_NAME,
                        SUM_NUMBER_OF_BYTES_ALLOC / 1024 / 1024 as ALLOC_MB,
                        SUM_NUMBER_OF_BYTES_FREE / 1024 / 1024 as FREE_MB,
                        CURRENT_NUMBER_OF_BYTES_USED / 1024 / 1024 as USED_MB
                    FROM performance_schema.memory_summary_global_by_event_name
                    WHERE CURRENT_NUMBER_OF_BYTES_USED > 0
                    ORDER BY CURRENT_NUMBER_OF_BYTES_USED DESC
                    LIMIT 20
                    """
                )
        except Exception as e:
            logger.debug(f"Memory summary query failed: {e}")

        # Generate recommendations
        buffer_pool_size = analysis['global_buffers'].get('innodb_buffer_pool_size', 0)
        if buffer_pool_size:
            analysis['recommendations'].append({
                "item": "innodb_buffer_pool_size",
                "current_mb": buffer_pool_size,
                "suggestion": "Ensure buffer pool is 70-80% of available RAM for InnoDB-heavy workloads"
            })

        return analysis

    def _parse_size(self, value: Any) -> float:
        """Parse size value (handles suffixes like M, G)"""
        if value is None:
            return 0

        value_str = str(value)

        if value_str.endswith('M'):
            return float(value_str[:-1])
        elif value_str.endswith('G'):
            return float(value_str[:-1]) * 1024
        elif value_str.endswith('K'):
            return float(value_str[:-1]) / 1024
        else:
            try:
                return float(value_str) / 1024 / 1024  # Bytes to MB
            except ValueError:
                return 0

    def _parse_buffer_pool_status(self, status_text: str) -> Dict[str, Any]:
        """Parse InnoDB buffer pool status"""
        buffer_pool = {}

        # Extract buffer pool section
        if 'BUFFER POOL AND MEMORY' in status_text:
            section = status_text.split('BUFFER POOL AND MEMORY')[1]
            section = section.split('***')[0] if '***' in section else section

            # Parse key metrics
            patterns = {
                'total_memory_allocated': r'Total memory allocated.*?(\d+)',
                'buffer_pool_size': r'Buffer pool size.*?(\d+)',
                'free_buffers': r'Free buffers.*?(\d+)',
                'database_pages': r'Database pages.*?(\d+)',
                'modified_db_pages': r'Modified db pages.*?(\d+)',
                'reads': r'Buffer pool reads.*?(\d+)',
                'read_hits': r'Buffer pool read hits.*?(\d+)',
            }

            for key, pattern in patterns.items():
                match = re.search(pattern, section)
                if match:
                    buffer_pool[key] = int(match.group(1))

            # Calculate hit rate
            reads = buffer_pool.get('reads', 0)
            hits = buffer_pool.get('read_hits', 0)
            if reads + hits > 0:
                buffer_pool['hit_rate'] = round(hits / (reads + hits) * 100, 2)

        return buffer_pool

    def analyze_thread_activity(self) -> Dict[str, Any]:
        """Analyze thread activity"""
        logger.info("Analyzing thread activity")

        try:
            # Get thread summary
            threads = self.conn.execute_query(
                """
                SELECT
                    THREAD_ID,
                    PROCESSLIST_ID,
                    PROCESSLIST_USER,
                    PROCESSLIST_HOST,
                    PROCESSLIST_DB,
                    PROCESSLIST_COMMAND,
                    PROCESSLIST_STATE,
                    PROCESSLIST_TIME
                FROM performance_schema.threads
                WHERE PROCESSLIST_ID IS NOT NULL
                ORDER BY PROCESSLIST_TIME DESC
                LIMIT 50
                """
            )

            # Summarize by state
            state_summary = {}
            for thread in threads:
                state = thread.get('PROCESSLIST_STATE', 'NULL') or 'NULL'
                state_summary[state] = state_summary.get(state, 0) + 1

            return {
                "threads": threads,
                "state_summary": state_summary,
                "total_threads": len(threads),
                "long_running": [
                    t for t in threads
                    if t.get('PROCESSLIST_TIME', 0) and t.get('PROCESSLIST_TIME') > 30
                ]
            }

        except Exception as e:
            logger.error(f"Thread activity analysis failed: {e}")
            return {"error": str(e)}

    def get_blocking_sessions(self) -> Dict[str, Any]:
        """Identify blocking sessions and lock chains"""
        logger.info("Identifying blocking sessions")

        try:
            # Get process list
            processes = self.conn.execute_query("SHOW FULL PROCESSLIST")

            # Find blocking sessions
            blocking = []
            waiting = []

            for proc in processes:
                state = proc.get('State', '')
                if state and ('Waiting for' in state or 'Locked' in state):
                    waiting.append(proc)

            # Get InnoDB transaction info
            try:
                trx_info = self.conn.execute_query(
                    """
                    SELECT
                        trx_id,
                        trx_state,
                        trx_started,
                        trx_mysql_thread_id,
                        trx_query,
                        trx_rows_locked,
                        trx_lock_structs
                    FROM information_schema.INNODB_TRX
                    ORDER BY trx_started ASC
                    """
                )

                # Identify potential blockers
                for trx in trx_info:
                    if trx.get('trx_rows_locked', 0) > 100 or trx.get('trx_lock_structs', 0) > 10:
                        blocking.append({
                            "trx_id": trx.get('trx_id'),
                            "thread_id": trx.get('trx_mysql_thread_id'),
                            "rows_locked": trx.get('trx_rows_locked'),
                            "lock_structs": trx.get('trx_lock_structs'),
                            "query": trx.get('trx_query', '')[:100] if trx.get('trx_query') else None,
                            "started": trx.get('trx_started')
                        })

            except Exception as e:
                logger.debug(f"Transaction info query failed: {e}")

            return {
                "waiting_sessions": waiting,
                "potential_blockers": blocking,
                "lock_chain": self._build_lock_chain(waiting, blocking)
            }

        except Exception as e:
            logger.error(f"Blocking sessions analysis failed: {e}")
            return {"error": str(e)}

    def _build_lock_chain(self, waiting: List, blocking: List) -> List[Dict]:
        """Build lock chain showing who is blocking whom"""
        lock_chain = []

        for wait_session in waiting[:10]:
            chain_entry = {
                "waiting_session": wait_session.get('Id'),
                "waiting_user": wait_session.get('User'),
                "waiting_state": wait_session.get('State'),
                "waiting_query": (wait_session.get('Info', '') or '')[:50],
                "blocked_by": []
            }

            # Try to identify blocker
            for blocker in blocking:
                if blocker.get('trx_id'):
                    chain_entry['blocked_by'].append({
                        "trx_id": blocker.get('trx_id'),
                        "thread_id": blocker.get('thread_id'),
                        "rows_locked": blocker.get('rows_locked')
                    })

            lock_chain.append(chain_entry)

        return lock_chain

    def analyze_bottleneck(self) -> Dict[str, Any]:
        """Comprehensive bottleneck analysis"""
        logger.info("Running comprehensive bottleneck analysis")

        return {
            "timestamp": datetime.now().isoformat(),
            "io_analysis": self.analyze_io_wait(),
            "lock_analysis": self.analyze_lock_wait(),
            "memory_analysis": self.analyze_memory_usage(),
            "thread_analysis": self.analyze_thread_activity(),
            "blocking_sessions": self.get_blocking_sessions(),
            "summary": self._summarize_bottleneck()
        }

    def _summarize_bottleneck(self) -> Dict[str, Any]:
        """Summarize identified bottlenecks"""
        summary = {
            "bottlenecks": [],
            "severity": "low"
        }

        # Check IO
        io_analysis = self.analyze_io_wait()
        if io_analysis.get('analysis', {}).get('io_bottleneck'):
            summary['bottlenecks'].append({
                "type": "io",
                "severity": "high",
                "description": "High IO wait times detected"
            })
            summary['severity'] = "high"

        # Check locks
        lock_analysis = self.analyze_lock_wait()
        if lock_analysis.get('analysis', {}).get('lock_conflicts', 0) > 5:
            summary['bottlenecks'].append({
                "type": "lock",
                "severity": "medium",
                "description": "Multiple lock conflicts detected"
            })
            if summary['severity'] == "low":
                summary['severity'] = "medium"

        # Check threads
        blocking = self.get_blocking_sessions()
        if len(blocking.get('waiting_sessions', [])) > 3:
            summary['bottlenecks'].append({
                "type": "blocking",
                "severity": "high",
                "description": f"{len(blocking['waiting_sessions'])} sessions waiting"
            })
            summary['severity'] = "high"

        return summary