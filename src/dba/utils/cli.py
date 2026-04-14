"""CLI Command Line Interface"""
import click
import json
import sys
from typing import Optional
from tabulate import tabulate
from ..utils.logger import setup_logger

logger = setup_logger("dba.cli")


def format_output(data, output_format: str = 'table'):
    """Format output data"""
    if output_format == 'json':
        return json.dumps(data, indent=2, default=str)

    if isinstance(data, dict):
        if 'tables' in data:
            return tabulate(data['tables'], headers='keys', tablefmt='grid')
        elif 'metrics' in data or 'data' in data:
            # Flatten nested dict for display
            rows = []
            for key, value in data.items():
                if isinstance(value, dict):
                    for sub_key, sub_value in value.items():
                        if isinstance(sub_value, (int, float, str)):
                            rows.append([key, sub_key, sub_value])
                elif isinstance(value, list):
                    rows.append([key, 'count', len(value)])
                else:
                    rows.append([key, '', value])
            return tabulate(rows, headers=['Category', 'Metric', 'Value'], tablefmt='grid')
        else:
            rows = [[k, v] for k, v in data.items() if isinstance(v, (int, float, str))]
            return tabulate(rows, headers=['Metric', 'Value'], tablefmt='grid')

    if isinstance(data, list):
        if data and isinstance(data[0], dict):
            return tabulate(data[:20], headers='keys', tablefmt='grid')
        return '\n'.join(str(item) for item in data)

    return str(data)


@click.group()
@click.option('--host', default='127.0.0.1', help='MySQL host')
@click.option('--port', default=3306, help='MySQL port')
@click.option('--user', default='root', help='MySQL user')
@click.option('--password', default='zyy123', help='MySQL password')
@click.option('--format', '-f', default='table', help='Output format: table, json')
@click.pass_context
def cli(ctx, host, port, user, password, format):
    """DBA Agent - MySQL Database Assistant"""
    # Lazy import to avoid circular dependency
    from ..agent import DBAAgent
    from ..config import DBAConfig

    ctx.ensure_object(dict)

    config = DBAConfig(
        mysql_host=host,
        mysql_port=port,
        mysql_user=user,
        mysql_password=password
    )

    ctx.obj['agent'] = DBAAgent(config)
    ctx.obj['format'] = format


@cli.command()
@click.pass_context
def diagnose(ctx):
    """Run full diagnostic check"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    click.echo("Running MySQL diagnostic...")
    result = agent.diagnose()

    click.echo(format_output(result, output_format))


@cli.command()
@click.option('--limit', default=10, help='Number of processes to show')
@click.pass_context
def processlist(ctx, limit):
    """Show MySQL process list"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    processes = agent.tools.diagnostic.show_processlist()

    click.echo(format_output(processes[:limit], output_format))


@cli.command()
@click.pass_context
def locks(ctx):
    """Show lock information"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    locks = agent.tools.diagnostic.show_locks()
    click.echo("Current Locks:")
    click.echo(format_output(locks, output_format))


@cli.command()
@click.argument('sql')
@click.option('--suggest', is_flag=True, help='Generate optimization suggestions')
@click.pass_context
def tune(ctx, sql, suggest):
    """Analyze SQL query with EXPLAIN"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    click.echo(f"Analyzing SQL: {sql[:50]}...")

    if suggest:
        result = agent.tools.tuning.optimize_query_with_llm(sql)
    else:
        result = agent.tools.tuning.explain_query(sql)

    click.echo(format_output(result, output_format))


@cli.command()
@click.argument('table')
@click.option('--analyze', is_flag=True, help='Run ANALYZE TABLE')
@click.option('--optimize', is_flag=True, help='Run OPTIMIZE TABLE')
@click.pass_context
def table(ctx, table, analyze, optimize):
    """Show table status or optimize"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    if analyze:
        click.echo(f"Running ANALYZE TABLE {table}...")
        result = agent.tools.tuning.analyze_table(table)
        click.echo(format_output(result, output_format))
        return

    if optimize:
        click.echo(f"Running OPTIMIZE TABLE {table}...")
        result = agent.tools.tuning.optimize_table(table)
        click.echo(format_output(result, output_format))
        return

    click.echo(f"Getting status for table: {table}")
    result = agent.tools.tuning.show_table_status(table)
    click.echo(format_output(result, output_format))


@cli.command()
@click.pass_context
def analyze(ctx):
    """Run performance analysis"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    click.echo("Running performance analysis...")
    result = agent.tools.analysis.analyze_bottleneck()

    click.echo(format_output(result, output_format))


