"""
LangGraph Workflow - Multi-Agent Orchestration
Defines the state graph and transitions between Analyst, Auditor, and On-Chain agents.
"""

import os
from typing import TypedDict, Annotated, Optional, List
from datetime import datetime
import operator

# LangGraph imports
try:
    from langgraph.graph import StateGraph, END
    LANGGRAPH_AVAILABLE = True
except ImportError:
    LANGGRAPH_AVAILABLE = False
    print("⚠️ LangGraph not installed. Using fallback workflow.")

from agents.analyst import AnalystAgent
from agents.auditor import AuditorAgent
from agents.onchain import OnChainAgent


class AuditState(TypedDict):
    """
    State schema for the audit workflow.
    
    Attributes:
        query: Original natural language query from user
        sql: Generated SQL query
        loan_data: Raw loan data as dict (from DataFrame)
        row_count: Number of loans found
        audit_result: Risk analysis result from Auditor
        onchain_result: Blockchain transaction result
        error: Error message if any step fails
        current_step: Current step in the workflow
        messages: Accumulated messages for debugging
    """
    query: str
    sql: Optional[str]
    loan_data: Optional[List[dict]]
    row_count: int
    audit_result: Optional[dict]
    onchain_result: Optional[dict]
    error: Optional[str]
    current_step: str
    messages: Annotated[List[str], operator.add]


class AuditWorkflow:
    """
    Multi-agent workflow orchestrator using LangGraph.
    
    Flow:
    1. User Query → Analyst Agent (NL2SQL)
    2. Analyst output → Auditor Agent (Risk Analysis)
    3. If Critical Risk → On-Chain Agent (Blockchain Logging)
    4. Return final audit report
    """
    
    def __init__(self):
        """Initialize all agents and build the workflow graph."""
        self.analyst = AnalystAgent()
        self.auditor = AuditorAgent()
        self.onchain = OnChainAgent()
        
        if LANGGRAPH_AVAILABLE:
            self.graph = self._build_graph()
            self.app = self.graph.compile()
        else:
            self.app = None
    
    def _build_graph(self):
        """Build the LangGraph state graph."""
        graph = StateGraph(AuditState)
        
        # Add nodes
        graph.add_node("analyst", self._analyst_node)
        graph.add_node("auditor", self._auditor_node)
        graph.add_node("onchain", self._onchain_node)
        
        # Set entry point
        graph.set_entry_point("analyst")
        
        # Add edges with conditional routing
        graph.add_conditional_edges(
            "analyst",
            self._should_audit,
            {
                "audit": "auditor",
                "end": END
            }
        )
        
        graph.add_conditional_edges(
            "auditor",
            self._should_log_onchain,
            {
                "log": "onchain",
                "end": END
            }
        )
        
        graph.add_edge("onchain", END)
        
        return graph
    
    def _analyst_node(self, state: AuditState) -> dict:
        """
        Analyst node: Convert NL to SQL and fetch data.
        """
        messages = [f"[{datetime.utcnow().isoformat()}] Analyst: Processing query: {state['query']}"]
        
        result = self.analyst.analyze(state["query"])
        
        if result["success"]:
            # Convert DataFrame to list of dicts for state
            loan_data = result["data"].to_dict(orient="records")
            messages.append(f"[{datetime.utcnow().isoformat()}] Analyst: Found {result['row_count']} loans")
            
            return {
                "sql": result["sql"],
                "loan_data": loan_data,
                "row_count": result["row_count"],
                "current_step": "analyst_complete",
                "messages": messages
            }
        else:
            messages.append(f"[{datetime.utcnow().isoformat()}] Analyst: Error - {result['error']}")
            return {
                "sql": result.get("sql"),
                "error": result["error"],
                "current_step": "analyst_error",
                "messages": messages
            }
    
    def _auditor_node(self, state: AuditState) -> dict:
        """
        Auditor node: Analyze loan data for risk.
        """
        import pandas as pd
        
        messages = [f"[{datetime.utcnow().isoformat()}] Auditor: Analyzing {state['row_count']} loans"]
        
        # Convert back to DataFrame
        df = pd.DataFrame(state["loan_data"])
        
        audit_result = self.auditor.audit(df)
        
        if audit_result["success"]:
            messages.append(
                f"[{datetime.utcnow().isoformat()}] Auditor: "
                f"Found {audit_result['critical_count']} critical, "
                f"{audit_result['high_risk_count']} high risk loans"
            )
            
            return {
                "audit_result": audit_result,
                "current_step": "auditor_complete",
                "messages": messages
            }
        else:
            messages.append(f"[{datetime.utcnow().isoformat()}] Auditor: Error - {audit_result.get('error')}")
            return {
                "error": audit_result.get("error"),
                "current_step": "auditor_error",
                "messages": messages
            }
    
    def _onchain_node(self, state: AuditState) -> dict:
        """
        On-Chain node: Log critical findings to blockchain.
        """
        messages = [f"[{datetime.utcnow().isoformat()}] OnChain: Logging audit to blockchain"]
        
        onchain_result = self.onchain.log_audit(state["audit_result"])
        
        if onchain_result["success"]:
            messages.append(
                f"[{datetime.utcnow().isoformat()}] OnChain: "
                f"{'Simulated' if onchain_result['simulation'] else 'Logged'} - "
                f"Hash: {onchain_result['audit_hash']}"
            )
        else:
            messages.append(
                f"[{datetime.utcnow().isoformat()}] OnChain: Error - {onchain_result.get('error')}"
            )
        
        return {
            "onchain_result": onchain_result,
            "current_step": "onchain_complete",
            "messages": messages
        }
    
    def _should_audit(self, state: AuditState) -> str:
        """Determine if we should proceed to auditor."""
        if state.get("error"):
            return "end"
        if state.get("row_count", 0) > 0:
            return "audit"
        return "end"
    
    def _should_log_onchain(self, state: AuditState) -> str:
        """Determine if we should log to blockchain."""
        if state.get("error"):
            return "end"
        audit_result = state.get("audit_result", {})
        if audit_result.get("requires_onchain_logging", False):
            return "log"
        return "end"
    
    def run(self, query: str) -> dict:
        """
        Run the audit workflow.
        
        Args:
            query: Natural language query
            
        Returns:
            Final state with all results
        """
        initial_state: AuditState = {
            "query": query,
            "sql": None,
            "loan_data": None,
            "row_count": 0,
            "audit_result": None,
            "onchain_result": None,
            "error": None,
            "current_step": "start",
            "messages": [f"[{datetime.utcnow().isoformat()}] Workflow: Starting audit for query: {query}"]
        }
        
        if self.app:
            # Use LangGraph
            result = self.app.invoke(initial_state)
            return result
        else:
            # Fallback: manual sequential execution
            return self._fallback_run(initial_state)
    
    def _fallback_run(self, state: AuditState) -> dict:
        """Fallback workflow execution without LangGraph."""
        # Step 1: Analyst
        analyst_update = self._analyst_node(state)
        state.update(analyst_update)
        state["messages"].extend(analyst_update.get("messages", []))
        
        if self._should_audit(state) != "audit":
            return state
        
        # Step 2: Auditor
        auditor_update = self._auditor_node(state)
        state.update(auditor_update)
        state["messages"].extend(auditor_update.get("messages", []))
        
        if self._should_log_onchain(state) != "log":
            return state
        
        # Step 3: On-Chain
        onchain_update = self._onchain_node(state)
        state.update(onchain_update)
        state["messages"].extend(onchain_update.get("messages", []))
        
        return state


