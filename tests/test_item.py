import os
import sys
import unittest
import time
import shutil
import tempfile
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

import cgi_py.shop.item as item_module
import sub_def.file_ops as file_ops
from sub_def.item_data import load_item_master

class TestItemActions(unittest.TestCase):
    def setUp(self):
        # 一時ディレクトリ作成
        self.test_dir = tempfile.mkdtemp(prefix="test_item_")
        
        # パス設定変更
        self.orig_save_data_dir = file_ops.SAVE_DATA_DIR
        self.orig_users_detail_dir = file_ops.USERS_DETAIL_DIR
        self.orig_users_detail_lock_dir = file_ops.USERS_DETAIL_LOCK_DIR
        self.orig_users_index_path = file_ops.USERS_INDEX_PATH
        self.orig_users_index_lock_dir = file_ops.USERS_INDEX_LOCK_DIR

        file_ops.SAVE_DATA_DIR = os.path.join(self.test_dir, "save_data")
        file_ops.USERS_DETAIL_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "users")
        file_ops.USERS_DETAIL_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "users_detail_lock")
        file_ops.USERS_INDEX_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "users_index.json")
        file_ops.USERS_INDEX_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "users_index_lock")

        # ダミーのユーザーデータ構築
        # アイテムID 10 は「本執筆キット」、アイテムID 96 は「紙」(No.96は97番目のアイテム。インデックスは 95とする)
        # itemリストは100要素
        self.user_data = {
            "id": 1,
            "name": "testuser",
            "shopname": "テストの店",
            "money": 100000,
            "time": time.time() - 36000, # 10時間前の経営時間 (available_time = 36000)
            "rank": 5000,
            "point": 10,
            "job": "book", # 職業: 書物師
            "item": [0] * 200,
            "exp": {},
            "showcase": [],
            "price": []
        }
        # 在庫設定: 「本執筆キット」(No.10) を 5個、「紙」(No.96) を 50個、「ポーション」(No.97) を 10個、「エーテル」(No.98) を 10個
        self.user_data["item"][9] = 5  # No.10 (index 9)
        self.user_data["item"][0] = 50 # No.1 (index 0) - 薬草
        self.user_data["item"][29] = 10 # No.30 (index 29) - ポーション
        self.user_data["item"][31] = 10 # No.32 (index 31) - エーテル

        file_ops.save_user_full("testuser", self.user_data)

    def tearDown(self):
        file_ops.SAVE_DATA_DIR = self.orig_save_data_dir
        file_ops.USERS_DETAIL_DIR = self.orig_users_detail_dir
        file_ops.USERS_DETAIL_LOCK_DIR = self.orig_users_detail_lock_dir
        file_ops.USERS_INDEX_PATH = self.orig_users_index_path
        file_ops.USERS_INDEX_LOCK_DIR = self.orig_users_index_lock_dir
        
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    @patch("cgi_py.shop.item.print_html")
    def test_item_detail_view_success(self, mock_print):
        """
        アイテム詳細画面の正常表示テスト
        """
        FORM = {"item_id": "10"}
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        item_module.item_detail_view(FORM, session, cookies)
        
        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        self.assertEqual(context["name"], "本執筆キット")
        self.assertEqual(context["stock"], 5)
        self.assertTrue(len(context["recipes"]) > 0)

    @patch("cgi_py.shop.item.print_html")
    def test_item_m_view_calculation(self, mock_print):
        """
        合成設定画面での最大合成数と必要材料計算テスト
        """
        FORM = {"item_id": "10", "recipe_index": "0"}
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        item_module.item_m_view(FORM, session, cookies)

        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        master = load_item_master()
        expected_recipe_name = master["items_by_id"][10]["use_effects"][0]["name"]
        self.assertEqual(context["recipe_name"], expected_recipe_name)
        # 材料 (本執筆キット1個、紙30個、ポーション10個、エーテル10個)
        # 在庫 (本:5, 紙:50, ポ:10, エ:10)
        # 最大数 = min(5/1, 50/30, 10/10, 10/10) = min(5, 1, 1, 1) = 1
        self.assertEqual(context["max_count"], 1)
        self.assertEqual(len(context["warnings"]), 0)

    @patch("cgi_py.shop.item.print_html")
    @patch("random.randint")
    def test_item_s_action_synthesis_success(self, mock_rand, mock_print):
        """
        合成実行 (POST) の正常系テスト
        """
        # 乱数を制御して100%成功にする (1〜100 の間で 1 を返す)
        mock_rand.return_value = 1

        # レシピ0: 成果物は「薬調合入門」
        FORM = {
            "item_id": "10",
            "recipe_index": "0",
            "count": "1"
        }
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        item_module.item_s_action(FORM, session, cookies)

        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        self.assertIn("成功: 1回", context["message"])

        # 材料の減算確認
        # 本執筆キット: 5 - 1 = 4 個
        # 紙: 50 - 30 = 20 個
        # ポーション: 10 - 10 = 0 個
        # エーテル: 10 - 10 = 0 個
        updated_user = file_ops.load_user_full("testuser")
        self.assertEqual(updated_user["item"][9], 4)
        self.assertEqual(updated_user["item"][0], 20)
        self.assertEqual(updated_user["item"][29], 0)
        self.assertEqual(updated_user["item"][31], 0)

        # 成果物「薬調合入門」 (No.15) が追加されていること
        # get 5 薬調合入門
        self.assertEqual(updated_user["item"][14], 5)

    @patch("cgi_py.shop.item.print_html")
    def test_item_s_action_insufficient_materials(self, mock_print):
        """
        材料不足時の合成エラーテスト (トランザクションがロールバックされ消費されないこと)
        """
        # 倉庫の「薬草」の在庫を 5 個に減らす (必要数 30 未満)
        user = file_ops.load_user_full("testuser")
        user["item"][0] = 5
        file_ops.save_user_full("testuser", user)

        FORM = {
            "item_id": "10",
            "recipe_index": "0",
            "count": "1"
        }
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        with patch("cgi_py.shop.item.error", side_effect=SystemExit) as mock_err:
            with self.assertRaises(SystemExit):
                item_module.item_s_action(FORM, session, cookies)
            
            self.assertTrue(mock_err.called)
            self.assertIn("在庫が不足", mock_err.call_args[0][0])

        # データが消費されていないことを確認
        updated_user = file_ops.load_user_full("testuser")
        self.assertEqual(updated_user["item"][9], 5)
        self.assertEqual(updated_user["item"][0], 5)

    @patch("cgi_py.shop.item.print_html")
    def test_item_trash_action_success(self, mock_print):
        """
        アイテム廃棄アクションの正常系テスト
        """
        FORM = {
            "action": "trash",
            "item_id": "10",
            "count": "2"
        }
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        item_module.item_s_action(FORM, session, cookies)

        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        self.assertIn("廃棄しました", context["message"])

        # 在庫が減っていることを確認: 5 - 2 = 3 個
        updated_user = file_ops.load_user_full("testuser")
        self.assertEqual(updated_user["item"][9], 3)

if __name__ == "__main__":
    unittest.main()
