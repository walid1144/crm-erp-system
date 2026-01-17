import sys
import time
sys.path.insert(0, '.')

from database import get_db
import models # Load all models
from modules.core import crud as core_crud
from modules.finance import accounting_crud
from modules.finance.accounting_models import AccountAccount, AccountTax, AccountJournal

db = next(get_db())

# 1. Create New Tenant
tenant_name = f"AutoTest_{int(time.time())}"
print(f"Creating new tenant: {tenant_name}...")

try:
    new_tenant = core_crud.create_tenant(db, tenant_name, "pro")
    print(f"✅ Tenant Created: {new_tenant.id}")
except Exception as e:
    print(f"❌ Failed to create tenant: {e}")
    sys.exit(1)

tenant_id = new_tenant.id

# 1.5 Create User (Simulate Signup)
print("\nCreating Admin User...")
try:
    admin_user = core_crud.create_user(
        db, 
        tenant_id=tenant_id, 
        email=f"admin_{int(time.time())}@test.com", 
        password="password123"
    )
    print(f"✅ User Created: {admin_user.email}")
except Exception as e:
    print(f"❌ Failed to create user: {e}")
    # Don't exit, verify seeding anyway


# 2. Verify COA
print("\nVerifying Chart of Accounts...")
accounts = accounting_crud.get_accounts(db, tenant_id)
if len(accounts) > 10:
    print(f"✅ COA Populated: {len(accounts)} accounts found.")
    # Check specific accounts
    inventory = accounting_crud.get_account_by_code(db, tenant_id, "105001")
    if inventory:
        print(f"  - Inventory Account (105001): Found")
    else:
        print(f"  ❌ Inventory Account (105001): Missing")
else:
    print(f"❌ COA Creation Failed! Only {len(accounts)} accounts found.")

# 3. Verify Taxes
print("\nVerifying Taxes...")
taxes = accounting_crud.get_taxes(db, tenant_id)
if len(taxes) > 0:
    print(f"✅ Taxes Populated: {len(taxes)} taxes found.")
else:
    print(f"❌ Tax Creation Failed!")

# 4. Verify Journals
print("\nVerifying Journals...")
journals = accounting_crud.get_journals(db, tenant_id)
if len(journals) > 0:
    print(f"✅ Journals Populated: {len(journals)} journals found.")
    # Verify linking
    sales_journal = next((j for j in journals if j.code == 'SAL'), None)
    if sales_journal:
        print(f"  - Sales Journal: Found")
    else:
        print(f"  ❌ Sales Journal: Missing")
        
    bank_journal = next((j for j in journals if j.code == 'BNK'), None)
    if bank_journal and bank_journal.default_debit_account_id:
        print(f"  - Bank Journal Linked to Account: Yes")
    else:
        print(f"  ❌ Bank Journal Linking: Failed")
else:
    print(f"❌ Journal Creation Failed!")

print("\n=== Test Complete ===")
