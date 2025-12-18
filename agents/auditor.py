"""
Auditor Agent - Risk Analysis Agent
Analyzes loan data for risk flags and generates risk summaries.
"""

import os
from typing import Optional
from datetime import datetime
import pandas as pd

# Try to import Google Generative AI
try:
    import google.generativeai as genai
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False


class RiskLevel:
    """Risk level constants."""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class AuditorAgent:
    """
    Auditor Agent that analyzes loan data for risk flags.
    
    Risk Rules:
    - DSCR < 1.0: CRITICAL - Loan cannot cover debt service
    - DSCR < 1.2: HIGH - Inadequate debt coverage
    - 3+ missed payments: CRITICAL - Significant default risk
    - Payment status 'default': CRITICAL - Already in default
    - Payment status 'late_90': HIGH - Severely delinquent
    - Interest rate > 15%: HIGH - Potential predatory lending
    """
    
    # Risk thresholds
    DSCR_CRITICAL = 1.0
    DSCR_HIGH = 1.2
    MISSED_PAYMENTS_CRITICAL = 3
    HIGH_INTEREST_THRESHOLD = 0.15
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the Auditor Agent.
        
        Args:
            api_key: Google API key for enhanced summaries. Optional.
        """
        self.api_key = api_key or os.getenv("GOOGLE_API_KEY")
        self.model = None
        
        if GENAI_AVAILABLE and self.api_key:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel('gemini-2.5-flash')
    
    def _assess_loan_risk(self, loan: pd.Series) -> dict:
        """
        Assess risk level for a single loan.
        
        Args:
            loan: Pandas Series representing a loan record
            
        Returns:
            Dictionary with risk assessment
        """
        flags = []
        risk_level = RiskLevel.LOW
        
        # DSCR assessment
        dscr = loan.get('dscr', 1.5)
        if dscr < self.DSCR_CRITICAL:
            flags.append(f"CRITICAL: DSCR {dscr:.2f} < 1.0 (cannot cover debt service)")
            risk_level = RiskLevel.CRITICAL
        elif dscr < self.DSCR_HIGH:
            flags.append(f"HIGH: DSCR {dscr:.2f} < 1.2 (inadequate coverage)")
            if risk_level not in [RiskLevel.CRITICAL]:
                risk_level = RiskLevel.HIGH
        
        # Missed payments assessment
        missed = loan.get('missed_payments', 0)
        if missed >= self.MISSED_PAYMENTS_CRITICAL:
            flags.append(f"CRITICAL: {missed} missed payments (>= 3)")
            risk_level = RiskLevel.CRITICAL
        elif missed >= 2:
            flags.append(f"HIGH: {missed} missed payments")
            if risk_level not in [RiskLevel.CRITICAL]:
                risk_level = RiskLevel.HIGH
        elif missed >= 1:
            flags.append(f"MEDIUM: {missed} missed payment(s)")
            if risk_level == RiskLevel.LOW:
                risk_level = RiskLevel.MEDIUM
        
        # Payment status assessment
        status = loan.get('payment_status', 'current')
        if status == 'default':
            flags.append("CRITICAL: Loan is in DEFAULT status")
            risk_level = RiskLevel.CRITICAL
        elif status == 'late_90':
            flags.append("HIGH: Payment 90+ days late")
            if risk_level not in [RiskLevel.CRITICAL]:
                risk_level = RiskLevel.HIGH
        elif status == 'late_60':
            flags.append("MEDIUM: Payment 60+ days late")
            if risk_level == RiskLevel.LOW:
                risk_level = RiskLevel.MEDIUM
        
        # Interest rate assessment
        interest = loan.get('interest_rate', 0.05)
        if interest > self.HIGH_INTEREST_THRESHOLD:
            flags.append(f"HIGH: Interest rate {interest*100:.1f}% exceeds 15%")
            if risk_level not in [RiskLevel.CRITICAL]:
                risk_level = RiskLevel.HIGH
        
        return {
            "loan_id": loan.get('loan_id'),
            "risk_level": risk_level,
            "flags": flags,
            "dscr": dscr,
            "missed_payments": missed,
            "payment_status": status,
            "principal": loan.get('principal', 0),
            "interest_rate": interest
        }
    
    def audit(self, df: pd.DataFrame) -> dict:
        """
        Audit a dataframe of loans for risk.
        
        Args:
            df: Pandas DataFrame with loan data
            
        Returns:
            Dictionary with audit results including risk summary
        """
        if df is None or df.empty:
            return {
                "success": False,
                "error": "No data to audit",
                "total_loans": 0,
                "risk_summary": {},
                "critical_loans": [],
                "high_risk_loans": [],
                "findings": []
            }
        
        findings = []
        risk_counts = {
            RiskLevel.LOW: 0,
            RiskLevel.MEDIUM: 0,
            RiskLevel.HIGH: 0,
            RiskLevel.CRITICAL: 0
        }
        
        critical_loans = []
        high_risk_loans = []
        
        total_principal_at_risk = 0
        
        for _, loan in df.iterrows():
            assessment = self._assess_loan_risk(loan)
            findings.append(assessment)
            risk_counts[assessment["risk_level"]] += 1
            
            if assessment["risk_level"] == RiskLevel.CRITICAL:
                critical_loans.append(assessment)
                total_principal_at_risk += assessment.get("principal", 0)
            elif assessment["risk_level"] == RiskLevel.HIGH:
                high_risk_loans.append(assessment)
                total_principal_at_risk += assessment.get("principal", 0)
        
        # Generate summary
        summary = self._generate_summary(
            total_loans=len(df),
            risk_counts=risk_counts,
            critical_loans=critical_loans,
            high_risk_loans=high_risk_loans,
            total_at_risk=total_principal_at_risk
        )
        
        return {
            "success": True,
            "timestamp": datetime.utcnow().isoformat(),
            "total_loans": len(df),
            "risk_summary": risk_counts,
            "critical_count": len(critical_loans),
            "high_risk_count": len(high_risk_loans),
            "critical_loans": critical_loans,
            "high_risk_loans": high_risk_loans,
            "total_principal_at_risk": total_principal_at_risk,
            "findings": findings,
            "summary_text": summary,
            "requires_onchain_logging": len(critical_loans) > 0
        }
    
    def _generate_summary(
        self, 
        total_loans: int, 
        risk_counts: dict, 
        critical_loans: list,
        high_risk_loans: list,
        total_at_risk: float
    ) -> str:
        """
        Generate a human-readable audit summary.
        
        Args:
            Various audit statistics
            
        Returns:
            Summary string
        """
        # Try to use Gemini for enhanced summary
        if self.model and critical_loans:
            try:
                return self._generate_llm_summary(
                    total_loans, risk_counts, critical_loans, 
                    high_risk_loans, total_at_risk
                )
            except Exception as e:
                print(f"⚠️ LLM summary generation failed: {e}")
        
        # Fallback to template-based summary
        return self._generate_template_summary(
            total_loans, risk_counts, critical_loans,
            high_risk_loans, total_at_risk
        )
    
    def _generate_template_summary(
        self,
        total_loans: int,
        risk_counts: dict,
        critical_loans: list,
        high_risk_loans: list,
        total_at_risk: float
    ) -> str:
        """Generate template-based summary."""
        lines = [
            f"📊 AUDIT SUMMARY - {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
            "=" * 50,
            f"Total Loans Analyzed: {total_loans}",
            "",
            "Risk Distribution:",
            f"  🟢 Low Risk:    {risk_counts[RiskLevel.LOW]}",
            f"  🟡 Medium Risk: {risk_counts[RiskLevel.MEDIUM]}",
            f"  🟠 High Risk:   {risk_counts[RiskLevel.HIGH]}",
            f"  🔴 Critical:    {risk_counts[RiskLevel.CRITICAL]}",
            "",
            f"💰 Total Principal at Risk: ${total_at_risk:,.2f}",
        ]
        
        if critical_loans:
            lines.extend([
                "",
                "⚠️ CRITICAL RISK LOANS REQUIRING IMMEDIATE ATTENTION:",
                "-" * 50
            ])
            for loan in critical_loans[:5]:  # Top 5 critical
                lines.append(
                    f"  • {loan['loan_id']}: "
                    f"DSCR={loan['dscr']:.2f}, "
                    f"Missed={loan['missed_payments']}, "
                    f"Status={loan['payment_status']}"
                )
            if len(critical_loans) > 5:
                lines.append(f"  ... and {len(critical_loans) - 5} more")
        
        if high_risk_loans:
            lines.extend([
                "",
                "⚠️ HIGH RISK LOANS:",
                "-" * 50
            ])
            for loan in high_risk_loans[:3]:  # Top 3 high risk
                lines.append(
                    f"  • {loan['loan_id']}: "
                    f"DSCR={loan['dscr']:.2f}, "
                    f"Missed={loan['missed_payments']}"
                )
            if len(high_risk_loans) > 3:
                lines.append(f"  ... and {len(high_risk_loans) - 3} more")
        
        if critical_loans:
            lines.extend([
                "",
                "🔗 BLOCKCHAIN ACTION: Critical findings will be logged on-chain"
            ])
        
        return "\n".join(lines)
    
    def _generate_llm_summary(
        self,
        total_loans: int,
        risk_counts: dict,
        critical_loans: list,
        high_risk_loans: list,
        total_at_risk: float
    ) -> str:
        """Generate LLM-enhanced summary using Gemini."""
        prompt = f"""Generate a professional audit summary for a structured finance portfolio review.

