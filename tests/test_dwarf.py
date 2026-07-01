import os
import sys
import unittest
import time
import shutil
import tempfile
import json
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

import cgi_py.shop.dwarf as dwarf_module
from sub_def.file_ops import save_data_atomically, load_data_atomically

class TestDwarfActions(unittest.TestCase):
    def setUp(self):
        # 一時ディレクトリ作成
        self.test_dir = tempfile.mkdtemp(prefix="test_dwarf_")
        
        # パス設定変更
        import sub_def.file_ops
        self.orig_save_data_dir = sub_def.file_ops.SAVE_DATA_DIR
        self.orig_system_json_path = sub_def.file_ops.SYSTEM_JSON_PATH
        self.orig_system_lock_dir = sub_def.file_ops.SYSTEM_LOCK_DIR
        self.orig_users_index_path = sub_def.file_ops.USERS_INDEX_PATH
        self.orig_users_index_lock_dir = sub_def.file_ops.USERS_INDEX_LOCK_DIR
        self.orig_users_detail_dir = sub_def.file_ops.USERS_DETAIL_DIR
        self.orig_users_detail_lock_dir = sub_def.file_ops.USERS_DETAIL_LOCK_DIR

        sub_def.file_ops.SAVE_DATA_DIR = os.path.join(self.test_dir, "save_data")
        sub_def.file_ops.SYSTEM_JSON_PATH = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "system.json")
        sub_def.file_ops.SYSTEM_LOCK_DIR = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "locks", "system_lock")
        sub_def.file_ops.USERS_INDEX_PATH = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "users_index.json")
        sub_def.file_ops.USERS_INDEX_LOCK_DIR = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "locks", "users_index_lock")
        sub_def.file_ops.USERS_DETAIL_DIR = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "users")
        sub_def.file_ops.USERS_DETAIL_LOCK_DIR = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "locks", "users_detail_lock")

        self.orig_dwarf_json_path = dwarf_module.DWARF_JSON_PATH
        self.orig_dwarf_lock_dir = dwarf_module.DWARF_LOCK_DIR
        dwarf_module.DWARF_JSON_PATH = os.path.join(self.test_dir, "data", "dwarf.json")
        dwarf_module.DWARF_LOCK_DIR = os.path.join(self.test_dir, "data", "locks", "dwarf_lock")
        
        self.dwarf_file_path = dwarf_module.DWARF_JSON_PATH
        self.dwarf_lock_dir = dwarf_module.DWARF_LOCK_DIR

        self.orig_dwarf_root = dwarf_module.PROJECT_ROOT
        dwarf_module.PROJECT_ROOT = self.test_dir

        # ダミーのユーザーデータ構築
        self.play_data = {
            "users": [
                {
                    "id": 101,
                    "name": "sender_user",
                    "shopname": "発送元の店",
                    "money": 10000,
                    "item": [0] * 100
                },
                {
                    "id": 102,
                    "name": "receiver_user",
                    "shopname": "宛先の店",
                    "money": 5000,
                    "item": [0] * 100
                }
            ]
        }
        self.play_data["users"][0]["item"][9] = 5
        for u in self.play_data["users"]:
            sub_def.file_ops.save_user_full(u["name"], u)

        # dwarf.json 初期化
        self.dwarf_data = {
            "next_id": 1,
            "deliveries": []
        }
        save_data_atomically(self.dwarf_data, self.dwarf_file_path, self.dwarf_lock_dir)

    def tearDown(self):
        import sub_def.file_ops
        sub_def.file_ops.SAVE_DATA_DIR = self.orig_save_data_dir
        sub_def.file_ops.SYSTEM_JSON_PATH = self.orig_system_json_path
        sub_def.file_ops.SYSTEM_LOCK_DIR = self.orig_system_lock_dir
        sub_def.file_ops.USERS_INDEX_PATH = self.orig_users_index_path
        sub_def.file_ops.USERS_INDEX_LOCK_DIR = self.orig_users_index_lock_dir
        sub_def.file_ops.USERS_DETAIL_DIR = self.orig_users_detail_dir
        sub_def.file_ops.USERS_DETAIL_LOCK_DIR = self.orig_users_detail_lock_dir

        dwarf_module.DWARF_JSON_PATH = self.orig_dwarf_json_path
        dwarf_module.DWARF_LOCK_DIR = self.orig_dwarf_lock_dir
        dwarf_module.PROJECT_ROOT = self.orig_dwarf_root
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_dwarf_send_success(self):
        """
        宅配発送の正常系テスト (価格 2000円、個数 2個。送料 500円)
        """
        FORM = {
            "action": "send",
            "to_id": "102",  # 宛先: receiver_user
            "item_id": "10",  # 商品No.10
            "num": "2",       # 2個
            "price": "2000"   # 着払い価格 2000円 (手数料は max(500, 2000*0.05) = 500円)
        }
        session = {"username": "sender_user", "csrf_token": "token123"}
        cookies = []

        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            dwarf_module.dwarf_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("手配完了", output)

        # データ検証
        import sub_def.file_ops
        sender = sub_def.file_ops.load_user_full("sender_user")
        # 倉庫: 5 - 2 = 3 個
        self.assertEqual(sender["item"][9], 3)
        # 資金: 10000 - 500 (送料) = 9500 円
        self.assertEqual(sender["money"], 9500)

        updated_dwarf = load_data_atomically(self.dwarf_file_path, self.dwarf_lock_dir)
        deliveries = updated_dwarf.get("deliveries", [])
        self.assertEqual(len(deliveries), 1)
        self.assertEqual(deliveries[0]["item_id"], 10)
        self.assertEqual(deliveries[0]["num"], 2)
        self.assertEqual(deliveries[0]["price"], 2000)
        self.assertEqual(deliveries[0]["mode"], 1)

    def test_dwarf_receive_success(self):
        """
        宅配受け取りの正常系テスト (着払い代金 2000円)
        """
        # すでに未完了の宅配が1件ある状態を作る
        self.dwarf_data = {
            "next_id": 2,
            "deliveries": [
                {
                    "no": 1,
                    "time": int(time.time()) - 100,
                    "from_id": 101,
                    "from_name": "sender_user",
                    "from_shop": "発送元の店",
                    "to_id": 102,
                    "to_name": "receiver_user",
                    "to_shop": "宛先の店",
                    "item_id": 10,
                    "item_name": "本執筆キット",
                    "num": 2,
                    "price": 2000,
                    "mode": 1
                }
            ]
        }
        save_data_atomically(self.dwarf_data, self.dwarf_file_path, self.dwarf_lock_dir)

        # 受取人が受け取りを実行
        FORM = {
            "action": "receive",
            "delivery_id": "1"
        }
        session = {"username": "receiver_user", "csrf_token": "token123"}
        cookies = []

        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            dwarf_module.dwarf_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("受け取り完了", output)

        # データ検証
        import sub_def.file_ops
        sender = sub_def.file_ops.load_user_full("sender_user")
        receiver = sub_def.file_ops.load_user_full("receiver_user")

        # 発送元の資金: 10000 + 2000 = 12000 円
        self.assertEqual(sender["money"], 12000)
        # 受取人の資金: 5000 - 2000 = 3000 円
        self.assertEqual(receiver["money"], 3000)
        # 受取人の倉庫: 0 + 2 = 2 個
        self.assertEqual(receiver["item"][9], 2)

        updated_dwarf = load_data_atomically(self.dwarf_file_path, self.dwarf_lock_dir)
        self.assertEqual(updated_dwarf["deliveries"][0]["mode"], 2) # 受取済

    def test_dwarf_return_success(self):
        """
        宅配返送の正常系テスト
        """
        self.dwarf_data = {
            "next_id": 2,
            "deliveries": [
                {
                    "no": 1,
                    "time": int(time.time()) - 100,
                    "from_id": 101,
                    "from_name": "sender_user",
                    "from_shop": "発送元の店",
                    "to_id": 102,
                    "to_name": "receiver_user",
                    "to_shop": "宛先の店",
                    "item_id": 10,
                    "item_name": "本執筆キット",
                    "num": 2,
                    "price": 2000,
                    "mode": 1
                }
            ]
        }
        save_data_atomically(self.dwarf_data, self.dwarf_file_path, self.dwarf_lock_dir)

        # 受取人が返送を実行
        FORM = {
            "action": "return",
            "delivery_id": "1"
        }
        session = {"username": "receiver_user", "csrf_token": "token123"}
        cookies = []

        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            dwarf_module.dwarf_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("返送完了", output)

        # データ検証
        import sub_def.file_ops
        sender = sub_def.file_ops.load_user_full("sender_user")
        receiver = sub_def.file_ops.load_user_full("receiver_user")

        # 発送元の倉庫に商品が戻っているか: 5 (元々) + 2 (戻り分) = 7 個
        # 注: setUpで発送元の倉庫は 5 にしていた。そこから発送時に引くのではなく、
        # すでに別個の宅配便が配送中状態から返送されたという想定のため、5 + 2 = 7 になる。
        self.assertEqual(sender["item"][9], 7)
        # 受取人の倉庫は 0 個のまま
        self.assertEqual(receiver["item"][9], 0)

        updated_dwarf = load_data_atomically(self.dwarf_file_path, self.dwarf_lock_dir)
        self.assertEqual(updated_dwarf["deliveries"][0]["mode"], 3) # 返送

if __name__ == "__main__":
    unittest.main()
