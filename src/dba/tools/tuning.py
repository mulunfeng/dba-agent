"""SQL Tuning Tools for MySQL Query Optimization"""
from typing import List, Dict, Any, Optional
from datetime import datetime
import re
from ..connection import MySQLConnection
from ..utils.logger import setup_logger

logger = setup_logger("dba.tuning")


class TuningTool:
    """MySQL SQL Tuning Tools"""

    def __init__(self, connection: MySQLConnection, llm_provider=None):
        self.conn = connection
        self.llm = llm_provider

    def explain_query(self, sql: str) -> Dict[str, Any]:
        """Run EXPLAIN on SQL query and analyze results"""
        logger.info(f"Running EXPLAIN on query")

        # Clean SQL
        sql = sql.strip()
        if sql.endswith(';'):
            sql = sql[:-1]

        try:
            # Run EXPLAIN
            explain_result = self.conn.execute_query(f"EXPLAIN {sql}")

            analysis = {
                "query": sql[:200],
                "explain_result": explain_result,
                "issues": [],
                "suggestions": [],
                "score": 100  # Start with perfect score, reduce for issues
            }

            # Analyze each row in EXPLAIN result
            for row in explain_result:
                self._analyze_explain_row(row, analysis)

            return analysis
        except Exception as e:
            logger.error(f"EXPLAIN failed: {e}")
            return {"error": str(e), "query": sql[:200]}

    def _analyze_explain_row(self, row: Dict[str, Any], analysis: Dict[str, Any]):
        """Analyze single EXPLAIN row for issues"""
        table = row.get('table', '')
        type_val = row.get('type', '')
        key = row.get('key', 'NULL')
        rows_examined = row.get('rows', 0)
        extra = row.get('Extra', '')

        # Check for ALL (full table scan)
        if type_val == 'ALL':
            analysis['issues'].append({
                "table": table,
                "issue": "full_table_scan",
                "severity": "high",
                "description": f"Full table scan on {table}"
            })
            analysis['score'] -= 20
            analysis['suggestions'].append({
                "table": table,
                "suggestion": f"Consider adding index on {table} to avoid full scan"
            })

        # Check for type 'index' (full index scan)
        if type_val == 'index':
            analysis['issues'].append({
                "table": table,
                "issue": "full_index_scan",
                "severity": "medium",
                "description": f"Full index scan on {table}"
            })
            analysis['score'] -= 10

        # Check for large rows_examined
        if rows_examined > 10000:
            analysis['issues'].append({
                "table": table,
                "issue": "large_rows_examined",
                "severity": "medium",
                "rows": rows_examined,
                "description": f"Examining {rows_examined} rows on {table}"
            })
            analysis['score'] -= min(15, rows_examined / 1000)

        # Check Extra column for issues
        if extra:
            if 'Using filesort' in extra:
                analysis['issues'].append({
                    "table": table,
                    "issue": "filesort",
                    "severity": "medium",
                    "description": "Using filesort for sorting"
                })
                analysis['score'] -= 10
                analysis['suggestions'].append({
                    "table": table,
                    "suggestion": "Consider adding index for ORDER BY columns"
                })

            if 'Using temporary' in extra:
                analysis['issues'].append({
                    "table": table,
                    "issue": "temporary_table",
                    "severity": "medium",
                    "description": "Using temporary table"
                })
                analysis['score'] -= 10

            if 'Using join buffer' in extra:
                analysis['issues'].append({
                    "table": table,
                    "issue": "join_buffer",
                    "severity": "low",
                    "description": "Using join buffer (possible missing index)"
                })
                analysis['score'] -= 5

        # Check for NULL key
        if key == 'NULL' and type_val not in ('system', 'const'):
            analysis['suggestions'].append({
                "table": table,
                "suggestion": f"No index used for {table}, consider adding appropriate index"
            })

    def analyze_table(self, table: str, database: str = None) -> Dict[str, Any]:
        """Run ANALYZE TABLE to update statistics"""
        logger.info(f"Analyzing table: {table}")

        table_ref = f"`{database}`.`{table}`" if database else f"`{table}`"

        try:
            result = self.conn.execute_query(f"ANALYZE TABLE {table_ref}")
            return {
                "success": True,
                "table": table_ref,
                "result": result,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"ANALYZE TABLE failed: {e}")
            return {"success": False, "error": str(e)}

    def optimize_table(self, table: str, database: str = None) -> Dict[str, Any]:
        """Run OPTIMIZE TABLE to defragment and rebuild"""
        logger.info(f"Optimizing table: {table}")

        table_ref = f"`{database}`.`{table}`" if database else f"`{table}`"

        try:
            result = self.conn.execute_query(f"OPTIMIZE TABLE {table_ref}")
            return {
                "success": True,
                "table": table_ref,
                "result": result,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"OPTIMIZE TABLE failed: {e}")
            return {"success": False, "error": str(e)}

    def show_indexes(self, table: str, database: str = None) -> List[Dict[str, Any]]:
        """Show indexes on table"""
        logger.info(f"Showing indexes for: {table}")

        table_ref = f"`{database}`.`{table}`" if database else f"`{table}`"

        try:
            return self.conn.execute_query(f"SHOW INDEX FROM {table_ref}")
        except Exception as e:
            logger.error(f"SHOW INDEX failed: {e}")
            return []

    def show_table_status(self, table: str = None, database: str = None) -> Dict[str, Any]:
        """Show table status including size, rows, engine"""
        logger.info(f"Getting table status")

        if table:
            table_ref = f"`{database}`.`{table}`" if database else f"`{table}`"
            query = f"SHOW TABLE STATUS LIKE '{table}'"
        else:
            if database:
                self.conn.execute_write(f"USE `{database}`")
            query = "SHOW TABLE STATUS"

        try:
            results = self.conn.execute_query(query)

            # Parse and format results
            tables_info = []
            for row in results:
                name = row.get('Name', '')
                data_size = row.get('Data_length', 0) or 0
                index_size = row.get('Index_length', 0) or 0
                total_size = data_size + index_size

                tables_info.append({
                    "name": name,
                    "engine": row.get('Engine', ''),
                    "rows": row.get('Rows', 0) or 0,
                    "data_size_mb": round(data_size / 1024 / 1024, 2),
                    "index_size_mb": round(index_size / 1024 / 1024, 2),
                    "total_size_mb": round(total_size / 1024 / 1024, 2),
                    "auto_increment": row.get('Auto_increment', ''),
                    "create_time": row.get('Create_time', ''),
                    "update_time": row.get('Update_time', ''),
                    "collation": row.get('Collation', ''),
                    "comment": row.get('Comment', '')
                })

            if table:
                return tables_info[0] if tables_info else {}
            return {"tables": tables_info}

        except Exception as e:
            logger.error(f"SHOW TABLE STATUS failed: {e}")
            return {"error": str(e)}

    def get_table_schema(self, table: str, database: str = None) -> List[Dict[str, Any]]:
        """Get table schema (columns and types)"""
        table_ref = f"`{database}`.`{table}`" if database else f"`{table}`"

        try:
            return self.conn.execute_query(f"DESCRIBE {table_ref}")
        except Exception as e:
            logger.error(f"DESCRIBE failed: {e}")
            return []

    def suggest_indexes(self, sql: str) -> Dict[str, Any]:
        """Generate index suggestions based on EXPLAIN analysis"""
        logger.info("Generating index suggestions")

        explain_result = self.explain_query(sql)

        if 'error' in explain_result:
            return explain_result

        suggestions = explain_result.get('suggestions', [])

        # Parse SQL to find referenced columns
        table_columns = self._extract_table_columns_from_sql(sql)

        # Enhance suggestions with specific column info
        enhanced_suggestions = []
        for suggestion in suggestions:
            table = suggestion.get('table')
            if table in table_columns:
                cols = table_columns[table]
                enhanced_suggestions.append({
                    "table": table,
                    "columns": cols,
                    "suggestion": f"CREATE INDEX idx_{table}_{('_'.join(cols[:3]))} ON {table}({', '.join(cols[:3])})",
                    "reason": suggestion.get('suggestion')
                })

        return {
            "query": sql[:200],
            "suggestions": enhanced_suggestions,
            "explain_issues": explain_result.get('issues', []),
            "score": explain_result.get('score', 100)
        }

    def _extract_table_columns_from_sql(self, sql: str) -> Dict[str, List[str]]:
        """Extract table and column references from SQL"""
        table_columns = {}

        # Simple pattern for WHERE clause columns
        # This is a basic implementation - could be enhanced with proper SQL parsing
        where_match = re.search(r'WHERE\s+(.+?)(?:ORDER|GROUP|LIMIT|$)', sql, re.IGNORECASE)
        if where_match:
            where_clause = where_match.group(1)

            # Extract column names (simple pattern)
            columns = re.findall(r'(\w+)\s*[=<>]', where_clause)
            if columns:
                # Assume single table for simplicity
                table_match = re.search(r'FROM\s+`?(\w+)`?', sql, re.IGNORECASE)
                if table_match:
                    table = table_match.group(1)
                    table_columns[table] = columns

        # Extract ORDER BY columns
        order_match = re.search(r'ORDER\s+BY\s+(.+?)(?:LIMIT|$)', sql, re.IGNORECASE)
        if order_match:
            order_cols = re.findall(r'`?(\w+)`?', order_match.group(1))
            for table in table_columns:
                table_columns[table].extend([c for c in order_cols if c not in table_columns[table]])

        return table_columns

    def capture_slow_queries(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Capture slow queries from slow log"""
        logger.info(f"Capturing slow queries (limit={limit})")

        try:
            queries = self.conn.execute_query(
                f"""
                SELECT
                    start_time,
                    query_time,
                    lock_time,
                    rows_sent,
                    rows_examined,
                    sql_text
                FROM mysql.slow_log
                ORDER BY query_time DESC
                LIMIT {limit}
                """
            )
            return queries
        except Exception as e:
            logger.error(f"Failed to query slow_log: {e}")
            return []

    def batch_tune_slow_queries(self, limit: int = 10) -> Dict[str, Any]:
        """Generate tuning suggestions for top slow queries"""
        logger.info(f"Batch tuning slow queries (limit={limit})")

        slow_queries = self.capture_slow_queries(limit)

        if not slow_queries:
            return {
                "message": "No slow queries found or slow_log not enabled",
                "queries": []
            }

        tuning_results = []
        for query in slow_queries:
            sql_text = query.get('sql_text', '')
            if sql_text:
                result = self.explain_query(sql_text)
                tuning_results.append({
                    "query_time": query.get('query_time'),
                    "sql": sql_text[:200],
                    "explain": result
                })

        return {
            "total_analyzed": len(tuning_results),
            "queries": tuning_results,
            "timestamp": datetime.now().isoformat()
        }

    def optimize_query_with_llm(self, sql: str) -> Dict[str, Any]:
        """Use LLM to generate optimization suggestions"""
        logger.info("Generating LLM-powered optimization suggestions")

        if not self.llm:
            return {
                "error": "LLM provider not configured",
                "fallback": self.suggest_indexes(sql)
            }

        # Get EXPLAIN result and table info for context
        explain_result = self.explain_query(sql)

        # Extract table names from SQL
        table_match = re.findall(r'FROM\s+`?(\w+)`?|JOIN\s+`?(\w+)`?', sql, re.IGNORECASE)
        tables = [t[0] or t[1] for t in table_match]

        table_info = {}
        for table in tables:
            table_info[table] = {
                "indexes": self.show_indexes(table),
                "schema": self.get_table_schema(table)
            }

        context = {
            "sql": sql,
            "explain_result": explain_result,
            "table_info": table_info
        }

        try:
            suggestions = self.llm.generate_tuning_suggestions(context)
            return {
                "sql": sql[:200],
                "llm_suggestions": suggestions,
                "explain_analysis": explain_result
            }
        except Exception as e:
            logger.error(f"LLM suggestions failed: {e}")
            return {
                "error": str(e),
                "fallback": self.suggest_indexes(sql)
            }

    def check_table_fragmentation(self, table: str, database: str = None) -> Dict[str, Any]:
        """Check table fragmentation level"""
        logger.info(f"Checking fragmentation for: {table}")

        table_ref = f"`{database}`.`{table}`" if database else f"`{table}`"

        try:
            # Get table status
            status = self.conn.execute_one(
                f"SHOW TABLE STATUS LIKE '{table}'"
            )

            if not status:
                return {"error": f"Table {table} not found"}

            data_size = status.get('Data_length', 0) or 0
            index_size = status.get('Index_length', 0) or 0
            data_free = status.get('Data_free', 0) or 0
            rows = status.get('Rows', 0) or 0

            # Calculate fragmentation ratio
            total_size = data_size + index_size
            fragmentation_ratio = (data_free / total_size * 100) if total_size > 0 else 0

            needs_optimize = fragmentation_ratio > 10 or data_free > 10 * 1024 * 1024

            return {
                "table": table,
                "data_size_mb": round(data_size / 1024 / 1024, 2),
                "index_size_mb": round(index_size / 1024 / 1024, 2),
                "data_free_mb": round(data_free / 1024 / 1024, 2),
                "fragmentation_ratio": round(fragmentation_ratio, 2),
                "rows": rows,
                "needs_optimize": needs_optimize,
                "suggestion": "Run OPTIMIZE TABLE to defragment" if needs_optimize else "Table is healthy"
            }
        except Exception as e:
            logger.error(f"Fragmentation check failed: {e}")
            return {"error": str(e)}

    def get_unused_indexes(self) -> List[Dict[str, Any]]:
        """Find potentially unused indexes"""
        logger.info("Finding unused indexes")

        try:
            # Query from performance_schema
            return self.conn.execute_query(
                """
                SELECT
                    OBJECT_SCHEMA,
                    OBJECT_NAME,
                    INDEX_NAME,
                    COUNT_READ,
                    COUNT_WRITE
                FROM performance_schema.table_io_waits_summary_by_index_usage
                WHERE INDEX_NAME IS NOT NULL
                AND OBJECT_SCHEMA NOT IN ('mysql', 'performance_schema', 'information_schema')
                ORDER BY COUNT_READ + COUNT_WRITE ASC
                LIMIT 20
                """
            )
        except Exception as e:
            logger.error(f"Unused index query failed: {e}")
            return []