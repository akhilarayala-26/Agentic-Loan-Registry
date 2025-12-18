"""
FastAPI Entry Point - Autonomous On-Chain Audit Agent API
Allows users to trigger audits via natural language prompts.
"""

import os
from datetime import datetime
from typing import Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# Initialize database on startup
from database.models import init_db
from database.mock_data import generate_mock_data
from agents.workflow import run_audit, create_audit_workflow


# Pydantic Models
class AuditRequest(BaseModel):
    """Request model for triggering an audit."""
    query: str = Field(
        ...,
        description="Natural language query describing what to audit",
        examples=["Audit all high-interest loans for defaults", "Find critical risk loans with DSCR < 1.0"]
    )
    

class AuditResponse(BaseModel):
    """Response model for audit results."""
    success: bool
    query: str
    sql_generated: Optional[str] = None
    loans_analyzed: int = 0
    risk_summary: Optional[dict] = None
    critical_count: int = 0
    high_risk_count: int = 0
    total_at_risk: float = 0.0
    audit_summary: Optional[str] = None
    blockchain_result: Optional[dict] = None
    error: Optional[str] = None
    timestamp: str


class HealthResponse(BaseModel):
    """Health check response model."""
    status: str
    version: str
    database_ready: bool
    blockchain_connected: bool
    simulation_mode: bool
    timestamp: str


class InitResponse(BaseModel):
    """Database initialization response."""
    success: bool
    message: str
    loan_count: int


# Lifespan context manager for startup/shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle startup and shutdown events."""
    # Startup
    print("🚀 Starting Autonomous On-Chain Audit Agent...")
    init_db()
    
    # Check if database has data
    from database.models import get_session, LoanAsset
    session = get_session()
    try:
        count = session.query(LoanAsset).count()
        if count == 0:
            print("📊 No data found. Generating mock data...")
            generate_mock_data()
        else:
            print(f"📊 Database contains {count} loan records")
    finally:
        session.close()
    
    # Initialize workflow
    workflow = create_audit_workflow()
    print(f"🔗 Blockchain simulation mode: {workflow.onchain.simulation_mode}")
    print("✅ Audit Agent ready!")
    
    yield
    
    # Shutdown
    print("👋 Shutting down Audit Agent...")


# Create FastAPI app
app = FastAPI(
    title="Autonomous On-Chain Audit Agent",
    description="""
    A multi-agent system for automated financial auditing with blockchain proof-of-work.
    
    ## Features
    - **Natural Language Queries**: Ask audit questions in plain English
    - **Automated Risk Analysis**: Detects DSCR issues, missed payments, defaults
    - **Blockchain Logging**: Critical findings are hashed and logged on Avalanche Fuji
    
    ## Agents
    1. **Analyst Agent**: Converts natural language to SQL queries
    2. **Auditor Agent**: Analyzes loan data for risk flags
    3. **On-Chain Agent**: Logs audit results to blockchain
    """,
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["General"])
async def root():
    """Root endpoint with API information."""
    return {
        "name": "Autonomous On-Chain Audit Agent",
        "version": "1.0.0",
        "description": "Multi-agent financial auditing with blockchain proof-of-work",
        "endpoints": {
            "POST /audit": "Trigger an audit with natural language query",
            "GET /audits/example": "Get example audit queries",
            "POST /init": "Initialize database with mock data",
            "GET /health": "Health check"
        }
    }


@app.get("/health", response_model=HealthResponse, tags=["General"])
async def health_check():
    """Health check endpoint."""
    from database.models import get_session
    
    # Check database
    db_ready = False
    try:
        session = get_session()
        session.execute("SELECT 1")
        db_ready = True
        session.close()
    except:
        pass
    
    # Check blockchain
    workflow = create_audit_workflow()
    
    return HealthResponse(
        status="healthy" if db_ready else "degraded",
        version="1.0.0",
        database_ready=db_ready,
        blockchain_connected=workflow.onchain.is_connected(),
        simulation_mode=workflow.onchain.simulation_mode,
        timestamp=datetime.utcnow().isoformat()
    )


