import os
import sys
import unittest
import time
import shutil
import tempfile
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

import cgi_py.user.turn as turn_module
import sub_def.file_ops as file_ops
from sub_def.crypto import hash_password
from cgi_py.shop.guild import load_guild_data, save_guild_data

class TestTurnSystem(unittest.TestCase):
    def setUp(self):
        # 一時ディレクトリ作成
        self.test_dir = tempfile.mkdtemp(prefix="test_turn_")
        
        # パス設定変更
        self.orig_save_data_dir = file_ops.SAVE_DATA_DIR
        self.orig_users_detail_dir = file_ops.USERS_DETAIL_DIR
        self.orig_users_detail_lock_dir = file_ops.USERS_DETAIL_LOCK_DIR
        self.orig_users_index_path = file_ops.USERS_INDEX_PATH
        self.orig_users_index_lock_dir = file_ops.USERS_INDEX_LOCK_DIR
        self.orig_log_json_path = file_ops.LOG_JSON_PATH
        self.orig_log_lock_dir = file_ops.LOG_LOCK_DIR
        self.orig_system_json_path = file_ops.SYSTEM_JSON_PATH
        self.orig_system_lock_dir = file_ops.SYSTEM_LOCK_DIR

        file_ops.SAVE_DATA_DIR = os.path.join(self.test_dir, "save_data")
        file_ops.USERS_DETAIL_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "users")
        file_ops.USERS_DETAIL_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "users_detail_lock")
        file_ops.USERS_INDEX_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "users_index.json")
        file_ops.USERS_INDEX_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "users_index_lock")
        file_ops.LOG_JSON_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "log.json")
        file_ops.LOG_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "log_lock")
        file_ops.SYSTEM_JSON_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "system.json")
        file_ops.SYSTEM_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "system_lock")

        # ギルドパスも置き換えるためモジュール内のパス変数を上書き
        import cgi_py.shop.guild as guild_module
        self.orig_guild_json_path = guild_module.GUILD_JSON_PATH
        self.orig_guild_lock_dir = guild_module.GUILD_LOCK_DIR
        guild_module.GUILD_JSON_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "guild.json")
        guild_module.GUILD_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "guild_lock")

        # フォルダ作成
        os.makedirs(os.path.dirname(file_ops.USERS_INDEX_PATH), exist_ok=True)
        os.makedirs(file_ops.USERS_DETAIL_DIR, exist_ok=True)
        os.makedirs(os.path.dirname(file_ops.LOG_JSON_PATH), exist_ok=True)
        os.makedirs(os.path.dirname(file_ops.SYSTEM_JSON_PATH), exist_ok=True)

        self.now_base = time.time()

        # ダミーユーザーデータ (user1: ポイント多め, user2: ポイント少なめ)
        # 商品ID: 1 (エミナの種など、標準価格1000程度) を倉庫に 100個 所持
        # showcasecount=1 で、エミナの種 (ID:1) を価格 800円 (安売り) で出品
        self.user1 = {
            "id": 100,
            "name": "user1",
            "shopname": "店舗A",
            "pass": hash_password("pass123"),
            "money": 10000,
            "time": self.now_base,
            "foundation": self.now_base,
            "lastlogin": self.now_base,
            "dignity": 10,
            "rank": 5000,
            "point": 2000,
            "rankingcount": 0,
            "showcasecount": 1,
            "showcase": [1],
            "price": [800],
            "item": [100, 0, 0],
            "costtoday": 0.0,
            "saletoday": 0,
            "taxtoday": 0,
            "paytoday": 0,
            "exp": {"cooking": 100},
            "guild": "g001"
        }
        
        self.user2 = {
            "id": 101,
            "name": "user2",
            "shopname": "店舗B",
            "pass": hash_password("pass123"),
            "money": 20000,
            "time": self.now_base,
            "foundation": self.now_base,
            "lastlogin": self.now_base,
            "dignity": 5,
            "rank": 4000,
            "point": 1000,
            "rankingcount": 0,
            "showcasecount": 1,
            "showcase": [1],
            "price": [900],
            "item": [100, 0, 0],
            "costtoday": 0.0,
            "saletoday": 0,
            "taxtoday": 0,
            "paytoday": 0,
            "exp": {},
            "guild": ""
        }

        file_ops.save_user_full("user1", self.user1)
        file_ops.save_user_full("user2", self.user2)

        # ギルドデータ作成
        g_data = load_guild_data()
        g_data["guilds"]["g001"] = {
            "name": "テストギルド",
            "feerate": 50, # 5.0% 会費率
            "money": 5000,
            "atk": 100,
            "def": 200
        }
        save_guild_data(g_data)

    def tearDown(self):
        file_ops.SAVE_DATA_DIR = self.orig_save_data_dir
        file_ops.USERS_DETAIL_DIR = self.orig_users_detail_dir
        file_ops.USERS_DETAIL_LOCK_DIR = self.orig_users_detail_lock_dir
        file_ops.USERS_INDEX_PATH = self.orig_users_index_path
        file_ops.USERS_INDEX_LOCK_DIR = self.orig_users_index_lock_dir
        file_ops.LOG_JSON_PATH = self.orig_log_json_path
        file_ops.LOG_LOCK_DIR = self.orig_log_lock_dir
        file_ops.SYSTEM_JSON_PATH = self.orig_system_json_path
        file_ops.SYSTEM_LOCK_DIR = self.orig_system_lock_dir

        import cgi_py.shop.guild as guild_module
        guild_module.GUILD_JSON_PATH = self.orig_guild_json_path
        guild_module.GUILD_LOCK_DIR = self.orig_guild_lock_dir
        
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_single_turn_sales(self):
        """
        1ターン(300秒)進行時の通常売上・在庫減算・人気変動の検証
        """
        system_data = file_ops.load_system_data()
        # lasttime を 300秒前に設定
        system_data["lasttime"] = self.now_base - 300
        system_data["people"] = 100000
        system_data["state"] = {"taxrate": 0.05} # 税率 5.0%
        file_ops.save_system_data(system_data)

        # 実行
        # 乱数の偏りによる「売れない」事態を確実に防ぐため、販売判定用の random.uniform や random.random をモックする
        with patch("random.uniform", return_value=5.0), \
             patch("random.random", return_value=0.1):
            
            # process_turn の呼び出し
            turn_module.process_turn(system_data)

        # 時間が最新に更新されていること
        self.assertEqual(system_data["lasttime"], self.now_base)

        # user1 のデータ検証
        updated_user1 = file_ops.load_user_full("user1")
        # 在庫が減っていること
        self.assertLess(updated_user1["item"][0], 100)
        sold_qty = 100 - updated_user1["item"][0]
        self.assertGreater(sold_qty, 0)
        
        # 売上金が money に入っていること (売上金 - 5%税金)
        expected_saleprice = sold_qty * 800
        expected_tax = int(expected_saleprice * 0.05)
        expected_money = 10000 + (expected_saleprice - expected_tax)
        self.assertEqual(updated_user1["money"], expected_money)
        
        # 維持費 costtoday が加算されていること
        self.assertGreater(updated_user1["costtoday"], 0)

    def test_period_update_rotations(self):
        """
        日付境界を跨ぐ(86400秒経過)際の日次決済更新の検証
        """
        system_data = file_ops.load_system_data()
        # lasttime を 1日前に設定
        system_data["lasttime"] = self.now_base - 86400
        system_data["people"] = 100000
        system_data["state"] = {
            "develop": 5000,
            "safety": 5000,
            "money": 100000,
            "army": 10000,
            "robina": 0
        }
        file_ops.save_system_data(system_data)

        # 売上が発生した状態を作るため、前もって saletoday と costtoday をセットしておく
        user1 = file_ops.load_user_full("user1")
        user1["saletoday"] = 50000
        user1["taxtoday"] = 250
        user1["costtoday"] = 200.0
        file_ops.save_user_full("user1", user1)

        # 実行 (日次処理内での random や dragon 決済を安全にするためパッチ)
        with patch("random.randint", return_value=10):
            turn_module._run_period_update(system_data)

        # 1. 優勝者の検証 (ポイント1位の user1)
        updated_user1 = file_ops.load_user_full("user1")
        self.assertEqual(updated_user1["rankingcount"], 1)

        # 2. データのローテーション検証
        # 今日の売上 saletoday が 0 にリセットされ、昨日の売上 saleyesterday に入っていること
        self.assertEqual(updated_user1["saletoday"], 0)
        self.assertEqual(updated_user1["saleyesterday"], 50000)
        self.assertEqual(updated_user1["taxyesterday"], 250)

        # 3. 維持費の徴収検証
        # costtoday=200 ＋ イチ押し陳列コスト (SHOWCASE_COST[0]=0) = 200円 が money から引かれ、costyesterday に記録
        # money は 10000 からギルド会費(5.0%➔2500G)および維持費(200G)が引かれているはず
        # 10000 - 2500 - 200 = 7300
        self.assertEqual(updated_user1["money"], 7300)
        self.assertEqual(updated_user1["costyesterday"], 200)
        self.assertEqual(updated_user1["costtoday"], 0.0)

        # 4. ギルド会費の加算検証
        # ギルド「g001」の資金が 5000 + 2500 = 7500 になっていること
        updated_guild_data = load_guild_data()
        self.assertEqual(updated_guild_data["guilds"]["g001"]["money"], 7500)

        # 5. 熟練度 (exp) の減衰検証
        # cooking: 100 ➔ 100 - (100 * 10 / 1000) - 1 = 98
        self.assertEqual(updated_user1["exp"].get("cooking"), 98)

        # 6. 街資金への税収加算
        # state["money"] = 100000 + 昨日の税収総和(250) - 街維持費(army*army_cost + devem + safem等)
        # ※ 街維持費 out は army*army_cost で、army=10000, safety=5000 ➔ army_cost=200-50=150 ➔ 1500000G の出費
        # 資金がマイナスになるため、軍隊が 1/3 に削減され、money=0 になる
        self.assertEqual(system_data["state"]["money"], 0)
        self.assertEqual(system_data["state"]["army"], 3333)

    def test_expire_shop_closure(self):
        """
        14日放置された店舗が日次更新時に自動閉店・削除されることの検証
        """
        system_data = file_ops.load_system_data()
        # lasttime を 1日前に設定して日次更新を発生させる
        system_data["lasttime"] = self.now_base - 86400
        file_ops.save_system_data(system_data)

        # user2 を15日放置状態（創業15日前、最終ログイン15日前）にする
        user2 = file_ops.load_user_full("user2")
        user2["foundation"] = self.now_base - 86400 * 15
        user2["lastlogin"] = self.now_base - 86400 * 15
        file_ops.save_user_full("user2", user2)

        # 実行
        with patch("random.randint", return_value=10):
            turn_module.process_turn(system_data)

        # インデックスから user2 が削除されていること
        users_index = file_ops.load_users_index()
        self.assertEqual(len(users_index), 1)
        self.assertEqual(users_index[0]["name"], "user1")

        # 詳細ファイルも削除されていること
        self.assertFalse(os.path.exists(os.path.join(file_ops.USERS_DETAIL_DIR, "user2.json")))

        # 全体ログに自動閉店のログが記録されていること
        logs = file_ops.load_logs()
        self.assertTrue(any("強制閉店" in log["msg"] for log in logs))

if __name__ == "__main__":
    unittest.main()
