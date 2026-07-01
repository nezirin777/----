import os
import sys
import unittest
import time
import shutil
import tempfile

# パスを通す
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

from exLock import exLock
from sub_def.file_ops import save_data_atomically, load_data_atomically
from sub_def.crypto import hash_password, verify_password, create_session_cookie, get_session, verify_csrf_token
from sub_def.validation import LoginForm, NewShopForm, DummyMultiDict

class TestExLock(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="test_lock_")

    def tearDown(self):
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_lock_and_unlock(self):
        lock_path = os.path.join(self.test_dir, "mylock")
        lock = exLock(lock_path)
        
        # 最初のロック取得は成功するはず
        self.assertTrue(lock.lock())
        self.assertTrue(os.path.exists(lock_path))
        
        # 同一プロセスでの二重ロックは再入可能なので成功するはず
        lock2 = exLock(lock_path, timeout_seconds=0.2)
        self.assertTrue(lock2.lock())
        
        # 最初のロック2のアンロックだけではまだロックは維持されるはず (カウントが2から1へ)
        lock2.unlock()
        self.assertTrue(os.path.exists(lock_path))
        
        # もう一度アンロックして完全に解除される
        lock.unlock()
        self.assertFalse(os.path.exists(lock_path))
        
        # 解除後は新規に取得できるはず
        self.assertTrue(lock2.lock())
        lock2.unlock()

    def test_lock_expiration(self):
        lock_path = os.path.join(self.test_dir, "expire_lock")
        # 有効期限 0.5 秒のロックを作成
        lock = exLock(lock_path, expire_seconds=0.5)
        self.assertTrue(lock.lock())
        
        # 1秒待機
        time.sleep(0.8)
        
        # 新しいロックが期限切れを検知して強制解除＆取得できるはず
        lock2 = exLock(lock_path, timeout_seconds=1.0, expire_seconds=0.5)
        self.assertTrue(lock2.lock())
        lock2.unlock()

class TestFileOps(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="test_file_")
        self.file_path = os.path.join(self.test_dir, "play.json")
        self.lock_dir = os.path.join(self.test_dir, "lock")

    def tearDown(self):
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_atomic_save_and_load(self):
        test_data = {"key": "value", "number": 123, "nested": {"a": 1}}
        
        # 保存
        save_data_atomically(test_data, self.file_path, self.lock_dir)
        self.assertTrue(os.path.exists(self.file_path))
        
        # ロード
        loaded = load_data_atomically(self.file_path, self.lock_dir)
        self.assertEqual(loaded, test_data)

class TestCrypto(unittest.TestCase):
    def test_password_hash(self):
        password = "mySecretPassword123"
        hashed = hash_password(password)
        
        # 正しいパスワード
        self.assertTrue(verify_password(password, hashed))
        # 誤ったパスワード
        self.assertFalse(verify_password("wrongpassword", hashed))

    def test_session_cookie(self):
        username = "testuser"
        cookie_str = create_session_cookie(username)
        
        # クッキーのパースと検証
        # HTTP_COOKIE 環境変数にクッキー値をエミュレート
        cookie_val = cookie_str.split("Set-Cookie: ")[1].split(";")[0]
        session = get_session(cookie_str=cookie_val)
        
        self.assertIsNotNone(session)
        self.assertEqual(session["username"], username)
        self.assertIn("csrf_token", session)

        # CSRFトークン検証
        token = session["csrf_token"]
        self.assertTrue(verify_csrf_token(token, session))
        self.assertFalse(verify_csrf_token("invalid_token", session))

class TestValidation(unittest.TestCase):
    def test_login_form_validation(self):
        # 正常系
        form = LoginForm(DummyMultiDict({"nm": "testuser", "pw": "password"}))
        self.assertTrue(form.validate())
        
        # 異常系 (ディレクトリトラバーサル)
        form = LoginForm(DummyMultiDict({"nm": "../test", "pw": "password"}))
        self.assertFalse(form.validate())
        self.assertIn("nm", form.errors)
        
        # 異常系 (予約語 NUL)
        form = LoginForm(DummyMultiDict({"nm": "NUL", "pw": "password"}))
        self.assertFalse(form.validate())

    def test_new_shop_form_validation(self):
        # 正常系
        form = NewShopForm(DummyMultiDict({
            "sname": "テスト店舗名",
            "name": "経営者名",
            "pass1": "pass123",
            "pass2": "pass123",
            "icon": "1"
        }))
        self.assertTrue(form.validate())
        
        # 異常系 (パスワード不一致)
        form = NewShopForm(DummyMultiDict({
            "sname": "テスト店舗名",
            "name": "経営者名",
            "pass1": "pass123",
            "pass2": "different",
            "icon": "1"
        }))
        self.assertFalse(form.validate())
        
        # 異常系 (Shift-JIS非互換文字など)
        # 絵文字
        form = NewShopForm(DummyMultiDict({
            "sname": "テスト店舗✨",
            "name": "経営者名",
            "pass1": "pass123",
            "pass2": "pass123",
            "icon": "1"
        }))
        self.assertFalse(form.validate())

if __name__ == "__main__":
    unittest.main()
