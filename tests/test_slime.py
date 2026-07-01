import os
import sys
import unittest
import time
import shutil
import tempfile
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

import cgi_py.shop.slime as slime_module
from sub_def.file_ops import save_data_atomically, load_data_atomically

class TestSlimeStadium(unittest.TestCase):
    def setUp(self):
        # 一時ディレクトリ作成
        self.test_dir = tempfile.mkdtemp(prefix="test_slime_")
        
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

        self.orig_dragon_json_path = slime_module.DRAGON_JSON_PATH
        self.orig_dragon_lock_dir = slime_module.DRAGON_LOCK_DIR
        slime_module.DRAGON_JSON_PATH = os.path.join(self.test_dir, "data", "dragon.json")
        slime_module.DRAGON_LOCK_DIR = os.path.join(self.test_dir, "data", "locks", "dragon_lock")
        
        self.dragon_file_path = slime_module.DRAGON_JSON_PATH
        self.dragon_lock_dir = slime_module.DRAGON_LOCK_DIR

        self.orig_slime_root = slime_module.PROJECT_ROOT
        slime_module.PROJECT_ROOT = self.test_dir

        # ダミーのユーザーデータ構築
        self.play_data = {
            "users": [
                {
                    "id": 101,
                    "name": "trainer_user",
                    "shopname": "訓練オーナー店",
                    "town": "城下町",
                    "money": 5000000, # 豊富な資金
                    "paytoday": 0,
                    "saletoday": 0,
                    "taxtoday": 0,
                    "item": [0] * 100
                }
            ]
        }
        for u in self.play_data["users"]:
            sub_def.file_ops.save_user_full(u["name"], u)

        # システムデータ初期化
        system_data = sub_def.file_ops.load_system_data()
        system_data["taxrate"] = 0.0
        sub_def.file_ops.save_system_data(system_data)

        # dragon.json の初期化
        self.dragon_data = {
            "ranch": [],
            "stable": [],
            "jock": [],
            "dragon": [],
            "parent": [],
            "race_0": {
                "rds": [0, 0, 0],
                "entries": [],
                "log": ""
            },
            "race_1": {
                "rds": [0, 0, 0],
                "entries": [],
                "log": ""
            },
            "dralog_0": [],
            "dralog_1": [],
            "dr_time": [0, 0, 0]
        }
        save_data_atomically(self.dragon_data, self.dragon_file_path, self.dragon_lock_dir)

    def tearDown(self):
        import sub_def.file_ops
        sub_def.file_ops.SAVE_DATA_DIR = self.orig_save_data_dir
        sub_def.file_ops.SYSTEM_JSON_PATH = self.orig_system_json_path
        sub_def.file_ops.SYSTEM_LOCK_DIR = self.orig_system_lock_dir
        sub_def.file_ops.USERS_INDEX_PATH = self.orig_users_index_path
        sub_def.file_ops.USERS_INDEX_LOCK_DIR = self.orig_users_index_lock_dir
        sub_def.file_ops.USERS_DETAIL_DIR = self.orig_users_detail_dir
        sub_def.file_ops.USERS_DETAIL_LOCK_DIR = self.orig_users_detail_lock_dir

        slime_module.DRAGON_JSON_PATH = self.orig_dragon_json_path
        slime_module.DRAGON_LOCK_DIR = self.orig_dragon_lock_dir
        slime_module.PROJECT_ROOT = self.orig_slime_root
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_ranch_and_stable_creation(self):
        """
        牧場・厩舎・騎手設立、ドラゴン購入の正常系テスト
        """
        session = {"username": "trainer_user", "csrf_token": "token123"}
        cookies = []

        import io
        # 1. 牧場設立
        FORM_RANCH = {
            "action": "ranch_new",
            "name": "トウカイ牧場"
        }
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            slime_module.slime_action(FORM_RANCH, session, cookies)
            self.assertIn("設立完了", fake_out.getvalue())

        # 2. 厩舎設立
        FORM_STABLE = {
            "action": "stable_new",
            "name": "ミホ厩舎",
            "emp": "0" # 得意調教: スピード
        }
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            slime_module.slime_action(FORM_STABLE, session, cookies)
            self.assertIn("設立完了", fake_out.getvalue())

        # 3. 騎手雇用
        FORM_JOCK = {
            "action": "jock_new",
            "name": "タケ"
        }
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            slime_module.slime_action(FORM_JOCK, session, cookies)
            self.assertIn("雇用完了", fake_out.getvalue())

        # 4. ドラゴン購入 (50万G)
        FORM_DRAGON = {
            "action": "buy_dragon",
            "name": "メジロマックイーン",
            "fm": "0", # 牡
            "dist": "1" # 中距離
        }
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            slime_module.slime_action(FORM_DRAGON, session, cookies)
            self.assertIn("購入完了", fake_out.getvalue())

        # データ検証
        import sub_def.file_ops
        owner = sub_def.file_ops.load_user_full("trainer_user")
        # 総費用: 牧場100万 + 厩舎50万 + 騎手50万 + ドラゴン50万 = 250万G
        # 資金: 500万 - 250万 = 250万G
        self.assertEqual(owner["money"], 2500000)

        updated_dragon = load_data_atomically(self.dragon_file_path, self.dragon_lock_dir)
        self.assertEqual(len(updated_dragon["ranch"]), 1)
        self.assertEqual(updated_dragon["ranch"][0]["name"], "トウカイ牧場")
        self.assertEqual(len(updated_dragon["stable"]), 1)
        self.assertEqual(updated_dragon["stable"][0]["name"], "ミホ厩舎")
        self.assertEqual(len(updated_dragon["jock"]), 1)
        self.assertEqual(updated_dragon["jock"][0]["name"], "タケ")
        self.assertEqual(len(updated_dragon["dragon"]), 1)
        self.assertEqual(updated_dragon["dragon"][0]["name"], "メジロマックイーン")

    def test_dragon_race_simulation(self):
        """
        出走登録および自動進行レースシミュレーションテスト
        """
        # 事前に牧場、厩舎、騎手、ドラゴンが揃っている状態を構築
        dragon_data = {
            "ranch": [{"no": 1, "birth": int(time.time()), "name": "ダミー牧場", "town": "城下町", "owner": 101}],
            "stable": [{"no": 1, "birth": int(time.time()), "name": "ダミー厩舎", "town": "城下町", "owner": 101, "emp": 0, "sp": 1}],
            "jock": [
                {"no": 1, "birth": int(time.time()), "name": "ダミー騎手1", "town": "城下町", "owner": 101, "race": 0, "ahead": 50, "back": 50},
                {"no": 2, "birth": int(time.time()), "name": "ダミー騎手2", "town": "城下町", "owner": 101, "race": 0, "ahead": 50, "back": 50},
                {"no": 3, "birth": int(time.time()), "name": "ダミー騎手3", "town": "城下町", "owner": 101, "race": 0, "ahead": 50, "back": 50}
            ],
            "dragon": [
                {"no": 1, "birth": int(time.time()) - 5*86400, "fm": 0, "color": 0, "name": "ドラワン", "town": "城下町", "owner": 101, "stable": 1, "race": 0, "apt": 2000, "sp": 50, "spp": 80, "sr": 40, "srp": 70, "ag": 40, "agp": 70, "pw": 40, "pwp": 70, "hl": 50, "hlp": 70, "fl": 50, "flp": 70, "con": 90, "wt": 50, "gr": 0, "prize": 0},
                {"no": 2, "birth": int(time.time()) - 5*86400, "fm": 1, "color": 1, "name": "ドラツー", "town": "城下町", "owner": 101, "stable": 1, "race": 0, "apt": 2000, "sp": 40, "spp": 80, "sr": 40, "srp": 70, "ag": 40, "agp": 70, "pw": 40, "pwp": 70, "hl": 50, "hlp": 70, "fl": 50, "flp": 70, "con": 90, "wt": 50, "gr": 0, "prize": 0},
                {"no": 3, "birth": int(time.time()) - 5*86400, "fm": 0, "color": 2, "name": "ドラスリー", "town": "城下町", "owner": 101, "stable": 1, "race": 0, "apt": 2000, "sp": 45, "spp": 80, "sr": 40, "srp": 70, "ag": 40, "agp": 70, "pw": 40, "pwp": 70, "hl": 50, "hlp": 70, "fl": 50, "flp": 70, "con": 90, "wt": 50, "gr": 0, "prize": 0}
            ],
            "parent": [],
            "race_0": {
                "rds": [0, 0, 0],
                "entries": [],
                "log": ""
            },
            "race_1": {
                "rds": [0, 0, 0],
                "entries": [],
                "log": ""
            },
            "dralog_0": [],
            "dralog_1": [],
            "dr_time": [int(time.time()) + 10000, int(time.time()) + 10000, int(time.time()) + 10000]
        }
        save_data_atomically(dragon_data, self.dragon_file_path, self.dragon_lock_dir)

        # 3頭すべて出走登録する
        session = {"username": "trainer_user", "csrf_token": "token123"}
        cookies = []
        import io

        # 登録1
        with patch('sys.stdout', new=io.StringIO()):
            slime_module.slime_action({"action": "torace", "dr": "1", "jock": "1", "rcode": "0", "str": "1"}, session, cookies)
        # 登録2 (騎手は別々に分ける)
        with patch('sys.stdout', new=io.StringIO()):
            slime_module.slime_action({"action": "torace", "dr": "2", "jock": "2", "rcode": "0", "str": "1"}, session, cookies)
        # 登録3
        with patch('sys.stdout', new=io.StringIO()):
            slime_module.slime_action({"action": "torace", "dr": "3", "jock": "3", "rcode": "0", "str": "1"}, session, cookies)

        # 登録後確認
        updated_dragon = load_data_atomically(self.dragon_file_path, self.dragon_lock_dir)
        self.assertEqual(len(updated_dragon["race_0"]["entries"]), 3)
        self.assertEqual(updated_dragon["dragon"][0]["race"], 2) # 登録状態になっていること

        # --- レース自動進行シミュレーション ---
        # 1. 出走確定 (Phase 0 -> Phase 1)
        # 更新タイマーを過去にする
        updated_dragon["dr_time"][1] = int(time.time()) - 100
        save_data_atomically(updated_dragon, self.dragon_file_path, self.dragon_lock_dir)

        # トリガーのために slime_view を呼ぶ
        with patch('sys.stdout', new=io.StringIO()):
            slime_module.slime_view({"mode": "rd", "code": "0"}, session, cookies)
        
        # Phase 1 に移行していること (この時点では締め切りのみでログは空)
        updated_dragon = load_data_atomically(self.dragon_file_path, self.dragon_lock_dir)
        self.assertEqual(updated_dragon["race_0"]["rds"][0], 1)
        self.assertEqual(updated_dragon["race_0"]["log"], "")

        # 2. スタート (Phase 1 -> Phase 2)
        updated_dragon["dr_time"][1] = int(time.time()) - 100
        save_data_atomically(updated_dragon, self.dragon_file_path, self.dragon_lock_dir)
        with patch('sys.stdout', new=io.StringIO()):
            slime_module.slime_view({"mode": "rd", "code": "0"}, session, cookies)

        updated_dragon = load_data_atomically(self.dragon_file_path, self.dragon_lock_dir)
        self.assertEqual(updated_dragon["race_0"]["rds"][0], 2)
        self.assertIn("スタートです", updated_dragon["race_0"]["log"])

        # 3. 中間 (Phase 2 -> Phase 3)
        updated_dragon["dr_time"][1] = int(time.time()) - 100
        save_data_atomically(updated_dragon, self.dragon_file_path, self.dragon_lock_dir)
        with patch('sys.stdout', new=io.StringIO()):
            slime_module.slime_view({"mode": "rd", "code": "0"}, session, cookies)

        updated_dragon = load_data_atomically(self.dragon_file_path, self.dragon_lock_dir)
        self.assertEqual(updated_dragon["race_0"]["rds"][0], 3)
        self.assertIn("最初のコーナー", updated_dragon["race_0"]["log"])

        # 4. 後期 (Phase 3 -> Phase 4)
        updated_dragon["dr_time"][1] = int(time.time()) - 100
        save_data_atomically(updated_dragon, self.dragon_file_path, self.dragon_lock_dir)
        with patch('sys.stdout', new=io.StringIO()):
            slime_module.slime_view({"mode": "rd", "code": "0"}, session, cookies)

        updated_dragon = load_data_atomically(self.dragon_file_path, self.dragon_lock_dir)
        self.assertEqual(updated_dragon["race_0"]["rds"][0], 4)
        self.assertIn("後続竜が差を詰め", updated_dragon["race_0"]["log"])

        # 5. 直線・結果確定 (Phase 4 -> Phase 0)
        updated_dragon["dr_time"][1] = int(time.time()) - 100
        save_data_atomically(updated_dragon, self.dragon_file_path, self.dragon_lock_dir)
        with patch('sys.stdout', new=io.StringIO()):
            slime_module.slime_view({"mode": "rd", "code": "0"}, session, cookies)

        updated_dragon = load_data_atomically(self.dragon_file_path, self.dragon_lock_dir)
        # レース結果が確定し、Phase 0 (登録受付中) にリセットされていること
        self.assertEqual(updated_dragon["race_0"]["rds"][0], 0)
        self.assertEqual(len(updated_dragon["race_0"]["entries"]), 0) # エントリークリア
        
        # ドラゴンたちの出走状態がリセットされ、1位のドラゴンには賞金が入っていること
        # また、1着ドラゴンの賞金が加算されている
        has_prize = any(d.get("prize", 0) > 0 for d in updated_dragon["dragon"])
        self.assertTrue(has_prize)

        # 1位のドラゴンのオーナーに賞金が加算されていること
        import sub_def.file_ops
        owner = sub_def.file_ops.load_user_full("trainer_user")
        # 初期資金 500万から、出走登録料(300G*3=900G)を引いて、1着(50万G)+2着(30万G)+3着(20万G) = 100万Gが加算されていること
        # 5,000,000 - 900 + 1,000,000 = 5,999,100
        self.assertEqual(owner["money"], 5999100)

if __name__ == "__main__":
    unittest.main()
