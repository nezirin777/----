import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cgi_py.shop.item
from cgi_py.shop.item import item_detail_view

def dummy_print_html(template_name, context, cookies):
    print("print_html called with:", template_name)
    from sub_def.utils import _jinja_env
    template = _jinja_env.get_template(template_name)
    template.render(**context)
    print("Render successful!")

def dummy_error(msg):
    print("error() called with message:", msg)
    sys.exit(1)

import sub_def.utils
sub_def.utils.print_html = dummy_print_html
sub_def.utils.error = dummy_error

def main():
    FORM = {"item_id": "1"}
    session = {"username": "ねじりん"}
    
    # item.py 内のインポートされた関数を直接モック化！
    cgi_py.shop.item.load_user_full = lambda name, idx=None: {
        "name": "ねじりん",
        "shopname": "ぽっぽ屋",
        "money": 100000,
        "item": [10] + [0]*200
    }
    
    item_detail_view(FORM, session, [])

if __name__ == "__main__":
    main()
