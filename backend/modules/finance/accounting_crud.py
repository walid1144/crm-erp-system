"""
CRUD Operations for Accounting Module
"""
from sqlalchemy.orm import Session, joinedload, selectinload
from sqlalchemy import func, and_
from typing import List, Optional
from uuid import UUID
from datetime import date, datetime
from .accounting_models import (
    AccountAccount, AccountTax, AccountJournal, 
    AccountMove, AccountMoveLine, AccountPayment
)
from . import accounting_schemas as schemas


# ... (rest of imports/code omitted by replace_file_content, only showing changes) ...
# I will supply the full chunks for the replace_file_content call.

def get_moves(db: Session, tenant_id: UUID, state: Optional[str] = None, move_type: Optional[str] = None) -> List[AccountMove]:
    query = db.query(AccountMove).filter(AccountMove.tenant_id == tenant_id)
    if state:
        query = query.filter(AccountMove.state == state)
    if move_type:
        query = query.filter(AccountMove.move_type == move_type)
    
    # Eager load lines and their accounts
    query = query.options(
        selectinload(AccountMove.lines).joinedload(AccountMoveLine.account)
    )
    
    return query.order_by(AccountMove.date.desc()).all()


def get_move(db: Session, tenant_id: UUID, move_id: UUID) -> Optional[AccountMove]:
    return db.query(AccountMove).filter(
        AccountMove.id == move_id,
        AccountMove.tenant_id == tenant_id
    ).options(
        selectinload(AccountMove.lines).joinedload(AccountMoveLine.account)
    ).first()


# ========== Chart of Accounts ==========

def get_accounts(db: Session, tenant_id: UUID, account_type: Optional[str] = None) -> List[AccountAccount]:
    query = db.query(AccountAccount).filter(AccountAccount.tenant_id == tenant_id)
    if account_type:
        query = query.filter(AccountAccount.account_type == account_type)
    return query.order_by(AccountAccount.code).all()


def get_account(db: Session, tenant_id: UUID, account_id: UUID) -> Optional[AccountAccount]:
    return db.query(AccountAccount).filter(
        AccountAccount.id == account_id,
        AccountAccount.tenant_id == tenant_id
    ).first()


def get_account_by_code(db: Session, tenant_id: UUID, code: str) -> Optional[AccountAccount]:
    return db.query(AccountAccount).filter(
        AccountAccount.code == code,
        AccountAccount.tenant_id == tenant_id
    ).first()


def create_account(db: Session, tenant_id: UUID, account: schemas.AccountCreate) -> AccountAccount:
    db_account = AccountAccount(
        tenant_id=tenant_id,
        **account.model_dump()
    )
    db.add(db_account)
    db.commit()
    db.refresh(db_account)
    return db_account


def update_account(db: Session, tenant_id: UUID, account_id: UUID, account: schemas.AccountUpdate) -> Optional[AccountAccount]:
    db_account = get_account(db, tenant_id, account_id)
    if db_account:
        update_data = account.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_account, key, value)
        db.commit()
        db.refresh(db_account)
    return db_account


def get_account_tree(db: Session, tenant_id: UUID) -> List[AccountAccount]:
    """Get root accounts (no parent) for tree building"""
    return db.query(AccountAccount).filter(
        AccountAccount.tenant_id == tenant_id,
        AccountAccount.parent_id == None
    ).order_by(AccountAccount.code).all()


def get_next_account_code(db: Session, tenant_id: UUID, parent_code: str) -> str:
    """Find the next available sequential code under a parent code"""
    # Find all child accounts
    children = db.query(AccountAccount).filter(
        AccountAccount.tenant_id == tenant_id,
        AccountAccount.code.like(f"{parent_code}%"),
        AccountAccount.code != parent_code
    ).order_by(AccountAccount.code.desc()).all()
    
    if not children:
        # Default starting suffix logic
        # If parent is 105, first child 105001
        return f"{parent_code}001"
    
    # Get the last code and increment
    last_code = children[0].code
    try:
        # Try to increment the last numeric part
        # Logic: 105001 -> 105002
        prefix = parent_code
        suffix_len = len(last_code) - len(prefix)
        suffix = last_code[len(prefix):]
        if suffix.isdigit():
            next_val = int(suffix) + 1
            return f"{prefix}{str(next_val).zfill(suffix_len)}"
    except:
        pass
    
    # Fallback if logic fails
    return f"{parent_code}{str(len(children) + 1).zfill(3)}"


# ========== Taxes ==========

def get_taxes(db: Session, tenant_id: UUID, type_tax_use: Optional[str] = None) -> List[AccountTax]:
    query = db.query(AccountTax).filter(AccountTax.tenant_id == tenant_id)
    if type_tax_use:
        query = query.filter(AccountTax.type_tax_use == type_tax_use)
    return query.order_by(AccountTax.sequence).all()


def get_tax(db: Session, tenant_id: UUID, tax_id: UUID) -> Optional[AccountTax]:
    return db.query(AccountTax).filter(
        AccountTax.id == tax_id,
        AccountTax.tenant_id == tenant_id
    ).first()


def create_tax(db: Session, tenant_id: UUID, tax: schemas.TaxCreate) -> AccountTax:
    db_tax = AccountTax(
        tenant_id=tenant_id,
        **tax.model_dump()
    )
    db.add(db_tax)
    db.commit()
    db.refresh(db_tax)
    return db_tax


def update_tax(db: Session, tenant_id: UUID, tax_id: UUID, tax: schemas.TaxUpdate) -> Optional[AccountTax]:
    db_tax = get_tax(db, tenant_id, tax_id)
    if db_tax:
        update_data = tax.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_tax, key, value)
        db.commit()
        db.refresh(db_tax)
    return db_tax


def calculate_taxes(db: Session, tenant_id: UUID, base_amount: float, tax_ids: List[UUID]) -> dict:
    """
    Calculate taxes with Table Tax support (include_base_amount)
    Returns: {base, taxes: [{id, name, amount}], total}
    """
    taxes = db.query(AccountTax).filter(
        AccountTax.id.in_(tax_ids),
        AccountTax.tenant_id == tenant_id,
        AccountTax.is_active == True
    ).order_by(AccountTax.sequence).all()
    
    current_base = base_amount
    tax_results = []
    total_tax = 0.0
    
    for tax in taxes:
        if tax.amount_type == "percent":
            tax_amount = current_base * (float(tax.amount) / 100)
        else:
            tax_amount = float(tax.amount)
        
        tax_results.append({
            "id": str(tax.id),
            "name": tax.name,
            "amount": tax_amount
        })
        total_tax += tax_amount
        
        # Table Tax: include in base for next taxes
        if tax.include_base_amount:
            current_base += tax_amount
    
    return {
        "base": base_amount,
        "taxes": tax_results,
        "total_tax": total_tax,
        "total": base_amount + total_tax
    }


