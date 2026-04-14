"""Test Report Generator"""
import unittest
import sys
import os
from datetime import datetime

sys.path.insert(0, '/Users/yoshine/claude/github/dba-agent/src')

from dba.config import DBAConfig
from dba.agent import DBAAgent


class TestReport(unittest.TestCase):
    """Test Report Generation"""

    def setUp(self):
        """Setup test"""
        self.config = DBAConfig()
        self.agent = DBAAgent(self.config)

    def tearDown(self):
        self.agent.close()

    def test_generate_report(self):
        """Test comprehensive report"""
        report = self.agent.generate_report()
        self.assertIn('timestamp', report)
        self.assertIn('connection', report)
        self.assertIn('health_summary', report)
        self.assertIn('recommendations', report)
        print(f"✓ Report generated with {len(report.get('recommendations', []))} recommendations")

    def test_diagnose(self):
        """Test diagnosis"""
        result = self.agent.diagnose()
        self.assertIn('connection_status', result)
        self.assertTrue(result['connection_status']['success'])
        print(f"✓ Diagnosis completed")

    def test_get_metrics(self):
        """Test metrics collection"""
        metrics = self.agent.get_metrics()
        self.assertIn('system', metrics)
        self.assertIn('mysql', metrics)
        print(f"✓ Metrics collected: health_score={metrics.get('summary', {}).get('health_score')}")

    def test_check_alerts(self):
        """Test alert checking"""
        alerts = self.agent.check_alerts()
        self.assertIn('summary', alerts)
        print(f"✓ Alerts checked: status={alerts['summary'].get('health_status')}")


