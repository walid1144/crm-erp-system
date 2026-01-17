import urllib.request
import json
import time

API_URL = "http://localhost:8000"

def run_test():

    print("=== HTTP Signup Debugger ===")
    
    # 1. Create Tenant
    print("\n1. Requesting Create Tenant...")
    tenant_payload = {
        "name": f"HttpDebug_{int(time.time())}",
        "plan": "pro"
    }
    
    try:
        req = urllib.request.Request(
            f"{API_URL}/tenants/",
            data=json.dumps(tenant_payload).encode('utf-8'),
            headers={'Content-Type': 'application/json'}
        )
        with urllib.request.urlopen(req) as response:
            body = response.read().decode('utf-8')
            if response.status != 200:
                print(f"❌ Tenant Creation Failed: {response.status} - {body}")
                return
            print(f"Response Body: {body}")
            tenant = json.loads(body)
            # Check keys
            if 'id' not in tenant:
                print(f"❌ Missing 'id' in response: {tenant.keys()}")
                return
            
            print(f"✅ Tenant Created: {tenant['id']}")
            tenant_id = tenant['id']
            
    except urllib.error.HTTPError as e:
        print(f"❌ Tenant Creation Error: {e.code} - {e.read().decode('utf-8')}")
        return
    except Exception as e:
        print(f"❌ Connection Error: {e}")
        return

    # 2. Register User
    print("\n2. Requesting Register User...")
    user_payload = {
        "tenant_id": tenant_id,
        "email": f"debug_{int(time.time())}@test.com",
        "password": "password123"
    }
    
    try:
        req = urllib.request.Request(
            f"{API_URL}/register",
            data=json.dumps(user_payload).encode('utf-8'),
            headers={'Content-Type': 'application/json'}
        )
        with urllib.request.urlopen(req) as response:
            if response.status != 200:
                print(f"❌ User Registration Failed: {response.status}")
                return
            user = json.loads(response.read().decode('utf-8'))
            print(f"✅ User Created: {user['email']}")
            
    except urllib.error.HTTPError as e:
        print(f"❌ User Registration Error: {e.code}")
        print(f"Response Body: {e.read().decode('utf-8')}")
    except Exception as e:
        print(f"❌ Connection Error (User): {e}")

if __name__ == "__main__":
    run_test()
