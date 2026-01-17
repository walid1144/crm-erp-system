from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from typing import List
from sqlalchemy.orm import Session
from database import get_db
from modules.auth.dependencies import get_current_user
from . import schemas, crud, models
import shutil

router = APIRouter(tags=["Core"])

@router.post("/tenants/", response_model=schemas.TenantResponse)
def create_tenant(tenant: schemas.TenantCreate, db: Session = Depends(get_db)):
    return crud.create_tenant(db=db, name=tenant.name, plan=tenant.plan)

@router.get("/tenants/me", response_model=schemas.TenantResponse)
def read_current_tenant(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    return crud.get_tenant(db=db, tenant_id=current_user.tenant_id)

@router.post("/tenants/me/branding")
async def update_branding(
    name: str = None,
    color: str = None,
    file: UploadFile = File(None),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only admins can update branding")
    
    logo_url = None
    if file:
        file_location = f"static/logos/{current_user.tenant_id}_{file.filename}"
        with open(file_location, "wb+") as buffer:
            shutil.copyfileobj(file.file, buffer)
        logo_url = f"/static/logos/{current_user.tenant_id}_{file.filename}"
    
    return crud.update_tenant_branding(db=db, tenant_id=current_user.tenant_id, logo_url=logo_url, brand_color=color)

@router.get("/users/", response_model=List[schemas.UserResponse])
def read_users(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    return crud.get_users(db=db, tenant_id=current_user.tenant_id)

@router.post("/users/", response_model=schemas.UserResponse)
def create_user(user: schemas.UserCreate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "admin": 
         raise HTTPException(status_code=403, detail="Not authorized")
    return crud.create_user(db=db, tenant_id=current_user.tenant_id, email=user.email, password=user.password, role=user.role)

@router.post("/register", response_model=schemas.UserResponse)
def register_user(user: schemas.UserRegister, db: Session = Depends(get_db)):
    return crud.create_user(db=db, tenant_id=user.tenant_id, email=user.email, password=user.password, role="admin")

@router.delete("/users/{user_id}")
def delete_user(user_id: str, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "admin":
         raise HTTPException(status_code=403, detail="Not authorized")
    return crud.delete_user(db=db, user_id=user_id)

@router.put("/users/{user_id}/permissions", response_model=schemas.UserResponse)
def update_user_permissions(
    user_id: str,
    permissions_update: schemas.UserPermissionsUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update user permissions (admin only)"""
    # Check if current user is an admin
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Only admins can update permissions")
    
    # Get the target user
    target_user = db.query(models.User).filter(
        models.User.id == user_id,
        models.User.tenant_id == current_user.tenant_id
    ).first()
    
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Prevent removing admin status from self
    if str(target_user.id) == str(current_user.id) and permissions_update.is_admin == False:
        raise HTTPException(status_code=400, detail="Cannot remove your own admin status")
    
    # Update permissions
    if permissions_update.is_admin is not None:
        target_user.is_admin = permissions_update.is_admin
    
    if permissions_update.permissions is not None:
        target_user.permissions = permissions_update.permissions
    
    db.commit()
    db.refresh(target_user)
    return target_user

@router.get("/users/me", response_model=schemas.UserResponse)
def get_current_user_info(current_user: models.User = Depends(get_current_user)):
    """Get current user info including permissions"""
    return current_user

@router.delete("/tenants/me/reset-data")
def reset_tenant_data(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Reset all business data for the current tenant.
    """
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only admins can reset data")
    
    tenant_id = current_user.tenant_id
    deleted_counts = {}
    
    try:
        # Import all models
        from modules.crm.models import CRMContact, Note, CRMTask, CRMAppointment
        from modules.sales.models import SalesOrder, SalesOrderLine
        from modules.purchase.models import PurchaseOrder, PurchaseOrderLine
        from modules.finance.models import ERPTransaction, Invoice, InvoiceItem
        from modules.inventory.models import Product, ProductCategory, Warehouse, StockMove
        from modules.projects.models import Project, ProjectStage, ProjectTask
        from modules.hr.models import Employee, Department, JobPosition
        from modules.pos.models import POSSession, POSOrder, POSOrderLine
        
        # CORRECT ORDER: Delete child tables first, then parent tables
        # Deleting from "leaf" tables that don't have other tables depending on them
        
        # 1. CRM: Tasks, Appointments, Notes (depend on Contacts)
        deleted_counts['tasks'] = db.query(CRMTask).filter(CRMTask.tenant_id == tenant_id).delete(synchronize_session=False)
        deleted_counts['appointments'] = db.query(CRMAppointment).filter(CRMAppointment.tenant_id == tenant_id).delete(synchronize_session=False)
        deleted_counts['notes'] = db.query(Note).filter(Note.tenant_id == tenant_id).delete(synchronize_session=False)
        
        # 2. POS: Lines -> Orders -> Sessions
        session_ids = [s.id for s in db.query(POSSession.id).filter(POSSession.tenant_id == tenant_id).all()]
        if session_ids:
            order_ids = [o.id for o in db.query(POSOrder.id).filter(POSOrder.session_id.in_(session_ids)).all()]
            if order_ids:
                deleted_counts['pos_lines'] = db.query(POSOrderLine).filter(POSOrderLine.order_id.in_(order_ids)).delete(synchronize_session=False)
            deleted_counts['pos_orders'] = db.query(POSOrder).filter(POSOrder.session_id.in_(session_ids)).delete(synchronize_session=False)
        deleted_counts['pos_sessions'] = db.query(POSSession).filter(POSSession.tenant_id == tenant_id).delete(synchronize_session=False)
        
        # 3. Sales Order Lines (depend on Orders AND Products) - MUST be before Products
        deleted_counts['sales_lines'] = db.query(SalesOrderLine).filter(SalesOrderLine.tenant_id == tenant_id).delete(synchronize_session=False)
        
        # 4. Purchase Order Lines (depend on Orders AND Products) - MUST be before Products
        deleted_counts['purchase_lines'] = db.query(PurchaseOrderLine).filter(PurchaseOrderLine.tenant_id == tenant_id).delete(synchronize_session=False)
        
        # 5. Stock Moves (depend on Products and Warehouses) - MUST be before Products
        deleted_counts['stock_moves'] = db.query(StockMove).filter(StockMove.tenant_id == tenant_id).delete(synchronize_session=False)
        
        # 6. Now safe to delete Sales/Purchase Orders (depend on Contacts)
        deleted_counts['sales_orders'] = db.query(SalesOrder).filter(SalesOrder.tenant_id == tenant_id).delete(synchronize_session=False)
        deleted_counts['purchase_orders'] = db.query(PurchaseOrder).filter(PurchaseOrder.tenant_id == tenant_id).delete(synchronize_session=False)
        
        # 7. Invoice Items (depend on Invoices)
        invoice_ids = [i.id for i in db.query(Invoice.id).filter(Invoice.tenant_id == tenant_id).all()]
        if invoice_ids:
            deleted_counts['invoice_items'] = db.query(InvoiceItem).filter(InvoiceItem.invoice_id.in_(invoice_ids)).delete(synchronize_session=False)
        
        # 8. Invoices (depend on Contacts)
        deleted_counts['invoices'] = db.query(Invoice).filter(Invoice.tenant_id == tenant_id).delete(synchronize_session=False)
        
        # 9. Transactions
        deleted_counts['transactions'] = db.query(ERPTransaction).filter(ERPTransaction.tenant_id == tenant_id).delete(synchronize_session=False)
        
        # 10. Now safe to delete Products (nothing depends on them now)
        deleted_counts['products'] = db.query(Product).filter(Product.tenant_id == tenant_id).delete(synchronize_session=False)
        deleted_counts['categories'] = db.query(ProductCategory).filter(ProductCategory.tenant_id == tenant_id).delete(synchronize_session=False)
        deleted_counts['warehouses'] = db.query(Warehouse).filter(Warehouse.tenant_id == tenant_id).delete(synchronize_session=False)
        
        # 11. Projects: Tasks -> Stages -> Projects
        deleted_counts['project_tasks'] = db.query(ProjectTask).filter(ProjectTask.tenant_id == tenant_id).delete(synchronize_session=False)
        project_ids = [p.id for p in db.query(Project.id).filter(Project.tenant_id == tenant_id).all()]
        if project_ids:
            deleted_counts['stages'] = db.query(ProjectStage).filter(ProjectStage.project_id.in_(project_ids)).delete(synchronize_session=False)
        deleted_counts['projects'] = db.query(Project).filter(Project.tenant_id == tenant_id).delete(synchronize_session=False)
        
        # 12. HR
        deleted_counts['employees'] = db.query(Employee).filter(Employee.tenant_id == tenant_id).delete(synchronize_session=False)
        deleted_counts['positions'] = db.query(JobPosition).filter(JobPosition.tenant_id == tenant_id).delete(synchronize_session=False)
        deleted_counts['departments'] = db.query(Department).filter(Department.tenant_id == tenant_id).delete(synchronize_session=False)
        
        # 13. LAST: Contacts (Sales, Purchase, Invoices all reference this)
        deleted_counts['contacts'] = db.query(CRMContact).filter(CRMContact.tenant_id == tenant_id).delete(synchronize_session=False)
        
        db.commit()
        
        return {
            "message": "All business data has been reset successfully",
            "status": "success",
            "deleted": deleted_counts
        }
        
    except Exception as e:
        db.rollback()
        import traceback
        error_detail = f"{str(e)}\n{traceback.format_exc()}"
        print(f"Reset error: {error_detail}")  # Log to server console
        raise HTTPException(status_code=500, detail=f"Failed to reset data: {str(e)}")


