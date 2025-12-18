"""
SQLAlchemy models for the loan assets database.
"""

from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, Float, String, DateTime, Enum
from sqlalchemy.orm import sessionmaker, declarative_base
import enum

# Database setup
DATABASE_URL = "sqlite:///./loan_assets.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class PaymentStatus(str, enum.Enum):
    """Payment status enumeration for loans."""
    CURRENT = "current"
    LATE_30 = "late_30"
    LATE_60 = "late_60"
    LATE_90 = "late_90"
    DEFAULT = "default"
    PAID_OFF = "paid_off"


class LoanAsset(Base):
    """
    Loan Asset model representing structured finance loan data.
    
    Attributes:
        loan_id: Unique identifier for the loan
        principal: Original loan principal amount
        interest_rate: Annual interest rate (as decimal, e.g., 0.05 for 5%)
        payment_status: Current payment status
        dscr: Debt Service Coverage Ratio
        missed_payments: Number of consecutive missed payments
        origination_date: Date the loan was originated
        borrower_name: Name of the borrower (anonymized)
        loan_type: Type of loan (commercial, residential, auto, etc.)
        collateral_value: Value of collateral securing the loan
    """
    __tablename__ = "loan_assets"
    
    loan_id = Column(String(20), primary_key=True, index=True)
    principal = Column(Float, nullable=False)
    interest_rate = Column(Float, nullable=False)
    payment_status = Column(String(20), nullable=False, default=PaymentStatus.CURRENT.value)
    dscr = Column(Float, nullable=False)  # Debt Service Coverage Ratio
    missed_payments = Column(Integer, nullable=False, default=0)
    origination_date = Column(DateTime, nullable=False)
    borrower_name = Column(String(100), nullable=True)
    loan_type = Column(String(50), nullable=False, default="commercial")
    collateral_value = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f"<LoanAsset(loan_id='{self.loan_id}', principal={self.principal}, dscr={self.dscr})>"
    
    def to_dict(self):
        """Convert model to dictionary representation."""
        return {
            "loan_id": self.loan_id,
            "principal": self.principal,
            "interest_rate": self.interest_rate,
            "payment_status": self.payment_status,
            "dscr": self.dscr,
            "missed_payments": self.missed_payments,
            "origination_date": self.origination_date.isoformat() if self.origination_date else None,
            "borrower_name": self.borrower_name,
            "loan_type": self.loan_type,
            "collateral_value": self.collateral_value
        }


def init_db():
    """Initialize the database, creating all tables."""
    Base.metadata.create_all(bind=engine)


def get_session():
    """Get a new database session."""
    return SessionLocal()


def get_db():
    """Dependency for FastAPI to get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