# ========== Journals ==========

def get_journals(db: Session, tenant_id: UUID, journal_type: Optional[str] = None) -> List[AccountJournal]:
    query = db.query(AccountJournal).filter(AccountJournal.tenant_id == tenant_id)
    if journal_type:
        query = query.filter(AccountJournal.journal_type == journal_type)
    return query.all()


def get_journal(db: Session, tenant_id: UUID, journal_id: UUID) -> Optional[AccountJournal]:
    return db.query(AccountJournal).filter(
        AccountJournal.id == journal_id,
        AccountJournal.tenant_id == tenant_id
    ).first()


def create_journal(db: Session, tenant_id: UUID, journal: schemas.JournalCreate) -> AccountJournal:
    db_journal = AccountJournal(
        tenant_id=tenant_id,
        **journal.model_dump()
    )
    db.add(db_journal)
    db.commit()
    db.refresh(db_journal)
    return db_journal


# ========== Journal Entries (Moves) ==========



def generate_move_name(db: Session, tenant_id: UUID, move_type: str) -> str:
    """Generate sequential name like INV/2025/0001"""
    prefix_map = {
        "out_invoice": "INV",
        "out_refund": "RINV",
        "in_invoice": "BILL",
        "in_refund": "RBILL",
        "entry": "MISC"
    }
    prefix = prefix_map.get(move_type, "MISC")
    year = datetime.now().year
    
    count = db.query(func.count(AccountMove.id)).filter(
        AccountMove.tenant_id == tenant_id,
        AccountMove.move_type == move_type,
        func.extract('year', AccountMove.date) == year
    ).scalar() or 0
    
    return f"{prefix}/{year}/{str(count + 1).zfill(4)}"


def create_move(db: Session, tenant_id: UUID, move: schemas.MoveCreate) -> AccountMove:
    # Create move header
    move_data = move.model_dump(exclude={"lines"})
    db_move = AccountMove(
        tenant_id=tenant_id,
        name=generate_move_name(db, tenant_id, move.move_type),
        **move_data
    )
    db.add(db_move)
    db.flush()
    
    # Calculate totals and create lines
    total_debit = 0.0
    total_credit = 0.0
    
    for line in move.lines:
        line_data = line.model_dump(exclude={"tax_ids"})
        db_line = AccountMoveLine(
            move_id=db_move.id,
            date=move.date,
            balance=line.debit - line.credit,
            **line_data
        )
        db.add(db_line)
        total_debit += line.debit
        total_credit += line.credit
    
    # Update totals
    db_move.amount_total = max(total_debit, total_credit)
    db_move.amount_residual = db_move.amount_total # Initialize residual
    
    db.commit()
    db.refresh(db_move)
    return db_move


def post_move(db: Session, tenant_id: UUID, move_id: UUID) -> Optional[AccountMove]:
    """Post a journal entry (make it official)"""
    db_move = get_move(db, tenant_id, move_id)
    if db_move and db_move.state == "draft":
        # Validate: debits must equal credits
        total_debit = sum(float(line.debit) for line in db_move.lines)
        total_credit = sum(float(line.credit) for line in db_move.lines)
        
        if abs(total_debit - total_credit) > 0.01:
            raise ValueError(f"Journal entry is unbalanced: Debit={total_debit}, Credit={total_credit}")
        
        db_move.state = "posted"
        db_move.posted_at = datetime.utcnow()
        db.commit()
        db.refresh(db_move)
    return db_move


def cancel_move(db: Session, tenant_id: UUID, move_id: UUID) -> Optional[AccountMove]:
    """Cancel a journal entry"""
    db_move = get_move(db, tenant_id, move_id)
    if db_move and db_move.state in ["draft", "posted"]:
        db_move.state = "cancelled"
        db.commit()
        db.refresh(db_move)
    return db_move


# ========== Payments ==========

def get_payments(db: Session, tenant_id: UUID, payment_type: Optional[str] = None) -> List[AccountPayment]:
    query = db.query(AccountPayment).filter(AccountPayment.tenant_id == tenant_id)
    if payment_type:
        query = query.filter(AccountPayment.payment_type == payment_type)
    return query.order_by(AccountPayment.date.desc()).all()



def ensure_default_account(db: Session, tenant_id: UUID, code: str, name: str, account_type: str) -> AccountAccount:
    """Get or create a default account if missing (Self-healing)"""
    acc = get_account_by_code(db, tenant_id, code)
    if not acc:
        # Create minimal account
        print(f"Auto-creating missing account: {code} - {name} for tenant {tenant_id}")
        acc = AccountAccount(
            tenant_id=tenant_id,
            code=code,
            name=name,
            account_type=account_type,
            currency="EGP",
            is_active=True
        )
        db.add(acc)
        # We need to commit to get the ID for foreign keys immediately
        db.commit()
        db.refresh(acc)
    return acc


