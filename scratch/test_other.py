import sys
import os

# パス追加
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cgi_py.user.other import other_view

def dummy_print_html(template_name, context, cookies):
    print("print_html called with:", template_name)
    print("Context:", context)

def dummy_error(msg):
    print("error() called with message:", msg)
    sys.exit(1)

def dummy_redirect(url, cookies=None):
    print("redirect() called to:", url)
    sys.exit(0)

# utils のモック化
import sub_def.utils
sub_def.utils.print_html = dummy_print_html
sub_def.utils.error = dummy_error
sub_def.utils.redirect = dummy_redirect

def main():
    session = {"username": "ねじりん", "csrf_token": "dummy_token"}
    FORM = {}
    cookies_to_set = []
    
    print("Testing other_view...")
    try:
        other_view(FORM, session, cookies_to_set)
    except Exception as e:
        print("Caught exception in main:", e)

if __name__ == "__main__":
    main()
