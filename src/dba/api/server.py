"""FastAPI Server for DBA Agent"""
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional, Dict, Any
from pydantic import BaseModel
import sys

# Add src to path for imports
sys.path.insert(0, '/Users/yoshine/claude/github/dba-agent/src')


class TuneRequest(BaseModel):
    """SQL tune request"""
    sql: str
    suggest: bool = False


class ThresholdRequest(BaseModel):
    """Threshold setting request"""
    name: str
    value: float


class HistoryRequest(BaseModel):
    """History query request"""
    metric: str
    hours: int = 24


def create_app(agent) -> FastAPI:
    """Create FastAPI application"""
    app = FastAPI(
        title="DBA Agent API",
        description="MySQL Database Assistant API",
        version="0.1.0"
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Store agent in app state
    app.state.agent = agent

    @app.get("/api/health")
    async def health_check():
        """API health check"""
        return {"status": "ok", "service": "dba-agent"}

    @app.get("/api/diagnose")
    async def diagnose():
        """Run full diagnostic"""
        try:
            result = agent.diagnose()
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/processlist")
    async def processlist(limit: int = Query(default=20, ge=1, le=100)):
        """Show MySQL process list"""
        try:
            result = agent.tools.diagnostic.show_processlist()
            return {"processes": result[:limit], "total": len(result)}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/locks")
    async def locks():
        """Show lock information"""
        try:
            result = agent.tools.diagnostic.show_locks()
            return {"locks": result}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/tune")
    async def tune(request: TuneRequest):
        """Analyze SQL query"""
        try:
            if request.suggest:
                result = agent.tools.tuning.optimize_query_with_llm(request.sql)
            else:
                result = agent.tools.tuning.explain_query(request.sql)
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/tune/slowqueries")
    async def slowqueries(limit: int = Query(default=20, ge=1, le=100)):
        """Show slow queries"""
        try:
            result = agent.tools.tuning.capture_slow_queries(limit)
            return {"slow_queries": result}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/tune/batch")
    async def batch_tune(limit: int = Query(default=10, ge=1, le=50)):
        """Batch tune slow queries"""
        try:
            result = agent.tools.tuning.batch_tune_slow_queries(limit)
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/table/{table_name}")
    async def table_status(table_name: str):
        """Show table status"""
        try:
            result = agent.tools.tuning.show_table_status(table_name)
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/table/{table_name}/analyze")
    async def analyze_table(table_name: str):
        """Run ANALYZE TABLE"""
        try:
            result = agent.tools.tuning.analyze_table(table_name)
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/table/{table_name}/optimize")
    async def optimize_table(table_name: str):
        """Run OPTIMIZE TABLE"""
        try:
            result = agent.tools.tuning.optimize_table(table_name)
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/analyze")
    async def analyze():
        """Run performance analysis"""
        try:
            result = agent.tools.analysis.analyze_bottleneck()
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/analyze/io")
    async def analyze_io():
        """Analyze IO wait"""
        try:
            result = agent.tools.analysis.analyze_io_wait()
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/analyze/locks")
    async def analyze_locks():
        """Analyze lock waits"""
        try:
            result = agent.tools.analysis.analyze_lock_wait()
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/analyze/blocking")
    async def blocking_sessions():
        """Get blocking sessions"""
        try:
            result = agent.tools.analysis.get_blocking_sessions()
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/metrics")
    async def metrics(category: str = Query(default='all')):
        """Get current metrics"""
        try:
            if category == 'system':
                result = agent.tools.monitor.get_system_metrics()
            elif category == 'mysql':
                result = agent.tools.monitor.get_mysql_metrics()
            elif category == 'perf_schema':
                result = agent.tools.monitor.get_performance_schema_metrics()
            else:
                result = agent.tools.monitor.get_all_metrics()
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/metrics/summary")
    async def metrics_summary():
        """Get metrics summary"""
        try:
            result = agent.tools.monitor.get_all_metrics()
            return {"summary": result.get('summary', {})}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/metrics/history")
    async def metrics_history(
        metric: str = Query(default='system.cpu.usage_percent'),
        hours: int = Query(default=24, ge=1, le=168)
    ):
        """Get metric history"""
        try:
            result = agent.storage.get_history(metric, hours)
            return {"metric": metric, "history": result}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/alerts")
    async def alerts(status: str = Query(default='active')):
        """Get alerts"""
        try:
            result = agent.tools.alert.get_alerts(status)
            return {"alerts": result}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/alerts/summary")
    async def alerts_summary():
        """Get alert summary"""
        try:
            result = agent.tools.alert.get_alert_summary()
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/alerts/thresholds")
    async def get_thresholds():
        """Get all thresholds"""
        try:
            result = agent.tools.alert.get_thresholds()
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/alerts/threshold")
    async def set_threshold(request: ThresholdRequest):
        """Set threshold"""
        try:
            result = agent.tools.alert.set_threshold(request.name, request.value)
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/alerts/check")
    async def check_alerts():
        """Run alert check"""
        try:
            result = agent.tools.alert.check_thresholds()
            return {"new_alerts": result}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/alerts/{alert_id}/clear")
    async def clear_alert(alert_id: int):
        """Clear alert"""
        try:
            success = agent.tools.alert.clear_alert(alert_id)
            return {"success": success, "alert_id": alert_id}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/trend")
    async def trend(
        metric: str = Query(default='system.cpu.usage_percent'),
        hours: int = Query(default=24, ge=1, le=168)
    ):
        """Get metric trend"""
        try:
            result = agent.trend_analyzer.get_trend(metric, hours)
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/trend/health")
    async def health_trend(hours: int = Query(default=24)):
        """Get system health trend"""
        try:
            result = agent.trend_analyzer.get_system_health_trend(hours)
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/replication")
    async def replication():
        """Get replication status"""
        try:
            result = agent.tools.diagnostic.show_replication_status()
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/indexes/unused")
    async def unused_indexes():
        """Find unused indexes"""
        try:
            result = agent.tools.tuning.get_unused_indexes()
            return {"indexes": result}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/table/{table_name}/fragmentation")
    async def table_fragmentation(table_name: str):
        """Check table fragmentation"""
        try:
            result = agent.tools.tuning.check_table_fragmentation(table_name)
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/variables")
    async def variables():
        """Get MySQL variables"""
        try:
            result = agent.tools.monitor.get_mysql_variables()
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/connection/test")
    async def test_connection():
        """Test MySQL connection"""
        try:
            result = agent.conn.test_connection()
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    return app