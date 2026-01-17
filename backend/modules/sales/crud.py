from sqlalchemy.orm import Session
from . import models, schemas
from uuid import UUID
from datetime import datetime

def get_orders(db: Session, tenant_id: UUID):
    return db.query(models.SalesOrder).filter(models.SalesOrder.tenant_id == tenant_id).order_by(models.SalesOrder.created_at.desc()).all()

def get_order(db: Session, order_id: str, tenant_id: UUID):
    return db.query(models.SalesOrder).filter(models.SalesOrder.id == order_id, models.SalesOrder.tenant_id == tenant_id).first()

def create_order(db: Session, order: schemas.SalesOrderCreate, tenant_id: UUID, user_id: UUID = None):
    # 1. Create Header
    db_order = models.SalesOrder(
        tenant_id=tenant_id,
        customer_id=order.customer_id,
        due_date=order.due_date,
        payment_status=order.payment_status, # Set explicit status
        created_by=user_id,  # Track who created the order
        name=f"SO-{UUID(int=0).hex[:8]}" # Placeholder, ideal would be a sequence
    )
    db.add(db_order)
    db.flush() # Get ID

    # 2. Create Lines & Calculate Total
    total = 0.0
    for line in order.lines:
        subtotal = line.quantity * line.price_unit
        total += subtotal
        db_line = models.SalesOrderLine(
            tenant_id=tenant_id,
            order_id=db_order.id,
            product_id=line.product_id,
            description=line.description,
            quantity=line.quantity,
            price_unit=line.price_unit,
            subtotal=subtotal
        )
        db.add(db_line)
    
    # 3. Update Header Total and Name (Simple sequence simulation)
    db_order.amount_total = total
    # Simple explicit sequence for demo purposes
    count = db.query(models.SalesOrder).count()
    db_order.name = f"SO{str(count + 1).zfill(4)}"

    db.commit()
    db.refresh(db_order)
    return db_order

def log_debug(msg):
    print(f"DEBUG_SALES: {datetime.now()}: {msg}")

def update_order_state(db: Session, order_id: str, state: str, tenant_id: UUID):
    db_order = get_order(db, order_id, tenant_id)
    log_debug(f"update_order_state for {order_id} to {state}. Current: {db_order.state if db_order else 'None'}")
    
    if db_order:
        # Integration: If confirming sale, deduct stock AND create COGS entry
        if state == "sale" and db_order.state != "sale":
             log_debug("Processing SALE confirmation...")
             from modules.inventory import crud as inv_crud
             pass
             from modules.inventory import schemas as inv_schemas
             from modules.finance.accounting_models import AccountMove, AccountMoveLine, AccountAccount
             from modules.inventory.models import Product
             from datetime import date, datetime
             
             # Get a warehouse (Pick first for MVP)
             warehouses = inv_crud.get_warehouses(db, tenant_id)
             print(f"DEBUG: Found {len(warehouses)} warehouses for tenant {tenant_id}")
             
             warehouse = warehouses[0] if warehouses else None
             total_cogs_amount = 0.0
             
             if warehouse:
                 wh_id = warehouse.id
                 for line in db_order.lines:
                     print(f"DEBUG: Processing line for product {line.product_id}, Qty {line.quantity}")
                     
                     # Get product cost for COGS calculation
                     product = db.query(Product).filter(Product.id == line.product_id).first()
                     if product and product.type == 'storable':
                         cost_amount = float(product.cost_price or 0) * float(line.quantity)
                         total_cogs_amount += cost_amount
                     
                     # Create Outgoing Move
                     move = inv_schemas.StockMoveCreate(
                         product_id=line.product_id,
                         warehouse_id=wh_id,
                         quantity=line.quantity,
                         type="out",
                         reference=db_order.name
                     )
                     inv_crud.create_stock_move(db, tenant_id, move)
                 
                 # --- CREATE COGS JOURNAL ENTRY ---
                 if total_cogs_amount > 0:
                     # Get COGS account (301001)
                     cogs_account = db.query(AccountAccount).filter(
                         AccountAccount.tenant_id == tenant_id,
                         AccountAccount.code == '301001'
                     ).first()
                     
                     # Get Warehouse-specific Inventory account (preferred) or fallback
                     inventory_account = None
                     if warehouse.account_id:
                         inventory_account = db.query(AccountAccount).filter(
                             AccountAccount.id == warehouse.account_id
                         ).first()
                     
                     if not inventory_account:
                         inventory_account = db.query(AccountAccount).filter(
                             AccountAccount.tenant_id == tenant_id,
                             AccountAccount.code == '105001'
                         ).first()
                     
                     if cogs_account and inventory_account:
                         # Generate COGS entry name
                         cogs_count = db.query(AccountMove).filter(
                             AccountMove.tenant_id == tenant_id,
                             AccountMove.ref.like('COGS-%')
                         ).count()
                         cogs_name = f"COGS/{str(cogs_count + 1).zfill(4)}"
                         
                         # Create the COGS journal entry
                         cogs_entry = AccountMove(
                             tenant_id=tenant_id,
                             name=cogs_name,
                             ref=f"COGS-{db_order.name}",
                             date=date.today(),
                             state='posted',
                             move_type='entry',  # General journal entry
                             partner_id=db_order.customer_id,
                             amount_total=total_cogs_amount,
                             currency='EGP'
                         )
                         db.add(cogs_entry)
                         db.flush()
                         
                         # 1. Debit COGS (expense increases)
                         debit_line = AccountMoveLine(
                             move_id=cogs_entry.id,
                             account_id=cogs_account.id,
                             partner_id=db_order.customer_id,
                             name=f"Cost of Goods Sold - {db_order.name}",
                             debit=total_cogs_amount,
                             credit=0.0,
                             balance=total_cogs_amount,
                             date=date.today()
                         )
                         db.add(debit_line)
                         
                         # 2. Credit Warehouse Inventory (asset decreases)
                         credit_line = AccountMoveLine(
                             move_id=cogs_entry.id,
                             account_id=inventory_account.id,
                             partner_id=db_order.customer_id,
                             name=f"Inventory Out - {db_order.name}",
                             debit=0.0,
                             credit=total_cogs_amount,
                             balance=-total_cogs_amount,
                             date=date.today()
                         )
                         db.add(credit_line)
                         
                         print(f"DEBUG: Created COGS entry {cogs_name} for amount {total_cogs_amount}")
             else:
                 print("DEBUG: No warehouses found! Skipping stock deduction and COGS.")

        db_order.state = state
        db.commit()
        db.refresh(db_order)
    return db_order