def create_payment(db: Session, tenant_id: UUID, payment: schemas.PaymentCreate) -> AccountPayment:
    print(f"DEBUG: create_payment called for tenant {tenant_id}, journal {payment.journal_id}")
    # 1. Generate name
    prefix = "PMT" if payment.payment_type == "inbound" else "PAY"
    year = datetime.now().year
    count = db.query(func.count(AccountPayment.id)).filter(
        AccountPayment.tenant_id == tenant_id,
        func.extract('year', AccountPayment.date) == year
    ).scalar() or 0
    
    payment_name = f"{prefix}/{year}/{str(count + 1).zfill(4)}"

    # 2. Validation & Account Logic
    journal = get_journal(db, tenant_id, payment.journal_id)
    if not journal:
        raise ValueError("Journal not found")

    # Determine accounts
    # Bank/Cash Account (Liquidity)
    liquidity_account_id = journal.default_debit_account_id 
    if not liquidity_account_id:
        # Fallback: Look for specific codes based on journal type
        acc = None
        if journal.journal_type == 'cash':
            acc = ensure_default_account(db, tenant_id, '108001', 'Cash on Hand', 'liquidity')
        elif journal.journal_type == 'bank':
             acc = ensure_default_account(db, tenant_id, '108002', 'Bank - EGP', 'liquidity')
        
        if acc:
            liquidity_account_id = acc.id
        else:
            # Last resort: Try to find ANY liquidity account
            any_liq = db.query(AccountAccount).filter(
                AccountAccount.tenant_id == tenant_id,
                AccountAccount.account_type == 'liquidity'
            ).first()
            if any_liq:
                liquidity_account_id = any_liq.id
            else:
                # Force create a fallback bank account
                fallback = ensure_default_account(db, tenant_id, '108000', 'Default Bank', 'liquidity')
                liquidity_account_id = fallback.id

    # Counterpart Account (Receivable/Payable)
    counterpart_account_id = None
    
    # 1. Priority: Use Invoice's Account (Prevent Split Balances)
    if payment.invoice_id:
        # We need to fetch the invoice to see which AP/AR account was used
        invoice = get_move(db, tenant_id, payment.invoice_id)
        if invoice:
            for line in invoice.lines:
                # We are looking for the Balance Sheet line (AR/AP), not the P&L line (Revenue/Expense)
                # Helper: check account type is 'receivable' or 'payable'
                if line.account.account_type in ['receivable', 'payable']:
                    counterpart_account_id = line.account_id
                    break
    
    # 2. Priority: Use Partner's Preferred Account
    if not counterpart_account_id and payment.partner_id:
        from modules.crm.models import CRMContact
        partner = db.query(CRMContact).filter(CRMContact.id == payment.partner_id).first()
        if partner:
            if payment.partner_type == 'customer' and partner.receivable_account_id:
                counterpart_account_id = partner.receivable_account_id
            elif payment.partner_type != 'customer' and partner.payable_account_id:
                 counterpart_account_id = partner.payable_account_id

    # 3. Fallback: Default Accounts
    if not counterpart_account_id:
        if payment.partner_type == 'customer':
            acc = ensure_default_account(db, tenant_id, '106001', 'Trade Receivables', 'receivable')
            counterpart_account_id = acc.id
        else: # supplier
            acc = ensure_default_account(db, tenant_id, '205001', 'Trade Payables', 'payable')
            counterpart_account_id = acc.id
    
    if not counterpart_account_id:
         raise ValueError("Could not determine partner account (System Error)")

    # 3. Create Payment Record
    payment_data = payment.dict(exclude_unset=True) # Use dict() instead of model_dump for compatibility if needed, or stick to model_dump
    if hasattr(payment, 'model_dump'):
        payment_data = payment.model_dump()
    
    # Remove fields not in AccountPayment model
    if 'invoice_id' in payment_data:
        del payment_data['invoice_id']

    db_payment = AccountPayment(
        tenant_id=tenant_id,
        name=payment_name,
        **payment_data
    )
    db.add(db_payment)
    db.flush() # Get ID

    # 4. Create Journal Entry (AccountMove)
    move_lines = []
    amount = payment.amount
    
    if payment.payment_type == 'inbound': # Customer paying us
        # Dr Bank (Liquidity)
        move_lines.append(schemas.MoveLineCreate(
            account_id=liquidity_account_id,
            partner_id=payment.partner_id,
            name=f"Payment from {payment.partner_id}",
            debit=amount,
            credit=0.0
        ))
        # Cr Receivable (Counterpart)
        move_lines.append(schemas.MoveLineCreate(
            account_id=counterpart_account_id,
            partner_id=payment.partner_id,
            name="Payment Reference",
            debit=0.0,
            credit=amount
        ))
    else: # Outbound (We paying vendor)
        # Dr Payable (Counterpart)
        move_lines.append(schemas.MoveLineCreate(
            account_id=counterpart_account_id,
            partner_id=payment.partner_id,
            name="Payment Reference",
            debit=amount,
            credit=0.0
        ))
        # Cr Bank (Liquidity)
        move_lines.append(schemas.MoveLineCreate(
            account_id=liquidity_account_id,
            partner_id=payment.partner_id,
            name=f"Payment to {payment.partner_id}",
            debit=0.0,
            credit=amount
        ))

    move_create = schemas.MoveCreate(
        ref=payment.memo or payment_name,
        date=payment.date,
        journal_id=payment.journal_id,
        move_type='entry',
        partner_id=payment.partner_id,
        lines=move_lines
    )
    
    db_move = create_move(db, tenant_id, move_create)
    
    # 5. Link and Post
    db_payment.move_id = db_move.id
    post_move(db, tenant_id, db_move.id)
    
    db_payment.state = 'posted'
    
    db.commit()
    db.refresh(db_payment)
    return db_payment

    # 6. Reconcile with Invoice (Update Invoice Status)
    if payment.invoice_id:
        # Import here to avoid circular dependencies if any, or ensuring we use the right model
        from modules.finance.models import Invoice
        invoice = db.query(Invoice).filter(Invoice.id == payment.invoice_id, Invoice.tenant_id == tenant_id).first()
        
        if invoice:
            # Partial Payment Logic
            # Initialize residual if needed (e.g. newly added column defaults to 0)
            current_residual = invoice.amount_residual
            if current_residual is None or (current_residual == 0 and invoice.status not in ['paid', 'void']):
                current_residual = invoice.total_amount

            new_residual = float(current_residual) - float(payment.amount)
            
            # Use a small epsilon for float comparison logic
            if new_residual <= 0.01:
                invoice.status = 'paid'
                invoice.amount_residual = 0.0
            else:
                invoice.status = 'partial'
                invoice.amount_residual = new_residual
            
            # Link payment to invoice via notes/ref for audit
            # The Invoice model has 'notes', let's append there if ref doesn't exist
            note_content = f"Payment {db_payment.name} of {payment.amount} recorded on {payment.date}."
            if invoice.notes:
                invoice.notes += f"\n{note_content}"
            else:
                invoice.notes = note_content
            
            db.commit()
        else:
            # Check if it's an AccountMove (Journal Entry)
            move = db.query(AccountMove).filter(AccountMove.id == payment.invoice_id, AccountMove.tenant_id == tenant_id).first()
            if move:
                # Initialize residual if needed
                current_residual = move.amount_residual
                if current_residual is None or (current_residual == 0 and move.payment_state not in ['paid']):
                     current_residual = move.amount_total
                
                new_residual = float(current_residual) - float(payment.amount)
                
                if new_residual <= 0.01:
                    move.payment_state = 'paid'
                    move.amount_residual = 0.0
                else:
                    move.payment_state = 'partial'
                    move.amount_residual = new_residual
                
                db.commit()
    
    return db_payment


