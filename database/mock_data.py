"""
Mock data generation for the loan assets database.
Generates 100 realistic structured finance loan records.
"""

import random
from datetime import datetime, timedelta
from database.models import LoanAsset, init_db, get_session, PaymentStatus


# Realistic borrower name prefixes for commercial loans
BORROWER_PREFIXES = [
    "Alpha", "Beta", "Gamma", "Delta", "Omega", "Pacific", "Atlantic",
    "Northern", "Southern", "Central", "Metro", "Urban", "Coastal",
    "Highland", "Valley", "Summit", "Premier", "Elite", "Prime", "Capital"
]

BORROWER_SUFFIXES = [
    "Holdings LLC", "Properties Inc", "Partners LP", "Ventures Corp",
    "Investments LLC", "Development Group", "Capital Partners",
    "Real Estate LLC", "Enterprises Inc", "Group Holdings"
]

LOAN_TYPES = ["commercial", "residential", "auto", "equipment", "working_capital"]


def generate_borrower_name():
    """Generate a realistic but anonymized borrower name."""
    prefix = random.choice(BORROWER_PREFIXES)
    suffix = random.choice(BORROWER_SUFFIXES)
    return f"{prefix} {suffix}"


def generate_loan_id(index: int) -> str:
    """Generate a unique loan ID."""
    return f"LN-{2024}-{index:05d}"


def generate_dscr() -> float:
    """
    Generate Debt Service Coverage Ratio.
    Distribution:
    - 60% healthy (1.25 - 2.5)
    - 25% marginal (1.0 - 1.25)
    - 15% risky (0.7 - 1.0)
    """
    rand = random.random()
    if rand < 0.60:
        return round(random.uniform(1.25, 2.5), 2)
    elif rand < 0.85:
        return round(random.uniform(1.0, 1.25), 2)
    else:
        return round(random.uniform(0.7, 1.0), 2)


def generate_interest_rate() -> float:
    """
    Generate interest rate.
    Distribution mimics real-world rates:
    - Commercial: 5-12%
    - Some high-risk: 12-18%
    """
    rand = random.random()
    if rand < 0.70:
        return round(random.uniform(0.05, 0.09), 4)
    elif rand < 0.90:
        return round(random.uniform(0.09, 0.12), 4)
    else:
        return round(random.uniform(0.12, 0.18), 4)


def generate_payment_status_and_missed(dscr: float) -> tuple:
    """
    Generate payment status and missed payments based on DSCR.
    Lower DSCR correlates with worse payment status.
    """
    if dscr >= 1.5:
        # Healthy DSCR - mostly current
        status_weights = {
            PaymentStatus.CURRENT: 0.85,
            PaymentStatus.PAID_OFF: 0.10,
            PaymentStatus.LATE_30: 0.05
        }
        missed = 0
    elif dscr >= 1.2:
        # Adequate DSCR
        status_weights = {
            PaymentStatus.CURRENT: 0.60,
            PaymentStatus.LATE_30: 0.25,
            PaymentStatus.LATE_60: 0.10,
            PaymentStatus.PAID_OFF: 0.05
        }
        missed = random.choices([0, 1, 2], weights=[0.6, 0.3, 0.1])[0]
    elif dscr >= 1.0:
        # Marginal DSCR
        status_weights = {
            PaymentStatus.CURRENT: 0.30,
            PaymentStatus.LATE_30: 0.30,
            PaymentStatus.LATE_60: 0.25,
            PaymentStatus.LATE_90: 0.15
        }
        missed = random.choices([1, 2, 3, 4], weights=[0.3, 0.35, 0.25, 0.1])[0]
    else:
        # Poor DSCR - high risk
        status_weights = {
            PaymentStatus.LATE_60: 0.20,
            PaymentStatus.LATE_90: 0.35,
            PaymentStatus.DEFAULT: 0.45
        }
        missed = random.choices([3, 4, 5, 6], weights=[0.2, 0.3, 0.3, 0.2])[0]
    
    statuses = list(status_weights.keys())
    weights = list(status_weights.values())
    status = random.choices(statuses, weights=weights)[0]
    
    return status.value, missed


def generate_principal() -> float:
    """
    Generate loan principal.
    Distribution:
    - 40% small loans: $50K - $500K
    - 40% medium loans: $500K - $2M
    - 20% large loans: $2M - $10M
    """
    rand = random.random()
    if rand < 0.40:
        return round(random.uniform(50000, 500000), 2)
    elif rand < 0.80:
        return round(random.uniform(500000, 2000000), 2)
    else:
        return round(random.uniform(2000000, 10000000), 2)


def generate_origination_date() -> datetime:
    """Generate a random origination date within the last 5 years."""
    days_ago = random.randint(30, 1825)  # 30 days to 5 years
    return datetime.now() - timedelta(days=days_ago)


def generate_collateral_value(principal: float, dscr: float) -> float:
    """
    Generate collateral value based on principal and DSCR.
    Higher DSCR typically means better collateral coverage.
    """
    if dscr >= 1.5:
        ltv_ratio = random.uniform(0.5, 0.7)  # Lower LTV = better coverage
    elif dscr >= 1.2:
        ltv_ratio = random.uniform(0.65, 0.80)
    else:
        ltv_ratio = random.uniform(0.75, 0.95)
    
    return round(principal / ltv_ratio, 2)


def generate_mock_data(num_records: int = 100, clear_existing: bool = True) -> list:
    """
    Generate mock loan data and populate the database.
    
    Args:
        num_records: Number of loan records to generate (default: 100)
        clear_existing: Whether to clear existing data before generating
        
    Returns:
        List of generated LoanAsset objects
    """
    # Initialize database
    init_db()
    
    session = get_session()
    
    try:
        # Clear existing data if requested
        if clear_existing:
            session.query(LoanAsset).delete()
            session.commit()
        
        loans = []
        
        for i in range(1, num_records + 1):
            # Generate correlated data
            dscr = generate_dscr()
            interest_rate = generate_interest_rate()
            principal = generate_principal()
            payment_status, missed_payments = generate_payment_status_and_missed(dscr)
            
            loan = LoanAsset(
                loan_id=generate_loan_id(i),
                principal=principal,
                interest_rate=interest_rate,
                payment_status=payment_status,
                dscr=dscr,
                missed_payments=missed_payments,
                origination_date=generate_origination_date(),
                borrower_name=generate_borrower_name(),
                loan_type=random.choice(LOAN_TYPES),
                collateral_value=generate_collateral_value(principal, dscr)
            )
            
            loans.append(loan)
            session.add(loan)
        
        session.commit()
        print(f"✅ Successfully generated {num_records} loan records")
        
        # Print summary statistics
        high_risk_count = sum(1 for l in loans if l.dscr < 1.2)
        critical_count = sum(1 for l in loans if l.missed_payments >= 3)
        default_count = sum(1 for l in loans if l.payment_status == PaymentStatus.DEFAULT.value)
        
        print(f"📊 Summary:")
        print(f"   - High Risk (DSCR < 1.2): {high_risk_count} loans")
        print(f"   - Critical (3+ missed payments): {critical_count} loans")
        print(f"   - In Default: {default_count} loans")
        
        return loans
        
    except Exception as e:
        session.rollback()
        print(f"❌ Error generating mock data: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    # Run standalone to generate data
    generate_mock_data()
