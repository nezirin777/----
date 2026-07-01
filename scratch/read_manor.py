import os

path = "旧版/荘園制/マニュアル.txt"
if os.path.exists(path):
    print("Manual.txt exists")
    content = open(path, "rb").read()
    for enc in ["shift_jis", "utf-8", "euc-jp", "cp932"]:
        try:
            print(f"--- {enc} ---")
            print(content.decode(enc)[:1500])
        except Exception as e:
            print(f"Failed {enc}: {e}")

cgi_path = "旧版/荘園制/inc-manor.cgi"
if os.path.exists(cgi_path):
    print("inc-manor.cgi exists")
    content = open(cgi_path, "rb").read()
    for enc in ["shift_jis", "utf-8", "euc-jp", "cp932"]:
        try:
            print(f"--- CGI {enc} ---")
            print(content.decode(enc)[:1500])
        except Exception as e:
            print(f"Failed {enc}: {e}")
