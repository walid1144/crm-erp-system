from sqlalchemy.orm import Session
from .models import Tenant, User
from modules.auth.utils import get_password_hash

def create_tenant(db: Session, name: str, plan: str = "basic"):
    db_tenant = Tenant(name=name, plan=plan)
    db.add(db_tenant)
    db.commit()
    db.refresh(db_tenant)
    
    # Auto-seed Accounting Data (COA, Taxes, Journals)
    try:
        from modules.finance import accounting_crud
        accounting_crud.seed_initial_data(db, db_tenant.id)
    except Exception as e:
        print(f"Error auto-seeding accounting data for tenant {db_tenant.id}: {e}")
        
    return db_tenant

def update_tenant_branding(db: Session, tenant_id, logo_url: str = None, brand_color: str = None):
    db_tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if db_tenant:
        if logo_url:
            db_tenant.logo_url = logo_url
        if brand_color:
            db_tenant.brand_color = brand_color
        db.commit()
        db.refresh(db_tenant)
    return db_tenant

def get_tenant(db: Session, tenant_id):
    return db.query(Tenant).filter(Tenant.id == tenant_id).first()

def create_user(db: Session, tenant_id, email: str, password: str, role: str = "admin"):
    hashed_password = get_password_hash(password)
    db_user = User(tenant_id=tenant_id, email=email, password_hash=hashed_password, role=role)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def get_users(db: Session, tenant_id):
    return db.query(User).filter(User.tenant_id == tenant_id).all()

def delete_user(db: Session, user_id: str):
    db_user = db.query(User).filter(User.id == user_id).first()
    if db_user:
        db.delete(db_user)
        db.commit()
    return db_user
