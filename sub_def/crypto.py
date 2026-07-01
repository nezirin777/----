import os
import hmac
import hashlib
import json
import base64
import time
import secrets
from http import cookies
from typing import Any

# セッション署名用の秘密鍵。存在しない場合は自動生成して保存する。
_KEY_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "secret.key")

def _get_secret_key() -> bytes:
    if os.path.exists(_KEY_FILE):
        with open(_KEY_FILE, "rb") as f:
            return f.read()
    else:
        key = secrets.token_bytes(32)
        os.makedirs(os.path.dirname(_KEY_FILE), exist_ok=True)
        with open(_KEY_FILE, "wb") as f:
            f.write(key)
        return key

_SECRET_KEY = _get_secret_key()

def hash_password(password: str) -> str:
    """
    パスワードをセキュアにハッシュ化する（ソルト付き SHA-256）。
    """
    salt = secrets.token_hex(16)
    hash_val = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return f"sha256:{salt}:{hash_val}"

def verify_password(password: str, hashed_password: str) -> bool:
    """
    パスワードを検証する。Perl版のレガシーな crypt 形式と Python版の新形式の両方を検証する。
    """
    if hashed_password.startswith("sha256:"):
        # Python版新形式
        try:
            _, salt, hash_val = hashed_password.split(":")
            expected = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
            return hmac.compare_digest(hash_val, expected)
        except ValueError:
            return False
    else:
        # Perl版レガシー形式の検証（Windows/Linux互換考慮）
        # Windows環境では Python の crypt モジュールが使えないため、
        # もし os.name != 'nt' (Linux等) で crypt がインポートできる場合は試みる。
        try:
            import crypt
            # crypt.crypt() はハッシュ化された文字列をソルトとして渡すことで検証可能
            return hmac.compare_digest(crypt.crypt(password, hashed_password), hashed_password)
        except ImportError:
            # Windows環境または crypt が使えない場合
            # 移行データ作成時にパスワードを平文化または新形式に変換することを推奨。
            # ここでは平文比較または簡易互換比較を行う
            return password == hashed_password

def create_session_cookie(username: str, session_id: str | None = None) -> str:
    """
    暗号署名付きセッションを作成し、Set-Cookie ヘッダー用の文字列を返す。
    """
    session_id = session_id or secrets.token_hex(16)
    csrf_token = secrets.token_hex(16)
    expires = time.time() + 3600 * 24 * 7  # 7日間有効

    session_data = {
        "username": username,
        "session_id": session_id,
        "csrf_token": csrf_token,
        "expires": expires
    }

    # JSONシリアライズしてBase64エンコード
    serialized = base64.b64encode(json.dumps(session_data).encode("utf-8"))
    
    # HMAC-SHA256 で署名
    signature = hmac.new(_SECRET_KEY, serialized, hashlib.sha256).digest()
    signature_b64 = base64.b64encode(signature)

    # クッキー値は "データ.署名"
    cookie_value = f"{serialized.decode('utf-8')}.{signature_b64.decode('utf-8')}"
    
    cookie = cookies.SimpleCookie()
    cookie["session"] = cookie_value
    cookie["session"]["path"] = "/"
    cookie["session"]["httponly"] = True
    # 本番環境に合わせて Secure 属性の付与などを検討
    
    return cookie.output()

def get_session(cookie_str: str | None = None) -> dict | None:
    """
    クッキーからセッションを読み込み、署名と有効期限を検証してセッションデータを返す。
    """
    if not cookie_str:
        cookie_str = os.environ.get("HTTP_COOKIE", "")

    cookie = cookies.SimpleCookie()
    cookie.load(cookie_str)
    
    if "session" not in cookie:
        return None

    cookie_value = cookie["session"].value
    if "." not in cookie_value:
        return None

    try:
        serialized_b64, signature_b64 = cookie_value.split(".", 1)
        serialized = base64.b64decode(serialized_b64.encode("utf-8"))
        signature = base64.b64decode(signature_b64.encode("utf-8"))

        # 署名検証
        expected_signature = hmac.new(_SECRET_KEY, serialized_b64.encode("utf-8"), hashlib.sha256).digest()
        if not hmac.compare_digest(signature, expected_signature):
            return None

        # データ復元
        session_data = json.loads(serialized.decode("utf-8"))
        
        # 有効期限検証
        if time.time() > session_data.get("expires", 0):
            return None

        return session_data
    except Exception:
        return None

def verify_csrf_token(form_token: str | None, session: dict | None) -> bool:
    """
    送信されたCSRFトークンを検証する。
    """
    if not session:
        return False
    session_token = session.get("csrf_token")
    if not session_token or not form_token:
        return False
    return hmac.compare_digest(form_token, session_token)

def refresh_csrf_token(session: dict) -> str:
    """
    セッション内のCSRFトークンを更新し、新しいセッションクッキーの文字列を返す。
    """
    session["csrf_token"] = secrets.token_hex(16)
    
    # 再署名
    serialized = base64.b64encode(json.dumps(session).encode("utf-8"))
    signature = hmac.new(_SECRET_KEY, serialized, hashlib.sha256).digest()
    signature_b64 = base64.b64encode(signature)

    cookie_value = f"{serialized.decode('utf-8')}.{signature_b64.decode('utf-8')}"
    
    cookie = cookies.SimpleCookie()
    cookie["session"] = cookie_value
    cookie["session"]["path"] = "/"
    cookie["session"]["httponly"] = True
    
    return cookie.output()
