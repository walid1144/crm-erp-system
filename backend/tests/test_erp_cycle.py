"""
Full ERP Cycle Verification Script
Verifies:
1. Dynamic Account Creation (Warehouse, Customer, Vendor)
2. Purchase Flow (Stock + GL: Dr Inventory / Cr AP)
3. Sales Flow (Stock + GL: Dr COGS / Cr Inventory + Dr AR / Cr Revenue)
"""
import sys
import time
sys.path.insert(0, '.')

from database import get_db
import models  # Ensure all models are loaded
from modules.core.models import User, Tenant
from modules.inventory import crud as inv_crud
from modules.inventory import schemas as inv_schemas
from modules.crm import crud as crm_crud
from modules.purchase import crud as pur_crud
from modules.purchase import schemas as pur_schemas
from modules.sales import crud as sale_crud
from modules.sales import schemas as sale_schemas
from modules.finance.accounting_models import AccountAccount, AccountMove, AccountMoveLine

db = next(get_db())

# 1. Setup Tenant & User
user = db.query(User).filter(User.email == 'saleh@saleh.com').first()
tenant_id = user.tenant_id
print(f"Testing with Tenant: {tenant_id}")

# 2. Create Warehouse (Expect Dynamic Account)
wh_name = f"WH_TEST_{int(time.time())}"
wh_data = inv_schemas.WarehouseCreate(name=wh_name, code=f"W{int(time.time())%1000}")
wh = inv_crud.create_warehouse(db, tenant_id, wh_data)
print(f"\\n[1] Created Warehouse: {wh.name}")

# Verify Account
wh_acc = db.query(AccountAccount).filter(AccountAccount.id == wh.account_id).first()
if wh_acc and wh_acc.code.startswith('105'):
    print(f"    ✅ Dynamic Account Created: {wh_acc.code} - {wh_acc.name}")
else:
    print(f"    ❌ FAILED: No Inventory Account created! {wh.account_id}")

# 3. Create Vendor (Expect Dynamic Account)
ven_name = f"Vendor_{int(time.time())}"
ven = crm_crud.create_crm_contact(
    db, tenant_id, name=ven_name, contact_type='vendor', 
    email=f"v{int(time.time())}@test.com"
)
print(f"\\n[2] Created Vendor: {ven.name}")

# Verify Account
ven_acc = db.query(AccountAccount).filter(AccountAccount.id == ven.payable_account_id).first()
if ven_acc and ven_acc.code.startswith('205'):
    print(f"    ✅ Dynamic Account Created: {ven_acc.code} - {ven_acc.name}")
else:
    print(f"    ❌ FAILED: No Payable Account created!")

# 4. Create Product
prod_name = f"Prod_{int(time.time())}"
prod_data = inv_schemas.ProductCreate(
    name=prod_name, type="storable", sale_price=200.0, cost_price=100.0, 
    sku=f"SKU{int(time.time())}"
)
prod = inv_crud.create_product(db, tenant_id, prod_data)
print(f"\\n[3] Created Product: {prod.name} (Cost: 100.0)")

# 5. Purchase Flow
po_data = pur_schemas.PurchaseOrderCreate(
    vendor_id=ven.id,
    expected_date=None,
    lines=[
        pur_schemas.PurchaseOrderLineCreate(product_id=prod.id, quantity=10, price_unit=100.0)
    ]
)
po = pur_crud.create_order(db, po_data, tenant_id)
print(f"\\n[4] Created PO: {po.name} (Qty: 10, Price: 100)")

# Confirm PO
updated_po = pur_crud.update_order_state(db, po.id, "purchase", tenant_id)
print(f"    Confirming PO...")

