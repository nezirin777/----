import re
import sys
from wtforms import Form, StringField, PasswordField, validators, ValidationError

class DummyMultiDict(dict):
    """
    WTFormsで通常の辞書を formdata として扱うための簡易ラッパークラス。
    """
    def getlist(self, key):
        val = self.get(key)
        if val is None:
            return []
        if isinstance(val, list):
            return val
        return [val]

    def __iter__(self):
        return iter(self.keys())

    def __len__(self):
        return len(self.keys())

# システム予約語 (Windows/Linux)
_RESERVED_WORDS = frozenset({
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"
})

def validate_safe_string(form, field) -> None:
    """
    セキュリティ上のリスク（トラバーサル、予約語、制御文字、絵文字、HTML危険文字）を検証する。
    """
    val = field.data
    if not val:
        return
        
    # ディレクトリトラバーサルの禁止
    if "/" in val or "\\" in val or ".." in val:
        raise ValidationError("ディレクトリトラバーサルを引き起こす文字は使用できません。")
        
    # システム予約語の禁止 (大文字小文字無視)
    upper_val = val.upper()
    if upper_val in _RESERVED_WORDS:
        raise ValidationError("システムで予約されている名前は使用できません。")
        
    # 使用禁止文字 (Perl版: [,:;\t\r\n<>&])
    if re.search(r'[,:;\t\r\n<>&]', val):
        raise ValidationError("使用できない文字（カンマ、コロン、セミコロン、タブ、改行、HTMLタグ文字など）が含まれています。")
        
    # 絵文字や制御文字の検出 (ASCII 32未満の制御文字、サロゲートペア領域)
    if any(ord(c) < 32 or (0xd800 <= ord(c) <= 0xdfff) for c in val):
        raise ValidationError("制御文字や絵文字は使用できません。")

def validate_sjis_encodable(form, field) -> None:
    """
    Shift-JIS (cp932) への変換可能性を検証する。
    """
    val = field.data
    if not val:
        return
    try:
        val.encode("cp932")
    except UnicodeEncodeError:
        raise ValidationError("システムでサポートされていない文字が含まれています。")

def validate_byte_length(min_bytes: int = 0, max_bytes: int = 255):
    """
    Shift-JIS (cp932) エンコード時のバイト数で文字列長を制限する。
    """
    def _validate(form, field) -> None:
        val = field.data
        if not val:
            if min_bytes > 0:
                raise ValidationError("入力してください。")
            return
        try:
            byte_len = len(val.encode("cp932"))
        except UnicodeEncodeError:
            byte_len = len(val.encode("utf-8", errors="replace"))
        
        if byte_len < min_bytes:
            raise ValidationError(f"文字数が少なすぎます（{min_bytes}バイト以上必要。全角は1文字2バイト）")
        if byte_len > max_bytes:
            raise ValidationError(f"文字数が多すぎます（最大{max_bytes}バイトまで。全角は1文字2バイト）")
    return _validate

# 各種フォームの定義

class NewShopForm(Form):
    """
    新規店舗開店フォーム
    """
    sname = StringField("店舗名", [
        validators.InputRequired(message="店舗名を入力してください。"),
        validate_byte_length(4, 20),
        validate_safe_string,
        validate_sjis_encodable
    ])
    name = StringField("経営者名", [
        validators.InputRequired(message="名前を入力してください。"),
        validate_byte_length(1, 12),
        validate_safe_string,
        validate_sjis_encodable
    ])
    pass1 = PasswordField("パスワード", [
        validators.InputRequired(message="パスワードを入力してください。"),
        validate_byte_length(1, 8),  # Perl版は最大8文字
        validators.Regexp(r'^[A-Za-z0-9_\-]+$', message="パスワードは半角英数字、アンダースコア、ハイフンのみ使用できます。"),
        validate_safe_string
    ])
    pass2 = PasswordField("確認パスワード", [
        validators.InputRequired(message="確認パスワードを入力してください。"),
        validators.EqualTo("pass1", message="確認パスワードが一致しません。")
    ])
    icon = StringField("アイコン", [
        validators.Optional(),
        validate_safe_string
    ])
    newkey = StringField("開店キーワード", [
        validators.Optional(),
        validate_safe_string
    ])

class LoginForm(Form):
    """
    ログインフォーム
    """
    nm = StringField("経営者名", [
        validators.InputRequired(message="名前を入力してください。"),
        validate_safe_string
    ])
    pw = PasswordField("パスワード", [
        validators.InputRequired(message="パスワードを入力してください。"),
        validate_safe_string
    ])

class CommentForm(Form):
    """
    店長コメント変更フォーム
    """
    cmt = StringField("コメント", [
        validators.Optional(),
        validate_byte_length(0, 40),  # コメント最大20文字（40バイト）程度
        validate_safe_string,
        validate_sjis_encodable
    ])