def generate_test_report():
    """Generate final test report"""
    config = DBAConfig()
    agent = DBAAgent(config)

    report_lines = [
        "# DBA Agent Test Report",
        "",
        f"## Test Environment",
        f"- MySQL Host: {config.mysql.host}:{config.mysql.port}",
        f"- MySQL User: {config.mysql.user}",
        f"- Test Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## Test Results Summary",
        "",
    ]

    # Run all tests and collect results
    test_results = []

    # Connection test
    try:
        conn_result = agent.conn.test_connection()
        test_results.append(("Connection", "PASS", conn_result.get('version', 'unknown')))
    except Exception as e:
        test_results.append(("Connection", "FAIL", str(e)))

    # Diagnostic test
    try:
        diag = agent.tools.diagnostic.show_processlist()
        test_results.append(("Diagnostic", "PASS", f"{len(diag)} processes"))
    except Exception as e:
        test_results.append(("Diagnostic", "FAIL", str(e)))

    # Tuning test
    try:
        tune = agent.tools.tuning.explain_query("SELECT 1")
        test_results.append(("Tuning", "PASS", f"score={tune.get('score', 100)}"))
    except Exception as e:
        test_results.append(("Tuning", "FAIL", str(e)))

    # Analysis test
    try:
        analysis = agent.tools.analysis.analyze_bottleneck()
        test_results.append(("Analysis", "PASS", f"severity={analysis.get('summary', {}).get('severity')}"))
    except Exception as e:
        test_results.append(("Analysis", "FAIL", str(e)))

    # Monitor test
    try:
        metrics = agent.tools.monitor.get_all_metrics()
        test_results.append(("Monitor", "PASS", f"health_score={metrics.get('summary', {}).get('health_score')}"))
    except Exception as e:
        test_results.append(("Monitor", "FAIL", str(e)))

    # Alert test
    try:
        alerts = agent.tools.alert.get_alert_summary()
        test_results.append(("Alert", "PASS", f"status={alerts.get('health_status')}"))
    except Exception as e:
        test_results.append(("Alert", "FAIL", str(e)))

    # Storage test
    try:
        agent.storage.save_single_metric("test.metric", 100.0, "test")
        history = agent.storage.get_history("test.metric", hours=1)
        test_results.append(("Storage", "PASS", f"{len(history)} records"))
    except Exception as e:
        test_results.append(("Storage", "FAIL", str(e)))

    # Format results table
    report_lines.append("| Module | Status | Result |")
    report_lines.append("|--------|--------|--------|")

    passed = 0
    failed = 0

    for name, status, result in test_results:
        report_lines.append(f"| {name} | {status} | {result} |")
        if status == "PASS":
            passed += 1
        else:
            failed += 1

    report_lines.append("")
    report_lines.append(f"**Total Tests: {passed + failed} | Passed: {passed} | Failed: {failed} | Pass Rate: {passed/(passed+failed)*100:.1f}%**")
    report_lines.append("")

    # Detailed results
    report_lines.append("## Detailed Test Results")
    report_lines.append("")

    # Connection details
    try:
        conn_info = agent.conn.test_connection()
        report_lines.append("### 1. Connection Test")
        report_lines.append(f"- **Success**: {conn_info.get('success', False)}")
        report_lines.append(f"- **Version**: {conn_info.get('version', 'unknown')}")
        report_lines.append(f"- **Uptime**: {conn_info.get('uptime', 0)} seconds")
        report_lines.append("")
    except Exception as e:
        report_lines.append(f"### 1. Connection Test: FAILED - {e}")
        report_lines.append("")

    # Metrics details
    try:
        metrics = agent.tools.monitor.get_all_metrics()
        summary = metrics.get('summary', {})

        report_lines.append("### 2. Metrics Collection")
        report_lines.append(f"- **Health Score**: {summary.get('health_score', 'N/A')}/100")

        if summary.get('issues'):
            report_lines.append("- **Issues**:")
            for issue in summary['issues']:
                report_lines.append(f"  - {issue}")

        if summary.get('warnings'):
            report_lines.append("- **Warnings**:")
            for warning in summary['warnings']:
                report_lines.append(f"  - {warning}")

        report_lines.append("")
    except Exception as e:
        report_lines.append(f"### 2. Metrics Collection: FAILED - {e}")
        report_lines.append("")

    # Diagnostic details
    try:
        diag = agent.tools.diagnostic.diagnose_all()
        issues = agent.tools.diagnostic.get_critical_issues()

        report_lines.append("### 3. Diagnostic Results")
        report_lines.append(f"- **Critical Issues**: {len(issues)}")

        for issue in issues[:5]:
            report_lines.append(f"  - [{issue.get('level')}] {issue.get('type')}: {issue.get('details', '')}")

        report_lines.append("")
    except Exception as e:
        report_lines.append(f"### 3. Diagnostic Results: FAILED - {e}")
        report_lines.append("")

    # Recommendations
    try:
        report = agent.generate_report()
        recommendations = report.get('recommendations', [])

        report_lines.append("### 4. Recommendations")
        for rec in recommendations[:10]:
            report_lines.append(f"- [{rec.get('priority')}] {rec.get('category')}: {rec.get('recommendation')}")

        report_lines.append("")
    except Exception as e:
        report_lines.append(f"### 4. Recommendations: FAILED - {e}")
        report_lines.append("")

    # System info
    report_lines.append("## System Information")
    report_lines.append("")
    try:
        sys_metrics = agent.tools.monitor.get_system_metrics()
        report_lines.append(f"- **CPU Usage**: {sys_metrics['cpu']['usage_percent']}%")
        report_lines.append(f"- **Memory Usage**: {sys_metrics['memory']['usage_percent']}%")
        report_lines.append(f"- **Disk Usage**: {sys_metrics['disk']['usage_percent']}%")
    except Exception as e:
        report_lines.append(f"- Error getting system info: {e}")

    report_lines.append("")

    # MySQL info
    report_lines.append("## MySQL Information")
    report_lines.append("")
    try:
        mysql_metrics = agent.tools.monitor.get_mysql_metrics()
        report_lines.append(f"- **Connections Usage**: {mysql_metrics['connections']['connection_usage_percent']}%")
        report_lines.append(f"- **Buffer Pool Hit Rate**: {mysql_metrics['innodb']['buffer_pool_hit_rate']}%")
        report_lines.append(f"- **Queries Per Second**: {mysql_metrics['queries']['queries_per_second']}")
        report_lines.append(f"- **Threads Running**: {mysql_metrics['threads']['threads_running']}")
    except Exception as e:
        report_lines.append(f"- Error getting MySQL info: {e}")

    report_lines.append("")
    report_lines.append("---")
    report_lines.append(f"*Report generated by DBA Agent at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*")

    agent.close()

    return '\n'.join(report_lines)


if __name__ == '__main__':
    # Run unit tests
    unittest.main(verbosity=2, exit=False)

    # Generate and save report
    report = generate_test_report()
    report_path = '/Users/yoshine/claude/github/dba-agent/reports/test_report.md'

    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, 'w') as f:
        f.write(report)

    print(f"\n\nTest report saved to: {report_path}")