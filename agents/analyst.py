"""
Analyst Agent - NL2SQL Agent
Converts natural language queries to SQL and executes against the loan database.
Uses Google Gemini for query understanding and SQL generation.
"""

import os
import re
import pandas as pd
from typing import Optional
from sqlalchemy import text

from database.models import get_session, engine

# Try to import Google Generative AI
try:
    import google.generativeai as genai
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False


class AnalystAgent:
    """
    Analyst Agent that converts natural language to SQL queries.
    
    This agent:
    1. Receives natural language queries about loan data
    2. Uses Google Gemini to convert to SQL
    3. Executes the SQL against the SQLite database
    4. Returns structured data as a Pandas DataFrame
    """
    
    # Database schema for context
    SCHEMA_CONTEXT = """
    Table: loan_assets
    Columns:
    - loan_id (STRING, PRIMARY KEY): Unique loan identifier (format: LN-YYYY-NNNNN)
    - principal (FLOAT): Original loan amount in USD
    - interest_rate (FLOAT): Annual interest rate as decimal (e.g., 0.08 for 8%)
    - payment_status (STRING): One of 'current', 'late_30', 'late_60', 'late_90', 'default', 'paid_off'
    - dscr (FLOAT): Debt Service Coverage Ratio (values typically 0.7 to 2.5)
    - missed_payments (INTEGER): Number of consecutive missed payments (0-6+)
    - origination_date (DATETIME): When the loan was originated
    - borrower_name (STRING): Anonymized borrower name
    - loan_type (STRING): One of 'commercial', 'residential', 'auto', 'equipment', 'working_capital'
    - collateral_value (FLOAT): Value of collateral in USD
    - created_at (DATETIME): Record creation timestamp
    - updated_at (DATETIME): Record update timestamp
    
    Risk Definitions:
    - High Risk: DSCR < 1.2
    - Critical Risk: missed_payments >= 3
    - High Interest: interest_rate > 0.10 (10%)
    - Default Status: payment_status = 'default'
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the Analyst Agent.
        
        Args:
            api_key: Google API key. If not provided, reads from GOOGLE_API_KEY env var.
        """
        self.api_key = api_key or os.getenv("GOOGLE_API_KEY")
        self.model = None
        
        if GENAI_AVAILABLE and self.api_key:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel('gemini-2.5-flash')
        
    def _generate_sql(self, natural_query: str) -> str:
        """
        Convert natural language query to SQL using Gemini.
        
        Args:
            natural_query: The user's natural language query
            
        Returns:
            SQL query string
        """
        if not self.model:
            # Fallback: Use simple keyword matching for demo/simulation
            return self._fallback_sql_generation(natural_query)
        
        prompt = f"""You are a SQL expert. Convert the following natural language query to a SQLite SELECT query.

{self.SCHEMA_CONTEXT}

Natural Language Query: {natural_query}

Rules:
1. Return ONLY the SQL query, no explanations
2. Use SQLite syntax
3. Always include loan_id in SELECT
4. Limit results to 100 rows maximum
5. Do not use any DDL commands (CREATE, DROP, ALTER, etc.)
6. Only use SELECT statements

SQL Query:"""

        try:
            response = self.model.generate_content(prompt)
            sql = response.text.strip()
            
            # Clean up the response - remove markdown code blocks if present
            sql = re.sub(r'^```sql\s*', '', sql)
            sql = re.sub(r'^```\s*', '', sql)
            sql = re.sub(r'\s*```$', '', sql)
            sql = sql.strip()
            
            return sql
        except Exception as e:
            print(f"⚠️ Gemini API error: {e}")
            return self._fallback_sql_generation(natural_query)
    
    def _fallback_sql_generation(self, query: str) -> str:
        """
        Fallback SQL generation using keyword matching.
        Used when Gemini API is not available.
        """
        query_lower = query.lower()
        
        # Default query
        base_sql = "SELECT * FROM loan_assets"
        conditions = []
        
        # High interest loans
        if "high interest" in query_lower or "high-interest" in query_lower:
            conditions.append("interest_rate > 0.10")
        
        # Low interest loans
        if "low interest" in query_lower:
            conditions.append("interest_rate < 0.06")
            
        # Defaults
        if "default" in query_lower:
            conditions.append("payment_status = 'default'")
            
        # Late payments
        if "late" in query_lower:
            conditions.append("payment_status IN ('late_30', 'late_60', 'late_90')")
            
        # High risk (DSCR)
        if "high risk" in query_lower or "risky" in query_lower:
            conditions.append("dscr < 1.2")
            
        # Critical risk (missed payments)
        if "critical" in query_lower or "missed payment" in query_lower:
            conditions.append("missed_payments >= 3")
            
        # Large loans
        if "large" in query_lower or "big" in query_lower:
            conditions.append("principal > 1000000")
            
        # Small loans
        if "small" in query_lower:
            conditions.append("principal < 100000")
            
        # Specific loan types
        for loan_type in ["commercial", "residential", "auto", "equipment", "working_capital"]:
            if loan_type in query_lower:
                conditions.append(f"loan_type = '{loan_type}'")
        
        # Build final query
        if conditions:
            base_sql += " WHERE " + " AND ".join(conditions)
        
        base_sql += " LIMIT 100"
        
        return base_sql
    
    def _validate_sql(self, sql: str) -> bool:
        """
        Validate that the SQL query is safe to execute.
        
        Args:
            sql: SQL query to validate
            
        Returns:
            True if safe, False otherwise
        """
        sql_upper = sql.upper().strip()
        
        # Must be a SELECT query
        if not sql_upper.startswith("SELECT"):
            return False
        
        # Disallow dangerous operations
        dangerous_keywords = [
            "DROP", "DELETE", "UPDATE", "INSERT", "ALTER", 
            "CREATE", "TRUNCATE", "EXEC", "EXECUTE", "GRANT",
            "REVOKE", "--", "/*", "*/"
        ]
        
        for keyword in dangerous_keywords:
            if keyword in sql_upper:
                return False
        
        return True
    
    def analyze(self, query: str) -> dict:
        """
        Analyze the loan database based on natural language query.
        
        Args:
            query: Natural language query
            
        Returns:
            Dictionary with 'success', 'sql', 'data' (DataFrame), and 'error' keys
        """
        result = {
            "success": False,
            "sql": None,
            "data": None,
            "row_count": 0,
            "error": None,
            "query": query
        }
        
        try:
            # Generate SQL from natural language
            sql = self._generate_sql(query)
            result["sql"] = sql
            
            # Validate SQL
            if not self._validate_sql(sql):
                result["error"] = "Generated SQL query is invalid or unsafe"
                return result
            
            # Execute query
            session = get_session()
            try:
                df = pd.read_sql(text(sql), session.bind)
                result["success"] = True
                result["data"] = df
                result["row_count"] = len(df)
            finally:
                session.close()
                
        except Exception as e:
            result["error"] = str(e)
        
        return result
    
    def get_all_loans(self) -> pd.DataFrame:
        """Get all loans from the database."""
        session = get_session()
        try:
            df = pd.read_sql("SELECT * FROM loan_assets", session.bind)
            return df
        finally:
            session.close()
    
    def get_high_risk_loans(self) -> pd.DataFrame:
        """Get loans with DSCR < 1.2."""
        session = get_session()
        try:
            df = pd.read_sql(
                "SELECT * FROM loan_assets WHERE dscr < 1.2", 
                session.bind
            )
            return df
        finally:
            session.close()
    
    def get_critical_risk_loans(self) -> pd.DataFrame:
        """Get loans with 3+ missed payments."""
        session = get_session()
        try:
            df = pd.read_sql(
                "SELECT * FROM loan_assets WHERE missed_payments >= 3",
                session.bind
            )
            return df
        finally:
            session.close()


if __name__ == "__main__":
    # Test the analyst agent
    from dotenv import load_dotenv
    load_dotenv()
    
    agent = AnalystAgent()
    
    # Test natural language query
    result = agent.analyze("Find all high-interest loans with defaults")
    
    if result["success"]:
        print(f"SQL: {result['sql']}")
        print(f"Found {result['row_count']} loans")
        print(result["data"].head())
    else:
        print(f"Error: {result['error']}")
