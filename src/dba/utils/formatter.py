"""Result Formatting Utilities"""
from typing import Dict, Any, List
from tabulate import tabulate
import json


def format_table(data: List[Dict[str, Any]], headers: List[str] = None) -> str:
    """Format data as table"""
    if not data:
        return "No data"

    if headers is None:
        headers = list(data[0].keys()) if data else []

    return tabulate(data, headers=headers, tablefmt='grid')


def format_json(data: Dict[str, Any]) -> str:
    """Format data as JSON"""
    return json.dumps(data, indent=2, default=str)


def format_metrics(metrics: Dict[str, Any]) -> str:
    """Format metrics for display"""
    lines = []

    for category, values in metrics.items():
        if isinstance(values, dict):
            lines.append(f"\n=== {category.upper()} ===")
            for metric, value in values.items():
                if isinstance(value, (int, float, str)):
                    lines.append(f"  {metric}: {value}")
        elif isinstance(values, list):
            lines.append(f"\n=== {category.upper()} ===")
            lines.append(f"  count: {len(values)}")

    return '\n'.join(lines)


def format_alert_summary(summary: Dict[str, Any]) -> str:
    """Format alert summary"""
    lines = [
        f"Health Status: {summary.get('health_status', 'unknown')}",
        f"Critical Alerts: {summary.get('critical_count', 0)}",
        f"Warning Alerts: {summary.get('warning_count', 0)}",
    ]

    if summary.get('recent_alerts'):
        lines.append("\nRecent Alerts:")
        for alert in summary['recent_alerts']:
            lines.append(f"  [{alert['level']}] {alert['name']}: {alert['message']}")

    return '\n'.join(lines)


def format_diagnosis(diagnosis: Dict[str, Any]) -> str:
    """Format diagnosis result"""
    lines = ["=== MySQL Diagnostic Report ===\n"]

    if 'connection_status' in diagnosis:
        conn = diagnosis['connection_status']
        lines.append(f"Connection: {'OK' if conn.get('success') else 'FAILED'}")
        if conn.get('success'):
            lines.append(f"  Version: {conn.get('version', 'unknown')}")
            lines.append(f"  Uptime: {conn.get('uptime', 0)} seconds")

    if 'process_list' in diagnosis:
        proc = diagnosis['process_list']
        lines.append(f"\nProcess Summary:")
        lines.append(f"  Total: {proc.get('total', 0)}")
        if proc.get('long_running'):
            lines.append(f"  Long Running: {len(proc['long_running'])}")

    if 'deadlocks' in diagnosis:
        deadlock = diagnosis['deadlocks']
        if deadlock.get('has_deadlock'):
            lines.append(f"\n[!] Deadlock Detected!")

    if 'replication' in diagnosis:
        rep = diagnosis['replication']
        if rep.get('is_slave'):
            slave = rep.get('slave_metrics', {})
            lines.append(f"\nReplication Status:")
            lines.append(f"  IO Running: {slave.get('io_running', 'No')}")
            lines.append(f"  SQL Running: {slave.get('sql_running', 'No')}")
            lines.append(f"  Seconds Behind: {slave.get('seconds_behind_master', 'N/A')}")

    return '\n'.join(lines)


def format_explain_result(result: Dict[str, Any]) -> str:
    """Format EXPLAIN analysis result"""
    lines = []

    if 'error' in result:
        return f"Error: {result['error']}"

    lines.append(f"Query Score: {result.get('score', 100)}/100")

    if result.get('explain_result'):
        lines.append("\nExecution Plan:")
        for row in result['explain_result']:
            lines.append(
                f"  Table: {row.get('table', 'N/A')} | "
                f"Type: {row.get('type', 'N/A')} | "
                f"Key: {row.get('key', 'NULL')} | "
                f"Rows: {row.get('rows', 'N/A')}"
            )

    if result.get('issues'):
        lines.append("\nIssues:")
        for issue in result['issues']:
            lines.append(f"  [{issue.get('severity', 'unknown')}] {issue.get('description', issue)}")

    if result.get('suggestions'):
        lines.append("\nSuggestions:")
        for sug in result['suggestions']:
            lines.append(f"  - {sug.get('suggestion', sug)}")

    return '\n'.join(lines)