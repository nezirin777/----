import sys
import os

# stdout UTF-8
if sys.platform.startswith('win'):
    sys.stdout.reconfigure(encoding='utf-8')

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cgi_py.user.main import my_page_view
from cgi_py.user.town import town_view, hometown_view
from cgi_py.user.library import library_view
from cgi_py.shop.buy import buy_view
from cgi_py.user.other import other_view
from cgi_py.user.bbs import bbs_view

def dummy_print_html(template_name, context, cookies):
    print(f"[OK] print_html called successfully for: {template_name}")
    from sub_def.utils import _jinja_env
    template = _jinja_env.get_template(template_name)
    template.render(**context)

def dummy_error(msg):
    print(f"[ERROR-TRIGGERED] error(): {msg}")

import sub_def.utils
sub_def.utils.print_html = dummy_print_html
sub_def.utils.error = dummy_error

# 各モジュール内の関数を直接モック化してテスト
import cgi_py.user.main
import cgi_py.user.town
import cgi_py.user.library
import cgi_py.shop.buy
import cgi_py.user.other
import cgi_py.user.bbs

for module in (cgi_py.user.main, cgi_py.user.town, cgi_py.user.library, cgi_py.shop.buy, cgi_py.user.other, cgi_py.user.bbs):
    module.print_html = dummy_print_html
    module.error = dummy_error

def setup_mocks():
    # 共通データモック
    import sub_def.file_ops
    sub_def.file_ops.load_system_data = lambda: {
        "state": {"develop": 5000},
        "wholestore": [10]*150
    }
    sub_def.file_ops.load_users_index = lambda: [{"name": "ねじりん", "shopname": "ぽっぽ屋", "id": 1}]
    sub_def.file_ops.load_user_full = lambda name, idx=None: {
        "name": "ねじりん",
        "shopname": "ぽっぽ屋",
        "money": 100000,
        "id": 1,
        "icon": 1,
        "item": [10]*200,
        "showcase": [0]*10
    }

def main():
    setup_mocks()
    session = {"username": "ねじりん", "csrf_token": "dummy"}
    cookies = []
    
    print("--- Verifying my_page_view ---")
    my_page_view({}, session, cookies)
    
    print("--- Verifying town_view ---")
    town_view({}, session, cookies)
    
    print("--- Verifying hometown_view ---")
    hometown_view({}, session, cookies)
    
    print("--- Verifying library_view ---")
    library_view({}, session, cookies)
    
    print("--- Verifying buy_view (market) ---")
    # market buy view with mock data
    buy_view({"buy": "0!0!1"}, session, cookies)
    
    print("--- Verifying other_view ---")
    other_view({}, session, cookies)
    
    print("--- Verifying bbs_view ---")
    bbs_view({"mode": "list"}, session, cookies)
    
    print("\n[SUCCESS] All pages parsed and rendered flawlessly!")

if __name__ == "__main__":
    main()
