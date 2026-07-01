import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cgi_py.user.other
from cgi_py.user.other import other_action

def dummy_print_html(template_name, context, cookies):
    print("print_html called with:", template_name)
    print("Context:", context)
    from sub_def.utils import _jinja_env
    template = _jinja_env.get_template(template_name)
    template.render(**context)
    print("Render successful!")

def dummy_error(msg):
    print("error() called:", msg)
    sys.exit(1)

import sub_def.utils
sub_def.utils.print_html = dummy_print_html
sub_def.utils.error = dummy_error

def main():
    FORM = {"mode": "icon", "icon": "5"} # アイコンID=5に変更
    session = {"username": "ねじりん", "csrf_token": "dummy_token"}
    
    # file_ops をモック化
    cgi_py.user.other.load_users_index = lambda: [{"name": "ねじりん", "shopname": "ぽっぽ屋", "id": 1}]
    cgi_py.user.other.load_user_full = lambda name, idx=None: {
        "name": "ねじりん",
        "shopname": "ぽっぽ屋",
        "money": 100000,
        "id": 1,
        "icon": "1"
    }
    cgi_py.user.other.save_user_full = lambda name, data: print("save_user_full called with data:", data)
    
    print("Testing other_action (POST)...")
    other_action(FORM, session, [])

if __name__ == "__main__":
    main()
