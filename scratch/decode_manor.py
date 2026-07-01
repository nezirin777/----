import codecs

def convert_to_utf8(src_path, dest_path):
    try:
        with open(src_path, 'rb') as f:
            content = f.read()
        # Try shift_jis / cp932
        decoded = content.decode('cp932', errors='replace')
        with open(dest_path, 'w', encoding='utf-8') as f:
            f.write(decoded)
        print(f"Converted {src_path} to {dest_path}")
    except Exception as e:
        print(f"Error converting {src_path}: {e}")

convert_to_utf8("旧版/荘園制/マニュアル.txt", "scratch/manor_manual_utf8.txt")
convert_to_utf8("旧版/荘園制/inc-manor.cgi", "scratch/inc-manor_utf8.txt")
convert_to_utf8("旧版/program/manor.cgi", "scratch/manor_utf8.txt")
convert_to_utf8("旧版/program/manor-f.cgi", "scratch/manor-f_utf8.txt")
convert_to_utf8("旧版/program/manor-m.cgi", "scratch/manor-m_utf8.txt")
convert_to_utf8("旧版/program/manor-r.cgi", "scratch/manor-r_utf8.txt")
convert_to_utf8("旧版/program/manor-s.cgi", "scratch/manor-s_utf8.txt")
convert_to_utf8("旧版/program/wis.cgi", "scratch/wis_utf8.txt")
convert_to_utf8("旧版/program/main.cgi", "scratch/main_utf8.txt")
convert_to_utf8("旧版/program/plug/log.cgi", "scratch/plug_log_utf8.txt")



convert_to_utf8("旧版/program/inc-admin.cgi", "scratch/inc-admin_utf8.txt")









