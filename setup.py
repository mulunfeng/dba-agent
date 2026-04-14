from setuptools import setup, find_packages

setup(
    name="dba-agent",
    version="0.1.0",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    install_requires=[
        "pymysql>=1.0.0",
        "DBUtils>=3.0.0",
        "psutil>=5.9.0",
        "anthropic>=0.18.0",
        "tabulate>=0.9.0",
        "fastapi>=0.100.0",
        "uvicorn>=0.23.0",
        "click>=8.1.0",
    ],
    entry_points={
        "console_scripts": [
            "dba=dba.cli:main",
        ],
    },
    description="DBA Assistant Agent for MySQL Management",
    author="DBA Team",
    python_requires=">=3.8",
)