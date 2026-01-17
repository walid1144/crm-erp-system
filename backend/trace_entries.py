"""
Direct Database Query: Account Summary for a specific tenant
"""
import sys
sys.path.insert(0, 'c:/Users/Elsayed3d/Desktop/crm/backend')

from database import SessionLocal
from modules.finance.accounting_models import AccountMove, AccountMoveLine, AccountAccount
from modules.core.models import Tenant

def main():
    db = SessionLocal()
    try:
        # Find the "final" tenant (from the screenshot sidebar)
        tenant = db.query(Tenant).filter(Tenant.name.ilike("%final%")).first()
        if not tenant:
            print("Tenant 'final' not found!")
            # List all tenants
            tenants = db.query(Tenant).all()
            print("Available tenants:")
            for t in tenants:
                print(f"  - {t.name} ({t.id})")
            return
        
        print(f"Tenant: {tenant.name} ({tenant.id})")
        print()
        
        # Get all posted moves for this tenant
        moves = db.query(AccountMove).filter(
            AccountMove.tenant_id == tenant.id,
            AccountMove.state == "posted"
        ).all()
        
        accounts_summary = {}
        
        for move in moves:
            lines = db.query(AccountMoveLine).filter(AccountMoveLine.move_id == move.id).all()
            
            for line in lines:
                account = db.query(AccountAccount).filter(AccountAccount.id == line.account_id).first()
                acc_code = account.code if account else "N/A"
                acc_name = (account.name or "")[:25] if account else "N/A"
                acc_type = account.account_type if account else "N/A"
                
                dr = float(line.debit or 0)
                cr = float(line.credit or 0)
                
                if acc_code not in accounts_summary:
                    accounts_summary[acc_code] = {'name': acc_name, 'type': acc_type, 'debit': 0, 'credit': 0}
                accounts_summary[acc_code]['debit'] += dr
                accounts_summary[acc_code]['credit'] += cr
        
        # Summary
        print("ACCOUNT SUMMARY")
        print("Code       | Type         | Name                      | Total Dr     | Total Cr     | Net")
        print("-" * 100)
        
        for code in sorted(accounts_summary.keys()):
            data = accounts_summary[code]
            net = data['debit'] - data['credit']
            print(f"{code:<10} | {data['type']:<12} | {data['name']:<25} | {data['debit']:>12.2f} | {data['credit']:>12.2f} | {net:>12.2f}")
        
        total_dr = sum(d['debit'] for d in accounts_summary.values())
        total_cr = sum(d['credit'] for d in accounts_summary.values())
        print("-" * 100)
        print(f"TOTAL      |              |                           | {total_dr:>12.2f} | {total_cr:>12.2f} | {total_dr - total_cr:>12.2f}")
        
    finally:
        db.close()

if __name__ == "__main__":
    main()