@cli.command()
@click.option('--category', default='all', help='Metrics category: all, system, mysql, innodb')
@click.pass_context
def metrics(ctx, category):
    """Show current metrics"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    click.echo("Collecting metrics...")

    if category == 'system':
        result = agent.tools.monitor.get_system_metrics()
    elif category == 'mysql':
        result = agent.tools.monitor.get_mysql_metrics()
    elif category == 'innodb':
        result = {'innodb': agent.tools.monitor.get_mysql_metrics()['innodb']}
    else:
        result = agent.tools.monitor.get_all_metrics()

    click.echo(format_output(result, output_format))


@cli.command()
@click.pass_context
def alerts(ctx):
    """Show current alerts"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    result = agent.tools.alert.get_alert_summary()
    click.echo(format_output(result, output_format))


@cli.command()
@click.argument('name')
@click.argument('value', type=float)
@click.pass_context
def set_threshold(ctx, name, value):
    """Set alert threshold"""
    agent = ctx.obj['agent']

    result = agent.tools.alert.set_threshold(name, value)
    click.echo(f"Threshold '{name}' set to {value}")
    click.echo(json.dumps(result, indent=2))


@cli.command()
@click.argument('metric')
@click.option('--hours', default=24, help='History time range in hours')
@click.pass_context
def history(ctx, metric, hours):
    """Show metric history"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    result = agent.storage.get_history(metric, hours)
    click.echo(f"History for {metric} (last {hours} hours):")
    click.echo(format_output(result, output_format))


@cli.command()
@click.argument('metric')
@click.option('--hours', default=24, help='Analysis time range in hours')
@click.pass_context
def trend(ctx, metric, hours):
    """Show metric trend analysis"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    result = agent.trend_analyzer.get_trend(metric, hours)
    click.echo(format_output(result, output_format))


@cli.command()
@click.pass_context
def health(ctx):
    """Run health check"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    click.echo("Running health check...")
    result = agent.tools.monitor.get_all_metrics()
    summary = result.get('summary', {})

    click.echo(f"\nHealth Score: {summary.get('health_score', 'N/A')}/100")

    if summary.get('issues'):
        click.echo("\nIssues:")
        for issue in summary['issues']:
            click.echo(click.style(f"  [!] {issue}", fg='red'))

    if summary.get('warnings'):
        click.echo("\nWarnings:")
        for warning in summary['warnings']:
            click.echo(click.style(f"  [?] {warning}", fg='yellow'))

    if output_format == 'json':
        click.echo(format_output(result, 'json'))


@cli.command()
@click.argument('sql')
@click.pass_context
def explain(ctx, sql):
    """Explain SQL query execution plan"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    result = agent.tools.tuning.explain_query(sql)
    click.echo(format_output(result, output_format))


@cli.command()
@click.option('--port', default=8000, help='API server port')
@click.option('--host', default='0.0.0.0', help='API server host')
@click.pass_context
def serve(ctx, port, host):
    """Start API server"""
    import uvicorn
    from ..api.server import create_app

    click.echo(f"Starting API server on {host}:{port}...")

    app = create_app(ctx.obj['agent'])
    uvicorn.run(app, host=host, port=port)


@cli.command()
@click.pass_context
def indexes(ctx):
    """Find potentially unused indexes"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    result = agent.tools.tuning.get_unused_indexes()
    click.echo("Potentially unused indexes:")
    click.echo(format_output(result, output_format))


@cli.command()
@click.argument('table')
@click.pass_context
def fragmentation(ctx, table):
    """Check table fragmentation"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    result = agent.tools.tuning.check_table_fragmentation(table)
    click.echo(format_output(result, output_format))


@cli.command()
@click.option('--limit', default=20, help='Number of slow queries to show')
@click.pass_context
def slowqueries(ctx, limit):
    """Show recent slow queries"""
    agent = ctx.obj['agent']
    output_format = ctx.obj['format']

    result = agent.tools.tuning.capture_slow_queries(limit)
    click.echo(f"Recent slow queries (limit={limit}):")
    click.echo(format_output(result, output_format))


def main():
    """Main entry point"""
    cli(obj={})


if __name__ == '__main__':
    main()