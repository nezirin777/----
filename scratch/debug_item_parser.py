import os
import sys
import pprint

PROJECT_ROOT = r"d:\Apache24\htdocs\Antigravity\商人物語"
sys.path.append(PROJECT_ROOT)

from sub_def.item_data import parse_item_data_cgi

def main():
    file_path = os.path.join(PROJECT_ROOT, "akimono", "custom", "inc-item-data.cgi")
    data = parse_item_data_cgi(file_path)
    
    # ID 10 のアイテムを検索してダンプ
    item10 = data["items_by_id"].get(10)
    print("Item 10:")
    pprint.pprint(item10)

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding='utf-8')
    main()