# Verify Journal Entry (Inventory / AP)
# Find the Bill (AccountMove)
bill_id = updated_po.bill_id
if bill_id:
    bill = db.query(AccountMove).filter(AccountMove.id == bill_id).first()
    print(f"    ✅ Vendor Bill Created: {bill.name}")
    
    # Check Lines
    lines = db.query(AccountMoveLine).filter(AccountMoveLine.move_id == bill_id).all()
    has_inventory_debit = False
    has_payable_credit = False
    
    for line in lines:
        acc = db.query(AccountAccount).filter(AccountAccount.id == line.account_id).first()
        print(f"      Line: {acc.name} ({acc.code}) | Debit: {line.debit} | Credit: {line.credit}")
        if acc.id == wh_acc.id and line.debit == 1000.0:
            has_inventory_debit = True
        if acc.id == ven_acc.id and line.credit == 1000.0:
            has_payable_credit = True
            
    if has_inventory_debit and has_payable_credit:
        print("    ✅ GL Entry Verified: Dr Inventory / Cr AP")
    else:
        print("    ❌ GL Entry INCORRECT")
else:
    print("    ❌ FAILED: No Vendor Bill created")

# 6. Sales Flow
cust_name = f"Cust_{int(time.time())}"
cust = crm_crud.create_crm_contact(
    db, tenant_id, name=cust_name, contact_type='customer',
    email=f"c{int(time.time())}@test.com"
)
print(f"\\n[5] Created Customer: {cust.name}")

# Create SO
so_data = sale_schemas.SalesOrderCreate(
    customer_id=cust.id,
    lines=[
        sale_schemas.SalesOrderLineCreate(product_id=prod.id, quantity=5, price_unit=200.0)
    ]
)
so = sale_crud.create_order(db, so_data, tenant_id)
print(f"\\n[6] Created SO: {so.name} (Qty: 5, Price: 200)")

# Confirm SO
so = sale_crud.update_order_state(db, so.id, "sale", tenant_id)
print(f"    Confirmed SO...")

# Verify COGS Entry
# We verify by checking latest journal entry for this reference
cogs_moves = db.query(AccountMove).filter(
    AccountMove.ref == so.name,
    AccountMove.move_type == 'entry' # JE
).all()

cogs_verified = False
for move in cogs_moves:
    lines = db.query(AccountMoveLine).filter(AccountMoveLine.move_id == move.id).all()
    has_cogs_debit = False
    has_inv_credit = False
    for line in lines:
        acc = db.query(AccountAccount).filter(AccountAccount.id == line.account_id).first()
        if acc.code == '301001' and line.debit == 500.0: # 5 * 100 cost
            has_cogs_debit = True
        if acc.id == wh_acc.id and line.credit == 500.0:
            has_inv_credit = True
            
    if has_cogs_debit and has_inv_credit:
        print(f"    ✅ COGS Entry Verified: Dr COGS / Cr Inventory (Amount: 500.0)")
        cogs_verified = True

if not cogs_verified:
    print("    ❌ FAILED: No correct COGS entry found")

# Create Invoice (Revenue)
inv = sale_crud.create_invoice_from_order(db, so.id, tenant_id, user.id)
if inv:
    print(f"    ✅ Customer Invoice Created: {inv.name}")
    # Verify Lines
    lines = db.query(AccountMoveLine).filter(AccountMoveLine.move_id == inv.id).all()
    has_ar_debit = False
    has_rev_credit = False
    
    cust_acc = db.query(AccountAccount).filter(AccountAccount.id == cust.receivable_account_id).first()
    
    for line in lines:
        acc = db.query(AccountAccount).filter(AccountAccount.id == line.account_id).first()
        print(f"      Line: {acc.name} ({acc.code}) | Debit: {line.debit} | Credit: {line.credit}")
        if acc.id == cust_acc.id and line.debit == 1000.0:
            has_ar_debit = True
        if acc.code.startswith('401') and line.credit == 1000.0: # Revenue
            has_rev_credit = True
            
    if has_ar_debit and has_rev_credit:
        print("    ✅ Revenue Entry Verified: Dr AR / Cr Revenue")
    else:
        print("    ❌ Revenue Entry INCORRECT")

else:
    print("    ❌ FAILED: Could not create invoice")

print("\\n=== END SIMULATION ===")
