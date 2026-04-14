"""Anthropic LLM Provider Integration"""
import anthropic
from typing import List, Dict, Any, Optional
from ..config import LLMConfig
from ..utils.logger import setup_logger

logger = setup_logger("dba.llm.anthropic")


class AnthropicProvider:
    """Anthropic API provider for LLM-powered analysis"""

    def __init__(self, config: LLMConfig = None):
        self.config = config or LLMConfig()
        self._client = None
        self._initialize_client()

    def _initialize_client(self):
        """Initialize Anthropic client"""
        try:
            self._client = anthropic.Anthropic(
                api_key=self.config.api_key,
                base_url=self.config.base_url
            )
            logger.info(f"LLM client initialized: {self.config.model}")
        except Exception as e:
            logger.error(f"Failed to initialize LLM client: {e}")
            raise

    def chat(self, messages: List[Dict[str, str]], system: str = None) -> str:
        """Send chat messages to LLM"""
        try:
            response = self._client.messages.create(
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
                system=system or self._get_default_system_prompt(),
                messages=messages
            )

            return response.content[0].text

        except Exception as e:
            logger.error(f"Chat request failed: {e}")
            raise

    def _get_default_system_prompt(self) -> str:
        """Get default system prompt for DBA assistant"""
        return """You are an expert MySQL DBA assistant. Your role is to help database administrators:
1. Diagnose MySQL performance issues
2. Provide SQL optimization suggestions
3. Explain MySQL metrics and their implications
4. Recommend configuration changes
5. Identify potential problems from status data

When analyzing queries:
- Focus on execution efficiency
- Identify missing indexes
- Suggest query rewrites when appropriate
- Consider table structure impact

When analyzing metrics:
- Explain what each metric means
- Identify concerning values
- Suggest remediation actions
- Consider system-wide impact

Always be concise, practical, and provide actionable suggestions."""

    def analyze_with_context(self, context: Dict[str, Any], question: str) -> str:
        """Analyze data with context"""
        context_text = self._format_context(context)

        messages = [
            {
                "role": "user",
                "content": f"Context:\n{context_text}\n\nQuestion: {question}"
            }
        ]

        return self.chat(messages)

    def _format_context(self, context: Dict[str, Any]) -> str:
        """Format context data for LLM"""
        lines = []

        for key, value in context.items():
            if isinstance(value, dict):
                lines.append(f"{key}:")
                for sub_key, sub_value in value.items():
                    if isinstance(sub_value, (int, float, str)):
                        lines.append(f"  - {sub_key}: {sub_value}")
                    elif isinstance(sub_value, list) and len(sub_value) < 5:
                        lines.append(f"  - {sub_key}: {sub_value}")
            elif isinstance(value, list) and len(value) < 10:
                lines.append(f"{key}: {value}")
            else:
                lines.append(f"{key}: {str(value)[:200]}")

        return "\n".join(lines)

    def generate_tuning_suggestions(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Generate SQL tuning suggestions"""
        sql = context.get('sql', '')
        explain_result = context.get('explain_result', {})
        table_info = context.get('table_info', {})

        prompt = f"""Analyze this SQL query and provide optimization suggestions.

SQL Query:
{sql}

EXPLAIN Result:
{self._format_explain(explain_result)}

Table Information:
{self._format_table_info(table_info)}

Please provide:
1. Identified performance issues
2. Specific index recommendations (with CREATE INDEX statements)
3. Query rewrite suggestions if applicable
4. Priority ranking for each suggestion"""

        messages = [{"role": "user", "content": prompt}]

        response = self.chat(messages)

        return {
            "sql": sql[:200],
            "suggestions": response,
            "model": self.config.model
        }

    def _format_explain(self, explain: Dict[str, Any]) -> str:
        """Format EXPLAIN result"""
        if 'error' in explain:
            return f"Error: {explain['error']}"

        lines = []

        if 'explain_result' in explain:
            for row in explain['explain_result'][:5]:
                lines.append(
                    f"Table: {row.get('table', 'N/A')}, "
                    f"Type: {row.get('type', 'N/A')}, "
                    f"Key: {row.get('key', 'NULL')}, "
                    f"Rows: {row.get('rows', 'N/A')}"
                )

        if 'issues' in explain:
            lines.append("\nIssues identified:")
            for issue in explain['issues']:
                lines.append(f"  - {issue.get('description', issue)}")

        return "\n".join(lines)

    def _format_table_info(self, table_info: Dict[str, Any]) -> str:
        """Format table info"""
        lines = []

        for table, info in table_info.items():
            lines.append(f"\nTable: {table}")

            if 'indexes' in info:
                lines.append("Indexes:")
                for idx in info['indexes'][:5]:
                    lines.append(
                        f"  - {idx.get('Key_name', 'N/A')}: "
                        f"{idx.get('Column_name', 'N/A')}"
                    )

            if 'schema' in info:
                lines.append("Columns:")
                for col in info['schema'][:10]:
                    lines.append(
                        f"  - {col.get('Field', 'N/A')}: "
                        f"{col.get('Type', 'N/A')}"
                    )

        return "\n".join(lines)

    def diagnose_issue(self, diagnostic_data: Dict[str, Any]) -> str:
        """Provide diagnosis for MySQL issues"""
        prompt = f"""Analyze this MySQL diagnostic data and provide a diagnosis.

Diagnostic Data:
{self._format_context(diagnostic_data)}

Please provide:
1. Summary of current state
2. Identified problems (ranked by severity)
3. Root cause analysis
4. Immediate actions to take
5. Long-term recommendations"""

        messages = [{"role": "user", "content": prompt}]

        return self.chat(messages)

    def explain_metric(self, metric_name: str, value: Any) -> str:
        """Explain a specific MySQL metric"""
        prompt = f"""Explain this MySQL metric and its implications.

Metric: {metric_name}
Current Value: {value}

Please explain:
1. What this metric measures
2. What the current value indicates
3. Recommended actions if value is concerning"""

        messages = [{"role": "user", "content": prompt}]

        return self.chat(messages)

    def suggest_config_changes(self, current_config: Dict[str, Any], issues: List[str]) -> str:
        """Suggest configuration changes"""
        prompt = f"""Based on current MySQL configuration and identified issues, suggest configuration changes.

Current Configuration:
{self._format_context(current_config)}

Identified Issues:
{chr(10).join(f'- {issue}' for issue in issues)}

Please suggest:
1. Configuration changes with specific values
2. Expected impact of each change
3. Any risks or caveats"""

        messages = [{"role": "user", "content": prompt}]

        return self.chat(messages)

    def analyze_slow_query_log(self, slow_queries: List[Dict[str, Any]]) -> str:
        """Analyze slow query patterns"""
        queries_text = "\n".join([
            f"Query #{i+1}: Time={q.get('query_time', 'N/A')}, "
            f"Rows={q.get('rows_examined', 'N/A')}, "
            f"SQL={q.get('sql_text', '')[:100]}"
            for i, q in enumerate(slow_queries[:10])
        ])

        prompt = f"""Analyze these slow queries and provide recommendations.

Slow Queries:
{queries_text}

Please analyze:
1. Common patterns causing slowness
2. Tables most frequently involved
3. Top 5 optimization priorities"""

        messages = [{"role": "user", "content": prompt}]

        return self.chat(messages)

    def health_check_report(self, metrics: Dict[str, Any]) -> str:
        """Generate health check report"""
        prompt = f"""Based on these metrics, generate a MySQL health check report.

System Metrics:
- CPU: {metrics.get('cpu_usage', 'N/A')}%
- Memory: {metrics.get('memory_usage', 'N/A')}%
- Disk: {metrics.get('disk_usage', 'N/A')}%

MySQL Metrics:
- Connections Usage: {metrics.get('connections_usage', 'N/A')}%
- Buffer Pool Hit Rate: {metrics.get('innodb_buffer_hit_rate', 'N/A')}%
- Slow Queries: {metrics.get('slow_queries_per_min', 'N/A')} per minute
- Lock Waits: {metrics.get('innodb_lock_waits', 'N/A')}
- Threads Running: {metrics.get('threads_running', 'N/A')}

Please provide:
1. Overall health score (1-10)
2. Summary of current status
3. Top concerns
4. Recommendations"""

        messages = [{"role": "user", "content": prompt}]

        return self.chat(messages)