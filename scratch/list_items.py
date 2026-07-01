import sys
import os

if sys.platform.startswith('win'):
    sys.stdout.reconfigure(encoding='utf-8')

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sub_def.item_data import load_item_master

def main():
    master = load_item_master()
    print("=== ITEM MASTER LIST ===")
    for item in master["items"]:
        print(f"no: {item.get('no')}, name: {item.get('name')}")

if __name__ == "__main__":
    main()
