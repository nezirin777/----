import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

from sub_def.item_data import load_item_master, get_item_by_id, get_item_by_name, get_all_items, get_define

class TestItemData(unittest.TestCase):
    def test_load_item_master(self):
        master = load_item_master()
        self.assertIsNotNone(master)
        self.assertIn("defines", master)
        self.assertIn("items", master)
        self.assertIn("items_by_id", master)
        self.assertIn("items_by_name", master)
        
        # 実際にアイテムがロードされているか確認
        items = get_all_items()
        self.assertGreater(len(items), 0)
        
        # 定義値の確認 (例: scale = 個, MaxMoney など)
        self.assertEqual(get_define("scale"), "個")
        self.assertEqual(get_define("MaxMoney"), 999999999)
        
        # アイテムの確認 (no=10: 本執筆キット があるはず)
        item10 = get_item_by_id(10)
        self.assertIsNotNone(item10)
        self.assertEqual(item10["name"], "本執筆キット")
        self.assertEqual(item10["price"], 5000)
        
        # @@USE セクションがパースされているか確認
        self.assertIn("use_effects", item10)
        self.assertGreater(len(item10["use_effects"]), 0)
        use_effect = item10["use_effects"][0]
        self.assertEqual(use_effect["action"], "書く")
        
        # 必要な素材 (use) の確認
        self.assertGreater(len(use_effect["use"]), 0)
        self.assertEqual(use_effect["use"][0]["name"], "本執筆キット")
        
        # 名前検索の確認
        item_by_name = get_item_by_name("本執筆キット")
        self.assertEqual(item_by_name["no"], 10)

if __name__ == "__main__":
    unittest.main()
