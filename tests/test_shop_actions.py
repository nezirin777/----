import os
import sys
import unittest
import time
import shutil
import tempfile
import json

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

import cgi_py.shop.buy as buy_module
import cgi_py.shop.showcase as showcase_module
import cgi_py.shop.sweep as sweep_module
import cgi_py.user.other as other_module
from sub_def.file_ops import save_data_atomically, load_data_atomically
from sub_def.item_data import get_item_by_id

class TestShopActions(unittest.TestCase):
    def setUp(self):
        # 一時ディレクトリ作成
        self.test_dir = tempfile.mkdtemp(prefix="test_shop_")
        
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

        # モジュールのルート設定を一時ディレクトリに変更
        self.orig_buy_root = buy_module.PROJECT_ROOT
        self.orig_showcase_root = showcase_module.PROJECT_ROOT
        self.orig_sweep_root = sweep_module.PROJECT_ROOT
        self.orig_other_root = other_module.PROJECT_ROOT
        buy_module.PROJECT_ROOT = self.test_dir
        showcase_module.PROJECT_ROOT = self.test_dir
        sweep_module.PROJECT_ROOT = self.test_dir
        other_module.PROJECT_ROOT = self.test_dir

        # ギルドモジュールのパス上書き
        import cgi_py.shop.guild as guild_module
        self.orig_guild_json_path = guild_module.GUILD_JSON_PATH
        self.orig_guild_lock_dir = guild_module.GUILD_LOCK_DIR
        guild_module.GUILD_JSON_PATH = os.path.join(self.test_dir, "data", "guild.json")
        guild_module.GUILD_LOCK_DIR = os.path.join(self.test_dir, "locks", "guild_lock")

        # ダミーの guild.json 構築
        guild_data = {
            "guilds": {},
            "entries": [],
            "global_logs": []
        }
        os.makedirs(os.path.dirname(guild_module.GUILD_JSON_PATH), exist_ok=True)
        os.makedirs(os.path.dirname(guild_module.GUILD_LOCK_DIR), exist_ok=True)
        save_data_atomically(guild_data, guild_module.GUILD_JSON_PATH, guild_module.GUILD_LOCK_DIR)

        self.now = time.time()
        # ダミーのユーザーデータ構築
        self.buyer_user = {
            "id": 1,
            "name": "buyer_user",
            "shopname": "買い手の店",
            "money": 100000,
            "time": self.now - 3600 * 10,
            "item": [0] * 100,
            "showcase": [0] * 5,
            "price": [0] * 5,
            "showcasecount": 5
        }
        self.seller_user = {
            "id": 2,
            "name": "seller_user",
            "shopname": "売り手の店",
            "money": 10000,
            "time": self.now - 3600 * 10,
            "item": [0] * 100,
            "showcase": [0] * 5,
            "price": [0] * 5,
            "showcasecount": 5
        }
        # 売り手の倉庫に item_id=10 を 20 個
        self.seller_user["item"][9] = 20
        # 売り手の陳列棚 0番スロットに item_id=10 を 4000円で陳列
        self.seller_user["showcase"][0] = 10
        self.seller_user["price"][0] = 4000

        sub_def.file_ops.save_user_full("buyer_user", self.buyer_user)
        sub_def.file_ops.save_user_full("seller_user", self.seller_user)

        # システムデータ構築
        self.system_data = sub_def.file_ops.load_system_data()
        self.system_data["wholestore"] = [0] * 100
        # 市場の在庫 (item_id=10) を 50 個に
        self.system_data["wholestore"][9] = 50
        sub_def.file_ops.save_system_data(self.system_data)

    def tearDown(self):
        # 設定の復元
        import sub_def.file_ops
        sub_def.file_ops.SAVE_DATA_DIR = self.orig_save_data_dir
        sub_def.file_ops.SYSTEM_JSON_PATH = self.orig_system_json_path
        sub_def.file_ops.SYSTEM_LOCK_DIR = self.orig_system_lock_dir
        sub_def.file_ops.USERS_INDEX_PATH = self.orig_users_index_path
        sub_def.file_ops.USERS_INDEX_LOCK_DIR = self.orig_users_index_lock_dir
        sub_def.file_ops.USERS_DETAIL_DIR = self.orig_users_detail_dir
        sub_def.file_ops.USERS_DETAIL_LOCK_DIR = self.orig_users_detail_lock_dir

        buy_module.PROJECT_ROOT = self.orig_buy_root
        showcase_module.PROJECT_ROOT = self.orig_showcase_root
        sweep_module.PROJECT_ROOT = self.orig_sweep_root
        other_module.PROJECT_ROOT = self.orig_other_root

        import cgi_py.shop.guild as guild_module
        guild_module.GUILD_JSON_PATH = self.orig_guild_json_path
        guild_module.GUILD_LOCK_DIR = self.orig_guild_lock_dir
        
        # 一時ディレクトリの削除
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_buy_from_market_success(self):
        """
        市場からの仕入れ正常系テスト
        """
        # 市場から 2個仕入れ
        FORM = {
            "seller_id": "0",       # 市場
            "showcase_idx": "0",    # 市場陳列インデックス (市場陳列ロジックで商品10は0番目になるはず)
            "item_id": "10",        # 本執筆キット
            "price": "5000",        # 想定価格 (市場価格変動計算で 5000円になるはず)
            "num1": "2",            # 数量
            "num2": ""
        }
        session = {"username": "buyer_user", "csrf_token": "token123"}
        cookies = []

        # テスト実行用の HTML 出力エミュレート
        # 標準出力をキャプチャしてエラー検知
        import io
        from unittest.mock import patch
        
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            buy_module.buy_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("Content-type: text/html", output)
            self.assertIn("仕入れ完了", output)

        # データの状態検証
        import sub_def.file_ops
        buyer = sub_def.file_ops.load_user_full("buyer_user")
        system_data = sub_def.file_ops.load_system_data()
        
        # 資金が 100,000 - 5,000 * 2 = 90,000 になっているか
        self.assertEqual(buyer["money"], 90000)
        # 倉庫の所持数が 2 になっているか
        self.assertEqual(buyer["item"][9], 2)
        # 市場の在庫が 50 - 2 = 48 になっているか
        self.assertEqual(system_data["wholestore"][9], 48)
        # 時間が消費されているか (基準時刻が増えている)
        self.assertGreater(buyer["time"], self.now - 3600 * 10)

    def test_buy_from_other_player_success(self):
        """
        他プレイヤー店からの仕入れ正常系テスト
        """
        # 売り手店から 3個仕入れ (価格 4000円)
        FORM = {
            "seller_id": "2",       # 売り手ユーザー ID
            "showcase_idx": "0",    # 陳列棚スロット
            "item_id": "10",        # 本執筆キット
            "price": "4000",        # 売り手の設定価格
            "num1": "3",            # 数量
            "num2": ""
        }
        session = {"username": "buyer_user", "csrf_token": "token123"}
        cookies = []

        import io
        from unittest.mock import patch
        
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            buy_module.buy_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("仕入れ完了", output)

        # データの状態検証
        import sub_def.file_ops
        buyer = sub_def.file_ops.load_user_full("buyer_user")
        seller = sub_def.file_ops.load_user_full("seller_user")

        # 買い手の資金: 100,000 - 4,000 * 3 = 88,000
        self.assertEqual(buyer["money"], 88000)
        # 買い手の倉庫在庫: 3
        self.assertEqual(buyer["item"][9], 3)
        
        # 売り手の資金: 10,000 + 12,000 = 22,000
        self.assertEqual(seller["money"], 22000)
        # 売り手の倉庫在庫: 20 - 3 = 17
        self.assertEqual(seller["item"][9], 17)

    def test_showcase_add_item_success(self):
        """
        倉庫から陳列棚への出品正常系テスト
        """
        # 買い手ユーザーの倉庫に item_id=10 を 5 個追加
        import sub_def.file_ops
        buyer = sub_def.file_ops.load_user_full("buyer_user")
        buyer["item"][9] = 5
        sub_def.file_ops.save_user_full("buyer_user", buyer)

        # 棚 0 番スロットに 割引率100% (まま) で陳列
        FORM = {
            "no": "0",
            "item": "10",
            "per": "100",
            "prc": "",
            "csrf_token": "token123"
        }
        session = {"username": "buyer_user", "csrf_token": "token123"}
        cookies = []

        from unittest.mock import patch
        with patch('cgi_py.shop.showcase.redirect') as mock_redirect:
            showcase_module.showcase_action(FORM, session, cookies)
            mock_redirect.assert_called_once_with("action.py?mode=showcase", cookies)

        # データ検証
        import sub_def.file_ops
        user = sub_def.file_ops.load_user_full("buyer_user")
        # 棚 0番に item_id=10 がセットされているか
        self.assertEqual(user["showcase"][0], 10)
        # 価格が標準価格の 5000円になっているか
        self.assertEqual(user["price"][0], 5000)
        # 時間が消費されているか
        self.assertGreater(user["time"], self.now - 3600 * 10)

    def test_showcase_cancel_success(self):
        """
        陳列中止の正常系テスト
        """
        # 売り手ユーザー (すでに棚0番に出品中) が棚0の陳列を中止する
        FORM = {
            "no": "0",
            "item": "0",  # item=0 で陳列中止
            "csrf_token": "token123"
        }
        session = {"username": "seller_user", "csrf_token": "token123"}
        cookies = []

        from unittest.mock import patch
        with patch('cgi_py.shop.showcase.redirect') as mock_redirect:
            showcase_module.showcase_action(FORM, session, cookies)
            mock_redirect.assert_called_once_with("action.py?mode=showcase", cookies)

        # データ検証
        import sub_def.file_ops
        user = sub_def.file_ops.load_user_full("seller_user")
        # 棚 0番が空になっているか
        self.assertEqual(user["showcase"][0], 0)
        self.assertEqual(user["price"][0], 0)

    def test_sweep_success(self):
        """
        お掃除処理の正常系テスト
        """
        # 買い手ユーザーのゴミを設定
        import sub_def.file_ops
        buyer = sub_def.file_ops.load_user_full("buyer_user")
        buyer["trush"] = 20000
        sub_def.file_ops.save_user_full("buyer_user", buyer)

        FORM = {
            "cnt1": "1",
            "cnt2": ""
        }
        session = {"username": "buyer_user", "csrf_token": "token123"}
        cookies = []

        import io
        from unittest.mock import patch
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            sweep_module.sweep_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("お掃除完了", output)

        # データ検証
        import sub_def.file_ops
        user = sub_def.file_ops.load_user_full("buyer_user")
        # ゴミが減っているか (0 になるはず)
        self.assertEqual(user["trush"], 0)
        # 時間が消費されているか
        self.assertGreater(user["time"], self.now - 3600 * 10)

    def test_other_change_shopname_success(self):
        """
        店舗名変更の正常系テスト
        """
        FORM = {
            "mode": "shopname",
            "rename": "新生よろず屋"
        }
        session = {"username": "buyer_user", "csrf_token": "token123"}
        cookies = []

        import io
        from unittest.mock import patch
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            other_module.other_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("手続完了", output)

        # データ検証
        import sub_def.file_ops
        user = sub_def.file_ops.load_user_full("buyer_user")
        self.assertEqual(user["shopname"], "新生よろず屋")
        self.assertEqual(user["money"], 50000) # 100000 - 50000

if __name__ == "__main__":
    unittest.main()