# ========== Reports ==========

def get_balance_sheet(db: Session, tenant_id: UUID, as_of_date: date) -> schemas.BalanceSheetReport:
    """
    Generate Balance Sheet report - IFRS Compliant
    
    Data is derived from Trial Balance for consistency.
    Balance Sheet equation: Assets = Liabilities + Equity
    
    Account Classification (Egyptian Accounting Standards):
    - 1xx: Assets (Debit Normal Balance)
    - 2xx: Liabilities & Equity (Credit Normal Balance)
    - 3xx: Expenses (flows to Retained Earnings)
    - 4xx: Revenue (flows to Retained Earnings)
    """
    # Get Trial Balance data (from beginning of time to as_of_date)
    # Using a very early date to capture all historical transactions
    from datetime import date as date_type
    epoch_start = date_type(2000, 1, 1)
    
    trial_balance = get_trial_balance(db, tenant_id, epoch_start, as_of_date)
    
    # Also need name_ar - fetch from database
    accounts_ar = {
        acc.code: acc.name_ar 
        for acc in db.query(AccountAccount).filter(AccountAccount.tenant_id == tenant_id).all()
    }
    
    assets = []
    liabilities = []
    equity = []
    net_income = 0.0  # Revenue - Expenses
    
    for line in trial_balance.lines:
        code = line.account_code
        name = line.account_name
        name_ar = accounts_ar.get(code)
        ending = line.ending_balance
        
        if code.startswith('1'):
            # Assets - show as positive (debit balance is positive)
            assets.append(schemas.BalanceSheetLine(
                account_code=code,
                account_name=name,
                account_name_ar=name_ar,
                balance=ending  # Debit balance shown as positive
            ))
        elif code.startswith('2'):
            # Liabilities & Equity - show as positive (credit balance is negative in TB, invert)
            balance = -ending  # Invert sign for credit-normal accounts
            
            # Egyptian: 201-204 typically equity, 205+ typically liabilities
            if code.startswith(('201', '202', '203', '204')):
                equity.append(schemas.BalanceSheetLine(
                    account_code=code,
                    account_name=name,
                    account_name_ar=name_ar,
                    balance=balance
                ))
            else:
                liabilities.append(schemas.BalanceSheetLine(
                    account_code=code,
                    account_name=name,
                    account_name_ar=name_ar,
                    balance=balance
                ))
        elif code.startswith('3'):
            # Expenses - flow to Retained Earnings (debit balance reduces RE)
            net_income -= ending  # Subtract expenses
        elif code.startswith('4'):
            # Revenue - flow to Retained Earnings (credit balance increases RE)
            net_income -= ending  # Double negative: TB shows credit as negative, so -(-) = +
    
    # Add Net P&L (Revenue - Expenses) to Equity section
    if abs(net_income) > 0.01:
        equity.append(schemas.BalanceSheetLine(
            account_code="P&L",
            account_name="Net Profit & Loss",
            account_name_ar="صافي الربح والخسارة",
            balance=net_income
        ))
    
    return schemas.BalanceSheetReport(
        as_of_date=as_of_date,
        assets=assets,
        liabilities=liabilities,
        equity=equity,
        total_assets=sum(a.balance for a in assets),
        total_liabilities=sum(l.balance for l in liabilities),
        total_equity=sum(e.balance for e in equity)
    )





def get_profit_loss(db: Session, tenant_id: UUID, from_date: date, to_date: date) -> schemas.ProfitLossReport:
    """Generate Profit & Loss report"""
    lines = db.query(
        AccountAccount.code,
        AccountAccount.name,
        func.sum(AccountMoveLine.credit - AccountMoveLine.debit).label('amount')
    ).join(AccountMoveLine, AccountAccount.id == AccountMoveLine.account_id
    ).join(AccountMove, AccountMoveLine.move_id == AccountMove.id
    ).filter(
        AccountMove.tenant_id == tenant_id,
        AccountMove.state == "posted",
        AccountMove.date >= from_date,
        AccountMove.date <= to_date,
        AccountAccount.code.like('3%') | AccountAccount.code.like('4%')
    ).group_by(AccountAccount.code, AccountAccount.name
    ).order_by(AccountAccount.code).all()
    
    revenues = []
    expenses = []
    
    for line in lines:
        amount = float(line.amount or 0)
        
        # Invert sign for Expenses (Class 3) so they show as positive
        if line.code.startswith('3'):
            amount = -amount

        entry = schemas.ProfitLossLine(
            account_code=line.code,
            account_name=line.name,
            amount=amount
        )
        if line.code.startswith('4'):
            revenues.append(entry)
        elif line.code.startswith('3'):
            expenses.append(entry)
    
    total_revenue = sum(r.amount for r in revenues)
    total_expenses = sum(e.amount for e in expenses)
    
    return schemas.ProfitLossReport(
        from_date=from_date,
        to_date=to_date,
        revenues=revenues,
        expenses=expenses,
        total_revenue=total_revenue,
        total_expenses=total_expenses,
        net_profit=total_revenue - total_expenses
    )