Data:
- Total Loans: {total_loans}
- Risk Distribution: Low={risk_counts[RiskLevel.LOW]}, Medium={risk_counts[RiskLevel.MEDIUM]}, High={risk_counts[RiskLevel.HIGH]}, Critical={risk_counts[RiskLevel.CRITICAL]}
- Total Principal at Risk: ${total_at_risk:,.2f}
- Critical Loans: {len(critical_loans)}
- High Risk Loans: {len(high_risk_loans)}

Critical Loan Details:
{critical_loans[:5]}

Write a 3-4 paragraph professional summary that:
1. States the scope and findings
2. Highlights the most concerning issues
3. Recommends immediate actions
4. Notes that critical findings will be logged on blockchain for audit trail

Keep it concise and professional."""

        response = self.model.generate_content(prompt)
        return response.text.strip()


if __name__ == "__main__":
    # Test the auditor agent
    from dotenv import load_dotenv
    load_dotenv()
    
    # Create sample data
    import pandas as pd
    
    data = {
        'loan_id': ['LN-2024-00001', 'LN-2024-00002', 'LN-2024-00003'],
        'principal': [500000, 1000000, 250000],
        'interest_rate': [0.08, 0.12, 0.18],
        'payment_status': ['current', 'late_90', 'default'],
        'dscr': [1.5, 0.9, 0.8],
        'missed_payments': [0, 4, 5]
    }
    df = pd.DataFrame(data)
    
    agent = AuditorAgent()
    result = agent.audit(df)
    
    print(result["summary_text"])
    print(f"\nRequires on-chain logging: {result['requires_onchain_logging']}")