# Global workflow instance
_workflow_instance = None


def create_audit_workflow() -> AuditWorkflow:
    """Create or return the global workflow instance."""
    global _workflow_instance
    if _workflow_instance is None:
        _workflow_instance = AuditWorkflow()
    return _workflow_instance


def run_audit(query: str) -> dict:
    """
    Convenience function to run an audit.
    
    Args:
        query: Natural language query
        
    Returns:
        Audit results dictionary
    """
    workflow = create_audit_workflow()
    return workflow.run(query)


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    
    # Initialize database with mock data
    from database.mock_data import generate_mock_data
    generate_mock_data()
    
    # Run test audit
    result = run_audit("Find all high-interest loans with defaults")
    
    print("\n" + "=" * 60)
    print("WORKFLOW MESSAGES:")
    print("=" * 60)
    for msg in result.get("messages", []):
        print(msg)
    
    print("\n" + "=" * 60)
    print("AUDIT SUMMARY:")
    print("=" * 60)
    if result.get("audit_result"):
        print(result["audit_result"].get("summary_text", "No summary"))
    
    print("\n" + "=" * 60)
    print("ON-CHAIN RESULT:")
    print("=" * 60)
    if result.get("onchain_result"):
        print(f"Success: {result['onchain_result'].get('success')}")
        print(f"Audit Hash: {result['onchain_result'].get('audit_hash')}")
        print(f"Simulation: {result['onchain_result'].get('simulation')}")