def get_trial_balance(db: Session, tenant_id: UUID, from_date: date, to_date: date) -> schemas.TrialBalanceReport:
    """Generate Trial Balance Report"""
    
    # 1. Get Initial Balances (Moves before from_date)
    initial_balances = db.query(
        AccountAccount.code,
        func.sum(AccountMoveLine.debit - AccountMoveLine.credit).label('initial')
    ).join(AccountMoveLine, AccountAccount.id == AccountMoveLine.account_id
    ).join(AccountMove, AccountMoveLine.move_id == AccountMove.id
    ).filter(
        AccountMove.tenant_id == tenant_id,
        AccountMove.state == "posted",
        AccountMove.date < from_date
    ).group_by(AccountAccount.code).all()
    
    initial_map = {b.code: float(b.initial or 0) for b in initial_balances}
    
    # 2. Get Period Movements (Moves within range)
    period_movements = db.query(
        AccountAccount.code,
        AccountAccount.name,
        func.sum(AccountMoveLine.debit).label('debit'),
        func.sum(AccountMoveLine.credit).label('credit')
    ).join(AccountMoveLine, AccountAccount.id == AccountMoveLine.account_id
    ).join(AccountMove, AccountMoveLine.move_id == AccountMove.id
    ).filter(
        AccountMove.tenant_id == tenant_id,
        AccountMove.state == "posted",
        AccountMove.date >= from_date,
        AccountMove.date <= to_date
    ).group_by(AccountAccount.code, AccountAccount.name).all()
    
    period_map = {m.code: {'name': m.name, 'debit': float(m.debit or 0), 'credit': float(m.credit or 0)} for m in period_movements}
    
    # 3. Combine All Accounts encountered
    all_codes = set(initial_map.keys()) | set(period_map.keys())
    
    lines = []
    total_audit_balance = 0.0 # Strictly signed balance (Dr - Cr) for validation
    
    for code in sorted(all_codes):
        # We need name even if only in initial_map. Ideally we query all accounts, but for efficiency we can just grab name from period_map or fetch if missing.
        # Simplification: If missing in period_map, we need to fetch name. But let's assume we can get it from a separate query if needed or just use what we have.
        # Better: Iterate period_map first. IF accounting code only has initial balance but no movement in period, it won't be in period_map.
        
        initial = initial_map.get(code, 0.0)
        period_data = period_map.get(code, {'name': 'Unknown', 'debit': 0.0, 'credit': 0.0})
        
        debit = period_data['debit']
        credit = period_data['credit']
        
        # Calculate signed ending balance for audit (Dr +)
        signed_ending = initial + debit - credit
        total_audit_balance += signed_ending

        # Ending Balance: Use consistent formula (Debit - Credit)
        # Positive = Net Debit Balance, Negative = Net Credit Balance
        ending = initial + debit - credit
        
        # If name is unknown (only initial balance), fetch it
        name = period_data['name']
        if name == 'Unknown':
             acc = get_account_by_code(db, tenant_id, code)
             if acc:
                 name = acc.name

        # Skip if all zero (unless we want to show all) - Requirement says "Hide Zero Accounts"
        if abs(initial) < 0.01 and abs(debit) < 0.01 and abs(credit) < 0.01 and abs(ending) < 0.01:
            continue
            
        lines.append(schemas.TrialBalanceLine(
            account_code=code,
            account_name=name,
            initial_balance=initial,
            debit=debit,
            credit=credit,
            ending_balance=ending
        ))
        
    total_initial = sum(l.initial_balance for l in lines)
    total_debit = sum(l.debit for l in lines)
    total_credit = sum(l.credit for l in lines)
    total_ending = sum(l.ending_balance for l in lines)
    
    # is_balanced: Total Debits must equal Total Credits (Period) AND Net Audit Balance should be zero (Accounting Equation)
    is_balanced = abs(total_debit - total_credit) < 0.01 and abs(total_audit_balance) < 0.01
    
    return schemas.TrialBalanceReport(
        from_date=from_date,
        to_date=to_date,
        lines=lines,
        total_initial=total_initial,
        total_debit=total_debit,
        total_credit=total_credit,
        total_ending=total_ending,
        is_balanced=is_balanced
    )


def get_partner_ledger(db: Session, tenant_id: UUID, partner_id: UUID, from_date: date, to_date: date) -> schemas.PartnerLedgerReport:
    """Generate Partner Ledger (Statement of Account)"""
    from modules.crm.models import CRMContact
    
    partner = db.query(CRMContact).filter(CRMContact.id == partner_id).first()
    partner_name = partner.name if partner else "Unknown"
    
    # Get opening balance (before from_date)
    opening_res = db.query(
        AccountAccount.code,
        func.sum(AccountMoveLine.debit - AccountMoveLine.credit).label('balance')
    ).join(AccountMove, AccountMoveLine.move_id == AccountMove.id
    ).join(AccountAccount, AccountMoveLine.account_id == AccountAccount.id
    ).filter(
        AccountMoveLine.partner_id == partner_id,
        AccountMove.tenant_id == tenant_id,
        AccountMove.state == "posted",
        AccountMove.date < from_date,
        AccountAccount.account_type.in_(['receivable', 'payable'])
    ).group_by(AccountAccount.code).all()
    
    opening = 0.0
    for res in opening_res:
        bal = float(res.balance or 0)
        if res.code.startswith(('2', '4')): # Liability/Revenue
            opening += -bal
        else:
            opening += bal
    
    # Get transactions in period
    transactions = db.query(
        AccountMove.date,
        AccountMove.ref,
        AccountMoveLine.name,
        AccountMoveLine.debit,
        AccountMoveLine.credit,
        AccountAccount.code.label('account_code')
    ).join(AccountMoveLine, AccountMove.id == AccountMoveLine.move_id
    ).join(AccountAccount, AccountMoveLine.account_id == AccountAccount.id
    ).filter(
        AccountMoveLine.partner_id == partner_id,
        AccountMove.tenant_id == tenant_id,
        AccountMove.state == "posted",
        AccountMove.date >= from_date,
        AccountMove.date <= to_date,
        AccountAccount.account_type.in_(['receivable', 'payable'])
    ).order_by(AccountMove.date).all()
    
    lines = []
    running_balance = float(opening)
    
    # Partner Ledger is usually used for Receivable (Customer) or Payable (Vendor)
    # We should determine if this partner balance is "normally" Debit or Credit.
    # However, since a partner can have both, usually we show:
    # Customer: Debit positive (Balance = D - C)
    # Vendor: Credit positive (Balance = C - D)
    # We check if we are dealing with a payable account mostly
    
    for tx in transactions:
        debit = float(tx.debit or 0)
        credit = float(tx.credit or 0)
        
        # Sign convention based on account
        if tx.account_code.startswith(('2', '4')):
            running_balance += (credit - debit)
        else:
            running_balance += (debit - credit)
            
        lines.append(schemas.PartnerLedgerLine(
            date=tx.date,
            ref=tx.ref,
            description=tx.name or "",
            debit=debit,
            credit=credit,
            balance=running_balance
        ))
    
    return schemas.PartnerLedgerReport(
        partner_id=partner_id,
        partner_name=partner_name,
        from_date=from_date,
        to_date=to_date,
        opening_balance=opening,
        lines=lines,
        closing_balance=running_balance
    )


