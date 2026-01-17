"""
Full trace of vendor payments - with flush for immediate output
"""
import sys
sys.path.insert(0, 'c:/Users/Elsayed3d/Desktop/crm/backend')

from database import SessionLocal
from modules.finance.accounting_models import AccountMove, AccountMoveLine, AccountAccount
from modules.core.models import Tenant

def main():
    db = SessionLocal()
    try:
        tenant = db.query(Tenant).filter(Tenant.name.ilike("%final%")).first()
        if not tenant:
            print("Tenant not found!", flush=True)
            return
        
        print(f"Tenant: {tenant.name}", flush=True)
        print("", flush=True)
        
        # Get q_vendor account (205002)
        q_vendor = db.query(AccountAccount).filter(
            AccountAccount.tenant_id == tenant.id,
            AccountAccount.code == "205002"
        ).first()
        
        if not q_vendor:
            print("Account 205002 (q_vendor) not found!", flush=True)
            return
        
        print(f"Account: {q_vendor.code} - {q_vendor.name}", flush=True)
        print("-" * 80, flush=True)
        
        # Get all lines for this account
        lines = db.query(AccountMoveLine).filter(
            AccountMoveLine.account_id == q_vendor.id
        ).all()
        
        print(f"Found {len(lines)} journal entry lines", flush=True)
        print("-" * 80, flush=True)
        
        total_dr = 0
        total_cr = 0
        
        for i, line in enumerate(lines):
            move = db.query(AccountMove).filter(AccountMove.id == line.move_id).first()
            if move:
                dr = float(line.debit or 0)
                cr = float(line.credit or 0)
                total_dr += dr
                total_cr += cr
                
                print(f"[{i+1}] {move.date} | {move.name} | {move.move_type} | {move.state}", flush=True)
                print(f"    Dr: {dr:,.2f} | Cr: {cr:,.2f} | {(line.name or 'N/A')[:40]}", flush=True)
        
        print("-" * 80, flush=True)
        print(f"TOTAL: Dr={total_dr:,.2f} | Cr={total_cr:,.2f} | Net={total_dr - total_cr:,.2f}", flush=True)
        print(f"Expected: 25k bill (Cr) - 10k pmt (Dr) - 15k pmt (Dr) = 0", flush=True)
        
    finally:
        db.close()

if __name__ == "__main__":
    main()
