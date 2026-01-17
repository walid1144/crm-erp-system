import sys
import os
sys.path.append(os.getcwd())
from database import SessionLocal
from modules.core.models import User

db = SessionLocal()
user = db.query(User).filter(User.email == "debug_pay@test.com").first()
if user:
    print(f"User found: {user.email}, ID: {user.id}, Tenant: {user.tenant_id}")
    # Check password hash (optional, just presence)
else:
    print("User 'browser@test.com' not found!")
