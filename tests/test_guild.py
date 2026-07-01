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

import cgi_py.shop.guild as guild_module
from sub_def.file_ops import save_data_atomically, load_data_atomically

class TestGuildActions(unittest.TestCase):
    def setUp(self):
        # 一時ディレクトリ作成
        self.test_dir = tempfile.mkdtemp(prefix="test_guild_")
        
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

        self.guild_file_path = os.path.join(self.test_dir, "data", "guild.json")
        self.guild_lock_dir = os.path.join(self.test_dir, "data", "locks", "guild_lock")

        # モジュール内のパス変数を上書き
        self.orig_guild_json_path = guild_module.GUILD_JSON_PATH
        self.orig_guild_lock_dir = guild_module.GUILD_LOCK_DIR
        self.orig_project_root = guild_module.PROJECT_ROOT

        guild_module.GUILD_JSON_PATH = self.guild_file_path
        guild_module.GUILD_LOCK_DIR = self.guild_lock_dir
        guild_module.PROJECT_ROOT = self.test_dir

        # ダミーのユーザーデータ構築
        self.play_data = {
            "users": [
                {
                    "id": 101,
                    "name": "guild_leader",
                    "shopname": "団長の店",
                    "money": 500000,
                    "dignity": 20, # 爵位（結成条件16以上クリア）
                    "guild": "",
                    "icon": 1,
                    "time": time.time() - 3600 * 24,
                    "user": {}
                },
                {
                    "id": 102,
                    "name": "guild_member",
                    "shopname": "隊員の店",
                    "money": 200000,
                    "dignity": 10,
                    "guild": "",
                    "icon": 2,
                    "time": time.time() - 3600 * 24,
                    "user": {}
                },
                {
                    "id": 103,
                    "name": "guild_victim",
                    "shopname": "標的の店",
                    "money": 300000,
                    "dignity": 10,
                    "guild": "",
                    "icon": 3,
                    "time": time.time() - 3600 * 24,
                    "user": {}
                }
            ]
        }
        for u in self.play_data["users"]:
            sub_def.file_ops.save_user_full(u["name"], u)

        # ダミーの guild.json 構築
        self.guild_data = {
            "guilds": {},
            "entries": [],
            "global_logs": []
        }
        save_data_atomically(self.guild_data, self.guild_file_path, self.guild_lock_dir)

    def tearDown(self):
        # パス設定の復元
        import sub_def.file_ops
        sub_def.file_ops.SAVE_DATA_DIR = self.orig_save_data_dir
        sub_def.file_ops.SYSTEM_JSON_PATH = self.orig_system_json_path
        sub_def.file_ops.SYSTEM_LOCK_DIR = self.orig_system_lock_dir
        sub_def.file_ops.USERS_INDEX_PATH = self.orig_users_index_path
        sub_def.file_ops.USERS_INDEX_LOCK_DIR = self.orig_users_index_lock_dir
        sub_def.file_ops.USERS_DETAIL_DIR = self.orig_users_detail_dir
        sub_def.file_ops.USERS_DETAIL_LOCK_DIR = self.orig_users_detail_lock_dir

        guild_module.GUILD_JSON_PATH = self.orig_guild_json_path
        guild_module.GUILD_LOCK_DIR = self.orig_guild_lock_dir
        guild_module.PROJECT_ROOT = self.orig_project_root
        
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    @patch("cgi_py.shop.guild.print_html")
    @patch("cgi_py.shop.guild.error")
    def test_guild_build(self, mock_error, mock_print_html):
        """ ギルドの新規結成 """
        # ダミー画像アップロードオブジェクト
        upfile_mock = MagicMock()
        upfile_mock.filename = "guild.gif"
        upfile_mock.type = "image/gif"
        upfile_mock.value = b"GIF89a_test_image_data"

        form_data = {
            "action": "build",
            "code": "red",
            "name": "紅の翼ギルド",
            "shortname": "紅の翼",
            "dealrate": "150", # 15%
            "feerate": "30",   # 3%
            "member": "団員",
            "comment": "天空を翔ける",
            "appeal": "商人としての誇りを胸に",
            "needed": "どなたでもどうぞ",
            "url": "http://redwing.jp",
            "upfile": upfile_mock,
            "csrf_token": "valid_token"
        }

        session = {"username": "guild_leader", "csrf_token": "valid_token"}

        # 結成実行
        guild_module.guild_action(form_data, session, [])

        # エラーが呼ばれていないこと
        mock_error.assert_not_called()
        
        # 成功画面が呼ばれていること
        mock_print_html.assert_called_once()
        self.assertEqual(mock_print_html.call_args[0][0], "guild_success.html")

        # 保存データの検証
        import sub_def.file_ops
        leader_user = sub_def.file_ops.load_user_full("guild_leader")
        guild_loaded = load_data_atomically(self.guild_file_path, self.guild_lock_dir)

        # プレイヤーのギルドコードが設定されていること
        self.assertEqual(leader_user["guild"], "red")

        # ギルド詳細データが設定されていること
        guilds = guild_loaded["guilds"]
        self.assertIn("red", guilds)
        self.assertEqual(guilds["red"]["name"], "紅の翼ギルド")
        self.assertEqual(guilds["red"]["leader"], 101)
        self.assertEqual(guilds["red"]["money"], 0)
        self.assertEqual(guilds["red"]["atk"], 100)

        # 画像ファイルが正しく保存されたか
        img_path = os.path.join(self.test_dir, "image", "guild", "red.gif")
        self.assertTrue(os.path.exists(img_path))

    @patch("cgi_py.shop.guild.print_html")
    @patch("cgi_py.shop.guild.error")
    def test_guild_fund_and_permit(self, mock_error, mock_print_html):
        """ 寄付と入団許可・入団 """
        # まずダミーでギルドをあらかじめ構築しておく
        guild_loaded = load_data_atomically(self.guild_file_path, self.guild_lock_dir)
        guild_loaded["guilds"]["red"] = {
            "name": "紅の翼ギルド",
            "shortname": "紅の翼",
            "dealrate": 150,
            "feerate": 30,
            "member": "団員",
            "comment": "天空を翔ける",
            "appeal": "紹介文",
            "needed": "条件",
            "url": "",
            "leader": 101,
            "money": 50000,
            "in": 50000,
            "out": 0,
            "atk": 100,
            "def": 100,
            "bbs": []
        }
        save_data_atomically(guild_loaded, self.guild_file_path, self.guild_lock_dir)

        import sub_def.file_ops
        leader_user = sub_def.file_ops.load_user_full("guild_leader")
        leader_user["guild"] = "red"
        sub_def.file_ops.save_user_full("guild_leader", leader_user)

        # 1. 寄付のテスト
        fund_form = {
            "action": "fund",
            "cnt1": "0",
            "cnt2": "150000" # 150,000G寄付
        }
        guild_module.guild_action(fund_form, {"username": "guild_leader"}, [])

        mock_error.assert_not_called()

        # 資金残高検証 (手持ち 500k -> 350k。ギルド資金 50k -> 200k)
        import sub_def.file_ops
        leader_user = sub_def.file_ops.load_user_full("guild_leader")
        guild_loaded = load_data_atomically(self.guild_file_path, self.guild_lock_dir)
        self.assertEqual(leader_user["money"], 350000)
        self.assertEqual(guild_loaded["guilds"]["red"]["money"], 200000)

        # 2. 手元資金残高10万未満の寄付 (エラーになるはず)
        mock_error.reset_mock()
        fund_error_form = {
            "action": "fund",
            "cnt1": "300000" # 300,000G寄付しようとする (残金350kなので、引くと50kになり10万G未満になる)
        }
        guild_module.guild_action(fund_error_form, {"username": "guild_leader"}, [])
        mock_error.assert_called_once()
        self.assertIn("手元資金に残す必要があります", mock_error.call_args[0][0])

        # 3. 入団許可付与 (102のユーザーを許可)
        mock_error.reset_mock()
        permit_form = {
            "action": "permit_entry",
            "player_id": "102"
        }
        guild_module.guild_action(permit_form, {"username": "guild_leader"}, [])
        mock_error.assert_not_called()

        # 許可エントリの検証
        guild_loaded = load_data_atomically(self.guild_file_path, self.guild_lock_dir)
        self.assertEqual(len(guild_loaded["entries"]), 1)
        self.assertEqual(guild_loaded["entries"][0]["id"], 102)
        self.assertEqual(guild_loaded["entries"][0]["guild"], "red")

        # 4. 入団実行 (102のユーザーが入団)
        join_form = {
            "action": "join",
            "guild": "red"
        }
        guild_module.guild_action(join_form, {"username": "guild_member"}, [])
        mock_error.assert_not_called()

        import sub_def.file_ops
        member_user = sub_def.file_ops.load_user_full("guild_member")
        guild_loaded = load_data_atomically(self.guild_file_path, self.guild_lock_dir)

        # 所属ギルドが red になり、初期肩書きが設定されていること
        self.assertEqual(member_user["guild"], "red")
        self.assertEqual(member_user["user"]["_so_e"], "団員")
        # 許可エントリが消費されて空であること
        self.assertEqual(len(guild_loaded["entries"]), 0)

    @patch("cgi_py.shop.guild.print_html")
    @patch("cgi_py.shop.guild.error")
    def test_guild_naming_and_fire(self, mock_error, mock_print_html):
        """ 肩書き命名と除名 """
        guild_loaded = load_data_atomically(self.guild_file_path, self.guild_lock_dir)
        guild_loaded["guilds"]["red"] = {
            "name": "紅の翼ギルド",
            "shortname": "紅の翼",
            "leader": 101,
            "military_advisor": None
        }
        save_data_atomically(guild_loaded, self.guild_file_path, self.guild_lock_dir)

        import sub_def.file_ops
        leader_user = sub_def.file_ops.load_user_full("guild_leader")
        leader_user["guild"] = "red"
        sub_def.file_ops.save_user_full("guild_leader", leader_user)

        member_user = sub_def.file_ops.load_user_full("guild_member")
        member_user["guild"] = "red"
        sub_def.file_ops.save_user_full("guild_member", member_user)

        # 1. 肩書き命名 (102の店長を「親衛隊長」に)
        name_form = {
            "action": "member_name",
            "member_id": "102",
            "title_name": "親衛隊長"
        }
        guild_module.guild_action(name_form, {"username": "guild_leader"}, [])
        mock_error.assert_not_called()

        import sub_def.file_ops
        member_user = sub_def.file_ops.load_user_full("guild_member")
        self.assertEqual(member_user["user"]["_so_e"], "親衛隊長")

        # 2. 除名処分 (102を除名)
        fire_form = {
            "action": "member_fire",
            "member_id": "102",
            "verify_leave": "leave"
        }
        guild_module.guild_action(fire_form, {"username": "guild_leader"}, [])
        mock_error.assert_not_called()

        member_user = sub_def.file_ops.load_user_full("guild_member")
        self.assertEqual(member_user["guild"], "")
        self.assertNotIn("_so_e", member_user["user"])

    @patch("cgi_py.shop.guild.print_html")
    @patch("cgi_py.shop.guild.error")
    def test_guild_break_and_destroy(self, mock_error, mock_print_html):
        """ ギルド襲撃 (ブレイク) と滅亡 """
        # 自ギルド(red)と敵ギルド(blue)を用意
        guild_loaded = load_data_atomically(self.guild_file_path, self.guild_lock_dir)
        guild_loaded["guilds"]["red"] = {
            "name": "紅の翼ギルド", "shortname": "紅の翼", "leader": 101,
            "money": 100000, "in": 100000, "out": 0, "atk": 300, "def": 100, "bbs": []
        }
        # blueは資金を多くしておくが、防御は低くして勝ちやすくする
        guild_loaded["guilds"]["blue"] = {
            "name": "青の翼ギルド", "shortname": "青の翼", "leader": 103,
            "money": 300000, "in": 300000, "out": 0, "atk": 100, "def": 50, "bbs": []
        }
        save_data_atomically(guild_loaded, self.guild_file_path, self.guild_lock_dir)

        import sub_def.file_ops
        leader_user = sub_def.file_ops.load_user_full("guild_leader")
        leader_user["guild"] = "red"
        leader_user["user"]["_so_e"] = "団長"
        sub_def.file_ops.save_user_full("guild_leader", leader_user)

        victim_user = sub_def.file_ops.load_user_full("guild_victim")
        victim_user["guild"] = "blue"
        victim_user["user"]["_so_e"] = "敵ボス"
        sub_def.file_ops.save_user_full("guild_victim", victim_user)

        # 襲撃 (break) 実行
        break_form = {
            "action": "break",
            "tg": "blue"
        }
        
        # 乱数の固定（勝利確定にするためにパワー差をプラスにする）
        with patch("random.randint", return_value=10):
            guild_module.guild_action(break_form, {"username": "guild_leader"}, [])

        mock_error.assert_not_called()

        import sub_def.file_ops
        guild_loaded = load_data_atomically(self.guild_file_path, self.guild_lock_dir)
        leader_user = sub_def.file_ops.load_user_full("guild_leader")

        # パワー差: 300 - 50 + 10 = 260
        # 強奪額: int((300,000 + 1,000,000) * 260 / 1600) = int(1,300,000 * 0.1625) = 211,250 G
        # 標的ギルド残高: 300k - 211,250 = 88,750 G
        self.assertIn("blue", guild_loaded["guilds"]) # まだ破産していないので残っているはず
        self.assertEqual(guild_loaded["guilds"]["blue"]["money"], 88750)

        # 自ギルド獲得額 (211,250 * 0.9 = 190,125G) -> 100k + 190,125 = 290,125 G
        self.assertEqual(guild_loaded["guilds"]["red"]["money"], 290125)

        # プレイヤー獲得報奨金 (211,250 * 0.1 + 1000 = 22,125G) -> 手持ち 500k -> 522,125 G
        self.assertEqual(leader_user["money"], 522125)

        # 時間消費 (timeが3時間増える)
        self.assertGreater(leader_user["time"], 0)

        # --- ギルド滅亡のテスト ---
        # 敵ギルドの資金を微小にして一撃で破産・滅亡するようにする
        guild_loaded = load_data_atomically(self.guild_file_path, self.guild_lock_dir)
        guild_loaded["guilds"]["blue"]["money"] = 1000
        save_data_atomically(guild_loaded, self.guild_file_path, self.guild_lock_dir)

        # プレイヤーの行動時間を回復させておく
        import sub_def.file_ops
        leader_user = sub_def.file_ops.load_user_full("guild_leader")
        leader_user["time"] = time.time() - 3600 * 24
        sub_def.file_ops.save_user_full("guild_leader", leader_user)

        # 再び襲撃
        with patch("random.randint", return_value=10):
            guild_module.guild_action(break_form, {"username": "guild_leader"}, [])

        guild_loaded = load_data_atomically(self.guild_file_path, self.guild_lock_dir)
        victim_user = sub_def.file_ops.load_user_full("guild_victim")

        # blueギルドが滅亡して削除されていること
        self.assertNotIn("blue", guild_loaded["guilds"])

        # 被害者プレイヤーのギルド所属がクリアされていること
        self.assertEqual(victim_user["guild"], "")
        self.assertNotIn("_so_e", victim_user["user"])

        # 自ギルドの防御力が増強されていること (100 * 1.5 = 150)
        self.assertEqual(guild_loaded["guilds"]["red"]["def"], 150)

if __name__ == "__main__":
    unittest.main()