def get_tax_report(db: Session, tenant_id: UUID, from_date: date, to_date: date) -> schemas.TaxReport:
    """Generate Tax Report (Form 10 - Namozag 10)"""
    # This is a simplified version - production would need more complex queries
    
    # Get sales tax
    sales_taxes = db.query(
        AccountTax.name,
        func.sum(AccountMoveLine.credit).label('base'),
        func.sum(AccountMoveLine.credit * AccountTax.amount / 100).label('tax')
    ).join(AccountMoveLine.taxes
    ).join(AccountMove, AccountMoveLine.move_id == AccountMove.id
    ).filter(
        AccountMove.tenant_id == tenant_id,
        AccountMove.state == "posted",
        AccountMove.move_type.in_(["out_invoice", "out_refund"]),
        AccountMove.date >= from_date,
        AccountMove.date <= to_date,
        AccountTax.type_tax_use == "sale"
    ).group_by(AccountTax.name).all()
    
    # Get purchase tax
    purchase_taxes = db.query(
        AccountTax.name,
        func.sum(AccountMoveLine.debit).label('base'),
        func.sum(AccountMoveLine.debit * AccountTax.amount / 100).label('tax')
    ).join(AccountMoveLine.taxes
    ).join(AccountMove, AccountMoveLine.move_id == AccountMove.id
    ).filter(
        AccountMove.tenant_id == tenant_id,
        AccountMove.state == "posted",
        AccountMove.move_type.in_(["in_invoice", "in_refund"]),
        AccountMove.date >= from_date,
        AccountMove.date <= to_date,
        AccountTax.type_tax_use == "purchase"
    ).group_by(AccountTax.name).all()
    
    sales_lines = [schemas.TaxReportLine(
        tax_name=t.name,
        base_amount=float(t.base or 0),
        tax_amount=float(t.tax or 0)
    ) for t in sales_taxes]
    
    purchase_lines = [schemas.TaxReportLine(
        tax_name=t.name,
        base_amount=float(t.base or 0),
        tax_amount=float(t.tax or 0)
    ) for t in purchase_taxes]
    
    total_sales_tax = sum(l.tax_amount for l in sales_lines)
    total_purchase_tax = sum(l.tax_amount for l in purchase_lines)
    
    return schemas.TaxReport(
        from_date=from_date,
        to_date=to_date,
        sales_lines=sales_lines,
        purchase_lines=purchase_lines,
        total_sales_base=sum(l.base_amount for l in sales_lines),
        total_sales_tax=total_sales_tax,
        total_purchase_base=sum(l.base_amount for l in purchase_lines),
        total_purchase_tax=total_purchase_tax,
        net_tax_payable=total_sales_tax - total_purchase_tax
    )


# ========== General Ledger (Hissab Ustaz) ==========

def get_general_ledger(
    db: Session, 
    tenant_id: UUID, 
    account_id: UUID, 
    from_date: date, 
    to_date: date
) -> schemas.GeneralLedgerReport:
    """
    Generate General Ledger for a specific account.
    Shows transaction history with running/cumulative balance.
    """
    from modules.crm.models import CRMContact  # Correct import
    
    # Get account info
    account = get_account(db, tenant_id, account_id)
    if not account:
        raise ValueError(f"Account not found: {account_id}")

    # Helper to get all child account IDs (recursive)
    def get_all_child_ids(acc_id):
        children = db.query(AccountAccount.id).filter(AccountAccount.parent_id == acc_id).all()
        ids = [acc_id]
        for child in children:
            ids.extend(get_all_child_ids(child.id))
        return ids

    # Identify all relevant account IDs (Self + Children)
    target_account_ids = get_all_child_ids(account_id)
    
    # 1. Calculate Opening Balance (all posted moves before from_date)
    opening_result = db.query(
        func.sum(AccountMoveLine.debit - AccountMoveLine.credit).label('balance')
    ).join(AccountMove, AccountMoveLine.move_id == AccountMove.id
    ).filter(
        AccountMove.tenant_id == tenant_id,
        AccountMove.state == "posted",
        AccountMoveLine.account_id.in_(target_account_ids), # Use IN clause
        AccountMove.date < from_date
    ).first()
    
    opening_balance = float(opening_result.balance or 0) if opening_result else 0.0
    
    # 2. Get all lines within the date range
    move_lines = db.query(
        AccountMoveLine.id,
        AccountMoveLine.debit,
        AccountMoveLine.credit,
        AccountMoveLine.name,
        AccountMove.date,
        AccountMove.name.label('je_ref'),
        AccountMove.partner_id
    ).join(AccountMove, AccountMoveLine.move_id == AccountMove.id
    ).filter(
        AccountMove.tenant_id == tenant_id,
        AccountMove.state == "posted",
        AccountMoveLine.account_id.in_(target_account_ids), # Use IN clause
        AccountMove.date >= from_date,
        AccountMove.date <= to_date
    ).order_by(AccountMove.date, AccountMove.id).all()
    
    # 3. Build lines with cumulative balance
    lines = []
    running_balance = opening_balance
    
    for ml in move_lines:
        debit = float(ml.debit or 0)
        credit = float(ml.credit or 0)
        
        # Normal Balance Logic:
        # Class 1 (Assets) & Class 3 (Expenses) are Debit-normal (Debit - Credit)
        # Class 2 (Liabilities/Equity) & Class 4 (Revenue) are Credit-normal (Credit - Debit)
        is_credit_normal = account.code.startswith(('2', '4'))
        
        if is_credit_normal:
            running_balance += (credit - debit)
        else:
            running_balance += (debit - credit)
        
        # Get partner name if exists
        partner_name = None
        if ml.partner_id:
            partner = db.query(CRMContact).filter(CRMContact.id == ml.partner_id).first()
            if partner:
                partner_name = partner.name
        
        lines.append(schemas.GeneralLedgerLine(
            date=ml.date,
            je_ref=ml.je_ref,
            partner_name=partner_name,
            label=ml.name or "",
            debit=debit,
            credit=credit,
            cumulative_balance=running_balance
        ))
    
    return schemas.GeneralLedgerReport(
        account_id=account.id,
        account_code=account.code,
        account_name=account.name,
        from_date=from_date,
        to_date=to_date,
        opening_balance=opening_balance,
        lines=lines,
        closing_balance=running_balance
    )


# ========== Seed Data ==========

