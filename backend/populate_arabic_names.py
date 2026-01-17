"""
Populate Arabic names for accounts in the Chart of Accounts
"""
import sys
sys.path.insert(0, 'c:/Users/Elsayed3d/Desktop/crm/backend')

import models
from database import SessionLocal
from modules.finance.accounting_models import AccountAccount
from modules.core.models import Tenant

# Arabic translations for common accounts
ACCOUNT_TRANSLATIONS = {
    # Assets (1xx)
    "101": "النقدية",
    "10101": "النقدية",
    "101001": "النقدية بالبنك",
    "102": "البنوك",
    "103": "الذمم المدينة",
    "104": "المخزون",
    "105": "المخزون",
    "105003": "المخزون",
    "106": "حسابات القبض",
    "106001": "حسابات القبض التجارية",
    "106002": "حسابات القبض - العملاء",
    "106003": "حسابات القبض - أخرى",
    "107": "مصاريف مدفوعة مقدماً",
    "108": "النقدية والبنوك",
    "108001": "النقدية بالصندوق",
    "108002": "البنك - جنيه مصري",
    
    # Common names
    "Trade Receivables": "حسابات القبض التجارية",
    "Cash on Hand": "النقدية بالصندوق",
    "Bank - EGP": "البنك - جنيه مصري",
    "Inventory": "المخزون",
    
    # Liabilities (2xx)
    "201": "الذمم الدائنة",
    "202": "القروض قصيرة الأجل",
    "203": "مصاريف مستحقة",
    "204": "رأس المال",
    "205": "حسابات الدفع",
    "205001": "حسابات الدفع التجارية",
    "205002": "حسابات الدفع - الموردين",
    
    "Trade Payables": "حسابات الدفع التجارية",
    "Accounts Payable": "حسابات الدفع",
    
    # Equity (2xx continued)
    "206": "حقوق الملكية",
    
    # Expenses (3xx)
    "301": "تكلفة البضاعة المباعة",
    "301001": "تكلفة البضاعة المباعة",
    "302": "مصاريف التشغيل",
    "303": "مصاريف إدارية",
    "304": "مصاريف أخرى",
    
    "Cost of Goods Sold": "تكلفة البضاعة المباعة",
    "COGS": "تكلفة البضاعة المباعة",
    
    # Revenue (4xx)
    "401": "إيرادات المبيعات",
    "401001": "إيرادات المبيعات",
    "402": "إيرادات أخرى",
    
    "Product Sales": "إيرادات المبيعات",
    "Sales Revenue": "إيرادات المبيعات",
}

def main():
    db = SessionLocal()
    try:
        # Get all tenants
        tenants = db.query(Tenant).all()
        
        for tenant in tenants:
            print(f"\nProcessing tenant: {tenant.name}")
            
            # Get all accounts for this tenant
            accounts = db.query(AccountAccount).filter(
                AccountAccount.tenant_id == tenant.id
            ).all()
            
            updated = 0
            for acc in accounts:
                if acc.name_ar:
                    continue  # Skip if already has Arabic name
                
                # Try to match by code first
                arabic_name = ACCOUNT_TRANSLATIONS.get(acc.code)
                
                # If not found, try by name
                if not arabic_name:
                    for eng_name, ar_name in ACCOUNT_TRANSLATIONS.items():
                        if eng_name.lower() in acc.name.lower():
                            arabic_name = ar_name
                            break
                
                if arabic_name:
                    acc.name_ar = arabic_name
                    print(f"  Updated {acc.code} {acc.name} -> {arabic_name}")
                    updated += 1
            
            db.commit()
            print(f"  Updated {updated} accounts")
        
        print("\nDone!")
        
    except Exception as e:
        db.rollback()
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    main()
