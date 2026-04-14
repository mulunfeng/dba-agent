"""DBA Agent Configuration"""
from dataclasses import dataclass, field
from typing import Dict, Any


@dataclass
class MySQLConfig:
    """MySQL Connection Configuration"""
    host: str = "127.0.0.1"
    port: int = 3306
    user: str = "root"
    password: str = "zyy123"
    database: str = "mysql"
    charset: str = "utf8mb4"
    pool_size: int = 5
    pool_recycle: int = 3600  # Recycle connections after 1 hour
    connect_timeout: int = 10


@dataclass
class LLMConfig:
    """LLM (Anthropic API) Configuration"""
    api_key: str = "sk-sp-5c31946cddb3413d86f2a7b52866ea23"
    base_url: str = "https://coding.dashscope.aliyuncs.com/apps/anthropic"
    model: str = "glm-5"
    max_tokens: int = 4096
    temperature: float = 0.7


@dataclass
class AlertConfig:
    """Alert Threshold Configuration"""
    thresholds: Dict[str, float] = field(default_factory=lambda: {
        "cpu_usage": 80.0,          # CPU usage percentage
        "memory_usage": 85.0,       # Memory usage percentage
        "disk_usage": 90.0,         # Disk usage percentage
        "slow_query_count": 10.0,   # Slow queries per minute
        "connections_usage": 80.0,  # Connections % of max_connections
        "lock_wait_time": 5.0,      # Lock wait time in seconds
        "replication_lag": 60.0,    # Replication lag in seconds
        "innodb_buffer_hit_rate": 95.0,  # Buffer pool hit rate (alert if below)
    })


@dataclass
class StorageConfig:
    """Storage Configuration for Metrics History"""
    db_path: str = "./data/metrics.db"
    retention_hours: int = 168  # 7 days
    collect_interval: int = 60  # Collect metrics every 60 seconds


@dataclass
class DBAConfig:
    """Complete DBA Agent Configuration"""
    mysql: MySQLConfig = field(default_factory=MySQLConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    alert: AlertConfig = field(default_factory=AlertConfig)
    storage: StorageConfig = field(default_factory=StorageConfig)