def seed_coa(db: Session, tenant_id: UUID):
    """Seed Egyptian standard Chart of Accounts"""
    # Check if already seeded
    existing = get_accounts(db, tenant_id)
    if existing:
        return {"message": "Chart of Accounts already exists", "count": len(existing)}
    
    # Egyptian Chart of Accounts structure
    accounts = [
        # Class 1: Assets
        {"code": "1", "name": "Assets", "name_ar": "الأصول", "account_type": "view"},
        {"code": "101", "name": "Fixed Assets", "name_ar": "الأصول الثابتة", "account_type": "view", "parent_code": "1"},
        {"code": "101001", "name": "Machinery & Equipment", "name_ar": "الآلات والمعدات", "account_type": "regular", "parent_code": "101"},
        {"code": "101002", "name": "Vehicles", "name_ar": "السيارات", "account_type": "regular", "parent_code": "101"},
        {"code": "101003", "name": "Furniture & Fixtures", "name_ar": "الأثاث والتجهيزات", "account_type": "regular", "parent_code": "101"},
        {"code": "102", "name": "Projects in Progress", "name_ar": "مشروعات تحت التنفيذ", "account_type": "view", "parent_code": "1"},
        {"code": "105", "name": "Inventory", "name_ar": "المخزون", "account_type": "view", "parent_code": "1"},
        {"code": "105001", "name": "Raw Materials", "name_ar": "المواد الخام", "account_type": "regular", "parent_code": "105"},
        {"code": "105002", "name": "Finished Goods", "name_ar": "البضائع تامة الصنع", "account_type": "regular", "parent_code": "105"},
        {"code": "106", "name": "Accounts Receivable", "name_ar": "العملاء", "account_type": "view", "parent_code": "1"},
        {"code": "106001", "name": "Trade Receivables", "name_ar": "ذمم تجارية مدينة", "account_type": "receivable", "reconcile": True, "parent_code": "106"},
        {"code": "108", "name": "Cash & Banks", "name_ar": "النقدية والبنوك", "account_type": "view", "parent_code": "1"},
        {"code": "108001", "name": "Cash on Hand", "name_ar": "الخزينة", "account_type": "liquidity", "parent_code": "108"},
        {"code": "108002", "name": "Bank - EGP", "name_ar": "البنك - جنيه", "account_type": "liquidity", "parent_code": "108"},
        {"code": "108003", "name": "Bank - USD", "name_ar": "البنك - دولار", "account_type": "liquidity", "currency": "USD", "parent_code": "108"},
        
        # Class 2: Liabilities & Equity
        {"code": "2", "name": "Liabilities & Equity", "name_ar": "الخصوم وحقوق الملكية", "account_type": "view"},
        {"code": "201", "name": "Capital", "name_ar": "رأس المال", "account_type": "view", "parent_code": "2"},
        {"code": "201001", "name": "Paid-in Capital", "name_ar": "رأس المال المدفوع", "account_type": "regular", "parent_code": "201"},
        {"code": "204", "name": "Retained Earnings", "name_ar": "الأرباح المحتجزة", "account_type": "view", "parent_code": "2"},
        {"code": "204001", "name": "Accumulated Profit/Loss", "name_ar": "الأرباح/الخسائر المتراكمة", "account_type": "regular", "parent_code": "204"},
        {"code": "205", "name": "Accounts Payable", "name_ar": "الموردين", "account_type": "view", "parent_code": "2"},
        {"code": "205001", "name": "Trade Payables", "name_ar": "ذمم تجارية دائنة", "account_type": "payable", "reconcile": True, "parent_code": "205"},
        {"code": "206", "name": "Tax Authority", "name_ar": "مصلحة الضرائب", "account_type": "view", "parent_code": "2"},
        {"code": "206001", "name": "VAT Payable", "name_ar": "ضريبة القيمة المضافة المستحقة", "account_type": "regular", "parent_code": "206"},
        {"code": "206002", "name": "WHT Payable", "name_ar": "ضريبة الخصم من المنبع", "account_type": "regular", "parent_code": "206"},
        
        # Class 3: Expenses
        {"code": "3", "name": "Expenses", "name_ar": "المصروفات", "account_type": "view"},
        {"code": "301", "name": "Cost of Goods Sold", "name_ar": "تكلفة البضاعة المباعة", "account_type": "view", "parent_code": "3"},
        {"code": "301001", "name": "COGS - Products", "name_ar": "تكلفة المنتجات", "account_type": "regular", "parent_code": "301"},
        {"code": "302", "name": "G&A Expenses", "name_ar": "المصروفات العمومية والإدارية", "account_type": "view", "parent_code": "3"},
        {"code": "302001", "name": "Rent Expense", "name_ar": "مصروف الإيجار", "account_type": "regular", "parent_code": "302"},
        {"code": "302002", "name": "Utilities", "name_ar": "المرافق", "account_type": "regular", "parent_code": "302"},
        {"code": "303", "name": "Selling & Marketing", "name_ar": "مصروفات البيع والتسويق", "account_type": "view", "parent_code": "3"},
        {"code": "304", "name": "Salaries & Wages", "name_ar": "الرواتب والأجور", "account_type": "view", "parent_code": "3"},
        {"code": "304001", "name": "Salaries Expense", "name_ar": "مصروف المرتبات", "account_type": "regular", "parent_code": "304"},
        
        # Class 4: Revenues
        {"code": "4", "name": "Revenues", "name_ar": "الإيرادات", "account_type": "view"},
        {"code": "401", "name": "Sales Revenue", "name_ar": "إيرادات المبيعات", "account_type": "view", "parent_code": "4"},
        {"code": "401001", "name": "Product Sales", "name_ar": "مبيعات المنتجات", "account_type": "regular", "parent_code": "401"},
        {"code": "401002", "name": "Service Revenue", "name_ar": "إيرادات الخدمات", "account_type": "regular", "parent_code": "401"},
        {"code": "402", "name": "Other Income", "name_ar": "إيرادات أخرى", "account_type": "view", "parent_code": "4"},
        {"code": "402001", "name": "Interest Income", "name_ar": "إيرادات الفوائد", "account_type": "regular", "parent_code": "402"},
    ]
    
    # Create accounts with parent linking
    code_to_id = {}
    for acc_data in accounts:
        parent_code = acc_data.pop("parent_code", None)
        parent_id = code_to_id.get(parent_code) if parent_code else None
        
        account = schemas.AccountCreate(
            code=acc_data["code"],
            name=acc_data["name"],
            name_ar=acc_data.get("name_ar"),
            account_type=acc_data.get("account_type", "regular"),
            currency=acc_data.get("currency", "EGP"),
            reconcile=acc_data.get("reconcile", False),
            parent_id=parent_id
        )
        created = create_account(db, tenant_id, account)
        code_to_id[acc_data["code"]] = created.id
        # Check if parent exists (if provided)
        parent_id = None
        if "parent_code" in acc_data:
            parent = get_account_by_code(db, tenant_id, acc_data["parent_code"])
            if parent:
                parent_id = parent.id
            del acc_data["parent_code"]
            
        acc = schemas.AccountCreate(
            parent_id=parent_id,
            **acc_data
        )
        try:
             # Check if exists by code
            if not get_account_by_code(db, tenant_id, acc.code):
                create_account(db, tenant_id, acc)
        except Exception as e:
            print(f"Error seeding account {acc_data['code']}: {e}")

    return {"message": "Egyptian Chart of Accounts created", "count": len(accounts)}