def update_order(db: Session, order_id: str, updates: schemas.SalesOrderUpdate, tenant_id: UUID):
    db_order = get_order(db, order_id, tenant_id)
    if not db_order:
        return None
    
    # Update fields if provided
    if updates.customer_id is not None:
        db_order.customer_id = updates.customer_id
    if updates.state is not None:
        db_order.state = updates.state
    if updates.payment_status is not None:
        db_order.payment_status = updates.payment_status
    if updates.due_date is not None:
        db_order.due_date = updates.due_date
    if updates.amount_paid is not None:
        db_order.amount_paid = updates.amount_paid
    
    db.commit()
    db.refresh(db_order)
    return db_order

def create_invoice_from_order(db: Session, order_id: str, tenant_id: UUID, user_id: UUID):
    from modules.finance import accounting_crud as acc_crud
    from modules.finance import accounting_schemas as acc_schemas
    from datetime import date
    
    # 1. Get Order
    order = get_order(db, order_id, tenant_id)
    if not order:
        raise ValueError("Order not found")
        
    # 2. Determine Accounts with Auto-Seeding
    def get_accounts_safe():
        receivable = acc_crud.get_account_by_code(db, tenant_id, "106001")
        revenue = acc_crud.get_account_by_code(db, tenant_id, "401001")
        return receivable, revenue

    
    # Try to find specific client sub-account first (use linked account)
    from modules.finance.accounting_models import AccountAccount
    
    receivable_acc = None
    if order.customer and order.customer.receivable_account_id:
        # Use customer's linked receivable account directly
        receivable_acc = db.query(AccountAccount).filter(
            AccountAccount.id == order.customer.receivable_account_id
        ).first()
        
    receivable_acc_generic, revenue_acc = get_accounts_safe()
    
    # Self-Healing: Seed if missing
    if not receivable_acc_generic or not revenue_acc:
        print(f"DEBUG: Missing accounts for tenant {tenant_id}. Auto-seeding...")
        acc_crud.seed_coa(db, tenant_id)
        receivable_acc_generic, revenue_acc = get_accounts_safe()
        
    # Fallback to generic receivable if customer doesn't have linked account
    if not receivable_acc:
        receivable_acc = receivable_acc_generic
        
    if not receivable_acc:
        raise ValueError("Receivable account (106001) not found even after seeding.")
    if not revenue_acc:
        raise ValueError("Revenue account (401001) not found even after seeding.")
        
    # 3. Prepare Lines
    move_lines = []
    
    for line in order.lines:
        amount = line.quantity * line.price_unit
        
        # Credit Revenue
        move_lines.append(acc_schemas.MoveLineCreate(
            account_id=revenue_acc.id,
            partner_id=order.customer_id,
            name=f"{line.product.name if line.product else 'Product'} (Qty: {line.quantity})",
            debit=0.0,
            credit=amount,
            quantity=line.quantity,
            price_unit=line.price_unit
        ))
        
        # Debit Receivable
        move_lines.append(acc_schemas.MoveLineCreate(
            account_id=receivable_acc.id,
            partner_id=order.customer_id,
            name=f"Invoice for {order.name}",
            debit=amount,
            credit=0.0
        ))
        
    # 4. Create Move
    move_create = acc_schemas.MoveCreate(
        ref=order.name,
        date=date.today(),
        move_type="out_invoice",
        partner_id=order.customer_id,
        lines=move_lines
    )
    
    move = acc_crud.create_move(db, tenant_id, move_create)
    
    # 5. Post the journal entry to make it official in the General Ledger
    acc_crud.post_move(db, tenant_id, move.id)
    
    # 6. Update Order Invoice Status
    order.invoice_status = "invoiced"
    db.commit()
    db.refresh(order)
    
    return move