@app.post("/audit", response_model=AuditResponse, tags=["Audit"])
async def trigger_audit(request: AuditRequest):
    """
    Trigger an audit using natural language.
    
    Examples:
    - "Audit all high-interest loans for defaults"
    - "Find loans with DSCR below 1.0"
    - "Show me critical risk loans with 3+ missed payments"
    - "Analyze commercial loans with late payments"
    """
    try:
        # Run the multi-agent workflow
        result = run_audit(request.query)
        
        # Extract results
        audit_result = result.get("audit_result", {})
        onchain_result = result.get("onchain_result")
        
        # Build response
        response = AuditResponse(
            success=result.get("error") is None,
            query=request.query,
            sql_generated=result.get("sql"),
            loans_analyzed=result.get("row_count", 0),
            risk_summary=audit_result.get("risk_summary") if audit_result else None,
            critical_count=audit_result.get("critical_count", 0) if audit_result else 0,
            high_risk_count=audit_result.get("high_risk_count", 0) if audit_result else 0,
            total_at_risk=audit_result.get("total_principal_at_risk", 0) if audit_result else 0,
            audit_summary=audit_result.get("summary_text") if audit_result else None,
            blockchain_result=onchain_result,
            error=result.get("error"),
            timestamp=datetime.utcnow().isoformat()
        )
        
        return response
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/audits/example", tags=["Audit"])
async def get_example_queries():
    """Get example audit queries to try."""
    return {
        "examples": [
            {
                "query": "Audit all high-interest loans for defaults",
                "description": "Find loans with interest rates > 10% that are in default"
            },
            {
                "query": "Find all critical risk loans",
                "description": "Find loans with 3+ missed payments"
            },
            {
                "query": "Show me loans with DSCR below 1.2",
                "description": "Find high-risk loans with inadequate debt coverage"
            },
            {
                "query": "Analyze commercial loans with late payments",
                "description": "Find commercial loans that are 30+ days late"
            },
            {
                "query": "Find large loans in default",
                "description": "Find loans > $1M that are in default status"
            }
        ]
    }


@app.post("/init", response_model=InitResponse, tags=["Admin"])
async def initialize_database(clear_existing: bool = True):
    """
    Initialize the database with mock loan data.
    
    Args:
        clear_existing: If True, clears existing data before generating new records
    """
    try:
        loans = generate_mock_data(num_records=100, clear_existing=clear_existing)
        return InitResponse(
            success=True,
            message="Database initialized successfully",
            loan_count=len(loans)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/loans", tags=["Data"])
async def get_loans(
    limit: int = 10,
    risk_filter: Optional[str] = None
):
    """
    Get loans from the database.
    
    Args:
        limit: Maximum number of loans to return
        risk_filter: Filter by risk level ('critical', 'high', 'all')
    """
    from database.models import get_session
    import pandas as pd
    
    session = get_session()
    try:
        if risk_filter == "critical":
            query = "SELECT * FROM loan_assets WHERE missed_payments >= 3 LIMIT ?"
        elif risk_filter == "high":
            query = "SELECT * FROM loan_assets WHERE dscr < 1.2 LIMIT ?"
        else:
            query = "SELECT * FROM loan_assets LIMIT ?"
        
        df = pd.read_sql(query, session.bind, params=(limit,))
        return {
            "count": len(df),
            "loans": df.to_dict(orient="records")
        }
    finally:
        session.close()


@app.get("/stats", tags=["Data"])
async def get_statistics():
    """Get loan portfolio statistics."""
    from database.models import get_session
    import pandas as pd
    
    session = get_session()
    try:
        df = pd.read_sql("SELECT * FROM loan_assets", session.bind)
        
        if df.empty:
            return {"error": "No data in database"}
        
        return {
            "total_loans": len(df),
            "total_principal": float(df["principal"].sum()),
            "avg_principal": float(df["principal"].mean()),
            "avg_dscr": float(df["dscr"].mean()),
            "avg_interest_rate": float(df["interest_rate"].mean()),
            "status_breakdown": df["payment_status"].value_counts().to_dict(),
            "type_breakdown": df["loan_type"].value_counts().to_dict(),
            "risk_metrics": {
                "critical_risk_count": int((df["missed_payments"] >= 3).sum()),
                "high_risk_count": int((df["dscr"] < 1.2).sum()),
                "default_count": int((df["payment_status"] == "default").sum())
            }
        }
    finally:
        session.close()


# Run with: uvicorn app:app --reload
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
