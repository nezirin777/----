import os
import sys
import json
import time
import traceback

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sub_def.file_ops import load_users_index
from sub_def.crypto import create_session_cookie

def main():
    users = load_users_index()
    if not users:
        print("No users found")
        return
    username = users[0]["name"]
    print(f"Simulating session for user: {username}")

    cookie_header = create_session_cookie(username)
    cookie_value = cookie_header.split("Set-Cookie: ", 1)[1].split(";", 1)[0].strip()
    
    # 環境変数をセットして action.py を実行
    os.environ['REQUEST_METHOD'] = 'GET'
    os.environ['QUERY_STRING'] = 'mode=my_page'
    os.environ['HTTP_COOKIE'] = cookie_value
    
    print("--- Executing action.py ---")
    try:
        import action
        action.main()
    except SystemExit as se:
        print(f"\n[SystemExit] exit code: {se.code}")
    except Exception as e:
        print(f"\n[Exception] {e}")
        traceback.print_exc()

if __name__ == "__main__":
    main()
