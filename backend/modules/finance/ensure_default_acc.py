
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
