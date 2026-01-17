"""
Pydantic Schemas for Accounting Module
"""
from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID
from datetime import date, datetime
from decimal import Decimal


# ========== Account (Chart of Accounts) ==========

class AccountBase(BaseModel):
    code: str
    name: str
    name_ar: Optional[str] = None
    account_type: str = "regular"  # view, receivable, payable, liquidity, regular
    parent_id: Optional[UUID] = None
    currency: Optional[str] = "EGP"
    reconcile: Optional[bool] = False
    is_active: Optional[bool] = True


class AccountCreate(AccountBase):
    pass

class AccountSummary(BaseModel):
    id: UUID
    code: str
    name: str
    
    class Config:
        from_attributes = True


class AccountUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    name_ar: Optional[str] = None
    account_type: Optional[str] = None
    parent_id: Optional[UUID] = None
    currency: Optional[str] = None
    reconcile: Optional[bool] = None
    is_active: Optional[bool] = None


class AccountResponse(AccountBase):
    id: UUID
    tenant_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


class AccountTreeResponse(AccountResponse):
    """Account with children for tree view"""
    children: List["AccountTreeResponse"] = []

    class Config:
        from_attributes = True


# ========== Tax ==========

class TaxBase(BaseModel):
    name: str
    name_ar: Optional[str] = None
    amount: float = 0.0
    amount_type: str = "percent"  # percent, fixed
    type_tax_use: str = "sale"  # sale, purchase, none
    include_base_amount: bool = False
    sequence: int = 10
    is_active: bool = True


class TaxCreate(TaxBase):
    pass


class TaxUpdate(BaseModel):
    name: Optional[str] = None
    name_ar: Optional[str] = None
    amount: Optional[float] = None
    amount_type: Optional[str] = None
    type_tax_use: Optional[str] = None
    include_base_amount: Optional[bool] = None
    sequence: Optional[int] = None
    is_active: Optional[bool] = None


class TaxResponse(TaxBase):
    id: UUID
    tenant_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


# ========== Journal ==========

class JournalBase(BaseModel):
    name: str
    name_ar: Optional[str] = None
    code: str
    journal_type: str = "general"  # sale, purchase, bank, cash, general
    currency: str = "EGP"
    is_active: bool = True


class JournalCreate(JournalBase):
    default_debit_account_id: Optional[UUID] = None
    default_credit_account_id: Optional[UUID] = None


class JournalResponse(JournalBase):
    id: UUID
    tenant_id: UUID
    default_debit_account_id: Optional[UUID]
    default_credit_account_id: Optional[UUID]
    created_at: datetime

    class Config:
        from_attributes = True


# ========== Journal Entry (Move) ==========

class MoveLineBase(BaseModel):
    account_id: UUID
    partner_id: Optional[UUID] = None
    name: Optional[str] = None
    debit: float = 0.0
    credit: float = 0.0
    quantity: float = 1.0
    price_unit: float = 0.0
    discount: float = 0.0


class MoveLineCreate(MoveLineBase):
    tax_ids: List[UUID] = []


class MoveLineResponse(MoveLineBase):
    id: UUID
    move_id: UUID
    account: AccountSummary
    balance: float
    is_reconciled: bool
    date: Optional[date]
    created_at: datetime

    class Config:
        from_attributes = True


class MoveBase(BaseModel):
    ref: Optional[str] = None
    date: date
    journal_id: Optional[UUID] = None
    move_type: str = "entry"  # entry, out_invoice, out_refund, in_invoice, in_refund
    partner_id: Optional[UUID] = None
    currency: str = "EGP"
    exchange_rate: float = 1.0


class MoveCreate(MoveBase):
    lines: List[MoveLineCreate]


class MoveResponse(MoveBase):
    id: UUID
    tenant_id: UUID
    name: Optional[str]
    state: str
    amount_untaxed: Optional[float] = 0.0
    amount_tax: Optional[float] = 0.0
    amount_total: Optional[float] = 0.0
    amount_residual: Optional[float] = 0.0 # Amount Due
    eta_uuid: Optional[str]
    eta_status: Optional[str]
    created_at: datetime
    posted_at: Optional[datetime]
    lines: List[MoveLineResponse] = []

    class Config:
        from_attributes = True


# ========== Payment ==========

class PaymentBase(BaseModel):
    date: date
    amount: float
    payment_type: Optional[str] = "inbound"  # inbound, outbound
    partner_type: Optional[str] = "customer"  # customer, supplier
    partner_id: Optional[UUID] = None
    payment_method: Optional[str] = "manual"
    journal_id: Optional[UUID] = None
    memo: Optional[str] = None


class PaymentCreate(PaymentBase):
    invoice_id: Optional[UUID] = None


class PaymentResponse(PaymentBase):
    id: UUID
    tenant_id: UUID
    name: Optional[str]
    state: str
    move_id: Optional[UUID]
    created_at: datetime

    class Config:
        from_attributes = True


# ========== Reports ==========

class BalanceSheetLine(BaseModel):
    account_code: str
    account_name: str
    account_name_ar: Optional[str] = None
    balance: float


class BalanceSheetReport(BaseModel):
    as_of_date: date
    assets: List[BalanceSheetLine]
    liabilities: List[BalanceSheetLine]
    equity: List[BalanceSheetLine]
    total_assets: float
    total_liabilities: float
    total_equity: float


class ProfitLossLine(BaseModel):
    account_code: str
    account_name: str
    amount: float


class ProfitLossReport(BaseModel):
    from_date: date
    to_date: date
    revenues: List[ProfitLossLine]
    expenses: List[ProfitLossLine]
    total_revenue: float
    total_expenses: float
    net_profit: float

class TrialBalanceLine(BaseModel):
    account_code: str
    account_name: str
    initial_balance: float
    debit: float
    credit: float
    ending_balance: float

class TrialBalanceReport(BaseModel):
    from_date: date
    to_date: date
    lines: List[TrialBalanceLine]
    total_initial: float
    total_debit: float
    total_credit: float
    total_ending: float
    is_balanced: bool

class PartnerLedgerLine(BaseModel):
    date: date
    ref: Optional[str]
    description: str
    debit: float
    credit: float
    balance: float


class PartnerLedgerReport(BaseModel):
    partner_id: UUID
    partner_name: str
    from_date: date
    to_date: date
    opening_balance: float
    lines: List[PartnerLedgerLine]
    closing_balance: float


class TaxReportLine(BaseModel):
    tax_name: str
    base_amount: float
    tax_amount: float


class TaxReport(BaseModel):
    """Form 10 - Namozag 10"""
    from_date: date
    to_date: date
    sales_lines: List[TaxReportLine]
    purchase_lines: List[TaxReportLine]
    total_sales_base: float
    total_sales_tax: float
    total_purchase_base: float
    total_purchase_tax: float
    net_tax_payable: float  # collected - paid


# ========== General Ledger (Hissab Ustaz) ==========

class GeneralLedgerLine(BaseModel):
    """Single transaction line in the General Ledger"""
    date: date
    je_ref: Optional[str]  # Journal Entry reference (e.g., INV/2024/005)
    partner_name: Optional[str]  # Client/Vendor name
    label: str  # Description (Al-Bayan)
    debit: float  # Madeen
    credit: float  # Da'en
    cumulative_balance: float  # Raseed Motarakem


class GeneralLedgerReport(BaseModel):
    """General Ledger report for a specific account"""
    account_id: UUID
    account_code: str
    account_name: str
    from_date: date
    to_date: date
    opening_balance: float  # Balance before from_date
    lines: List[GeneralLedgerLine]
    closing_balance: float  # Final balance after all lines

