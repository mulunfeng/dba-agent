# DBA Agent

A comprehensive DBA assistant agent for MySQL database management.

## Features

- **Problem Diagnosis**: Process list, lock detection, deadlock analysis, slow query log
- **SQL Tuning**: EXPLAIN analysis, index suggestions, automatic ANALYZE/OPTIMIZE, LLM-powered suggestions
- **Performance Analysis**: IO wait, lock wait, memory usage, thread activity analysis
- **System Monitoring**: CPU, memory, IO, disk metrics with detailed MySQL status variables
- **Alert Management**: Configurable threshold alerts for critical metrics
- **Data Persistence**: SQLite storage for historical metrics and trend analysis
- **CLI + API**: Command-line interface and REST API for integration

## Installation

```bash
pip install dba-agent
```

## Quick Start

### CLI Usage

```bash
# Diagnose problems
dba diagnose

# SQL tuning
dba tune "SELECT * FROM users WHERE id = 1"

# Show metrics
dba metrics

# Show alerts
dba alerts

# Start API server
dba serve
```

### API Usage

```bash
# Start API server
dba serve --port 8000

# Call API endpoints
curl http://localhost:8000/api/diagnose
curl -X POST http://localhost:8000/api/tune -d '{"sql": "SELECT * FROM users"}'
curl http://localhost:8000/api/metrics
```

## Configuration

MySQL connection and LLM configuration in `src/dba/config.py`:

```python
MySQLConfig:
    host: "127.0.0.1"
    port: 3306
    user: "root"
    password: "zyy123"

LLMConfig:
    api_key: "sk-sp-xxx"
    base_url: "https://coding.dashscope.aliyuncs.com/apps/anthropic"
    model: "glm-5"
```

## Architecture

```
src/dba/
├── agent.py          # Main DBAAgent class
├── config.py         # Configuration
├── connection.py     # MySQL connection pool
├── tools/
│   ├── diagnostic.py # Diagnosis tools
│   ├── tuning.py     # SQL tuning tools
│   ├── analysis.py   # Performance analysis
│   ├── monitor.py    # Monitoring tools
│   └── alert.py      # Alert management
├── storage/
│   ├── history.py    # Metrics persistence
│   └── trend.py      # Trend analysis
├── llm/
│   └── anthropic.py  # LLM integration
├── api/
│   ├── server.py     # FastAPI server
│   └── routes.py     # API routes
└── utils/
    ├── cli.py        # CLI interface
    ├── logger.py     # Logging
    └── formatter.py  # Output formatting
```