def seed_taxes(db: Session, tenant_id: UUID):
    """Seed Egyptian standard tax rules"""
    # Check if already seeded
    existing = get_taxes(db, tenant_id)
    if existing:
        return {"message": "Taxes already exist", "count": len(existing)}
    
    taxes = [
        # VAT
        {"name": "VAT 14%", "name_ar": "ضريبة القيمة المضافة 14%", "amount": 14.0, "type_tax_use": "sale", "sequence": 10},
        {"name": "VAT 14% (Purchase)", "name_ar": "ضريبة القيمة المضافة 14% (مشتريات)", "amount": 14.0, "type_tax_use": "purchase", "sequence": 10},
        {"name": "VAT 0% (Export)", "name_ar": "ضريبة القيمة المضافة 0% (صادرات)", "amount": 0.0, "type_tax_use": "sale", "sequence": 10},
        {"name": "VAT Exempt", "name_ar": "معفى من الضريبة", "amount": 0.0, "type_tax_use": "none", "sequence": 10},
        
        # WHT (Negative = deducted from payment)
        {"name": "WHT 1% (Services)", "name_ar": "خصم 1% (خدمات)", "amount": -1.0, "type_tax_use": "purchase", "sequence": 20},
        {"name": "WHT 3% (Consultancy)", "name_ar": "خصم 3% (استشارات)", "amount": -3.0, "type_tax_use": "purchase", "sequence": 20},
        
        # Table Tax (applied before VAT)
        {"name": "Table Tax 5%", "name_ar": "ضريبة الجدول 5%", "amount": 5.0, "type_tax_use": "sale", "sequence": 5, "include_base_amount": True},
    ]
    
    count = 0
    for tax_data in taxes:
        try:
            tax = schemas.TaxCreate(**tax_data)
            create_tax(db, tenant_id, tax)
            count += 1
        except Exception as e:
            print(f"Error seeding tax {tax_data['name']}: {e}")
            
    return {"message": "Egyptian tax rules created", "count": count}



def ensure_default_account(db: Session, tenant_id: UUID, code: str, name: str, account_type: str):
    """
    Ensure a specific default account exists.
    Used for seeding journals (Bank, Cash) linked to accounts.
    """
    acc = get_account_by_code(db, tenant_id, code)
    if acc:
        return acc
        
    # Get parent if possible (first 3 chars)
    parent_code = code[:3]
    parent_id = None
    parent = get_account_by_code(db, tenant_id, parent_code)
    if parent:
        parent_id = parent.id
        
    print(f"Creating default account {code} - {name}")
    new_acc = schemas.AccountCreate(
        code=code,
        name=name,
        account_type=account_type,
        parent_id=parent_id,
        reconcile=(account_type in ['liquidity', 'receivable', 'payable']),
        currency="EGP"
    )
    return create_account(db, tenant_id, new_acc)


def seed_journals(db: Session, tenant_id: UUID):
    """Seed standard journals with default accounts"""
    existing = get_journals(db, tenant_id)
    existing_codes = {j.code for j in existing}
    
    # Mapping of journal code to account code
    journal_configs = [
        {"name": "Sales Journal", "name_ar": "يومية المبيعات", "code": "SAL", "journal_type": "sale"},
        {"name": "Purchase Journal", "name_ar": "يومية المشتريات", "code": "PUR", "journal_type": "purchase"},
        {"name": "Bank Journal", "name_ar": "يومية البنك", "code": "BNK", "journal_type": "bank", "acc_code": "108002", "acc_name": "Bank - EGP", "acc_type": "liquidity"},
        {"name": "Cash Journal", "name_ar": "يومية الخزينة", "code": "CSH", "journal_type": "cash", "acc_code": "108001", "acc_name": "Cash on Hand", "acc_type": "liquidity"},
        {"name": "Miscellaneous", "name_ar": "يومية متنوعة", "code": "MISC", "journal_type": "general"},
    ]
    
    count = 0
    for config in journal_configs:
        if config["code"] in existing_codes:
            continue
        try:
            acc_id = None
            if "acc_code" in config:
                # Ensure the linked account exists
                acc = ensure_default_account(db, tenant_id, config["acc_code"], config["acc_name"], config["acc_type"])
                acc_id = acc.id
                
            # Create Journal
            journal = schemas.JournalCreate(
                name=config["name"],
                journal_type=config["journal_type"],
                code=config["code"],
                default_debit_account_id=acc_id,
                default_credit_account_id=acc_id,
                currency="EGP"
            )
            create_journal(db, tenant_id, journal)
            count += 1
        except Exception as e:
            msg = f"Error seeding journal {config['name']}: {e}\n"
            print(msg)
            with open("c:/Users/Elsayed3d/Desktop/crm/backend/seed_debug.log", "a") as f:
                f.write(msg)
            
    return {"message": "Standard journals created", "count": count}


def seed_initial_data(db: Session, tenant_id: UUID):
    """
    Master function to seed all accounting data for a new tenant.
    Called when a new tenant/business is created.
    """
    print(f"Seeding accounting data for new tenant {tenant_id}...")
    
    # 1. Chart of Accounts
    seed_coa(db, tenant_id)
    
    # 2. Taxes
    seed_taxes(db, tenant_id)
    
    # 3. Journals (depends on Accounts)
    seed_journals(db, tenant_id)
    
    print(f"Accounting seeding completed for tenant {tenant_id}")
