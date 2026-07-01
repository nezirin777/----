import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cgi_py.user.bbs
from cgi_py.user.bbs import bbs_view

def dummy_print_html(template_name, context, cookies):
    print("print_html called with:", template_name)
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
    # データをモック化
    cgi_py.user.bbs.load_bbs_data = lambda p, l: {
        "next_id": 10,
        "posts": [
            {"no": 1, "reno": 0, "lx": 0, "sub": "テストスレ", "town": "ぽっぽ屋", "name": "ねじりん", "msg": "ハロー", "t": 1000, "oya": 1, "sml": 1}
        ]
    }
    
    FORM = {"mode": "msgview", "no": "1"}
    session = {"username": "ねじりん"}
    bbs_view(FORM, session, [])

if __name__ == "__main__":
    main()
