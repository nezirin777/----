import os
import time
import shutil
import json
from typing import Any

# プロセス内でのロック数を追跡する辞書 (再入可能ロックのサポート用)
_process_locks: dict[str, int] = {}

class exLock:
    """
    os.mkdir の原子性を利用したディレクトリベースの排他制御（Mutex）クラス。
    プロセス内での再入（二重ロック）をサポートする。
    """
    def __init__(self, lock_dir: str, timeout_seconds: float = 10.0, expire_seconds: float = 60.0) -> None:
        self.lock_dir = os.path.abspath(lock_dir)
        self.timeout_seconds = timeout_seconds
        self.expire_seconds = expire_seconds
        self.is_locked = False

    def lock(self) -> bool:
        # 同一プロセス内ですでにロックを取得している場合はカウントアップして成功とする
        if self.lock_dir in _process_locks:
            _process_locks[self.lock_dir] += 1
            self.is_locked = True
            return True

        start_time = time.time()
        info_file = os.path.join(self.lock_dir, "lock.json")

        while True:
            try:
                # 原子的にディレクトリを作成
                os.makedirs(self.lock_dir, exist_ok=False)
                self.is_locked = True
                _process_locks[self.lock_dir] = 1
                
                # ロック情報を書き込み
                lock_info = {
                    "time": time.time(),
                    "pid": os.getpid()
                }
                try:
                    with open(info_file, "w", encoding="utf-8") as f:
                        json.dump(lock_info, f)
                except Exception:
                    # 情報書き込み失敗時はロック解除してやり直す
                    self.unlock(force=True)
                    return False
                
                return True

            except FileExistsError:
                # 既にロックが存在する場合、同一PIDによるものか検証
                try:
                    if os.path.exists(info_file):
                        with open(info_file, "r", encoding="utf-8") as f:
                            info = json.load(f)
                            if info.get("pid") == os.getpid():
                                # 同一プロセスの多重ロックを検出
                                _process_locks[self.lock_dir] = _process_locks.get(self.lock_dir, 0) + 1
                                self.is_locked = True
                                return True
                    else:
                        # lock.json がない場合（前回の解放時のフォルダ残骸またはDelete Pending状態）
                        # ロック空きとみなして情報を書き込み、取得成功とする
                        lock_info = {
                            "time": time.time(),
                            "pid": os.getpid()
                        }
                        with open(info_file, "w", encoding="utf-8") as f:
                            json.dump(lock_info, f)
                        _process_locks[self.lock_dir] = 1
                        self.is_locked = True
                        return True
                except Exception:
                    pass

                # 有効期限（expire）をチェック
                try:
                    if os.path.exists(info_file):
                        with open(info_file, "r", encoding="utf-8") as f:
                            info = json.load(f)
                            lock_time = info.get("time", 0.0)
                    else:
                        # lock.json がない場合は、ディレクトリ作成時刻を使用
                        lock_time = os.path.getmtime(self.lock_dir)

                    # ロックの有効期限が切れているか
                    if time.time() - lock_time > self.expire_seconds:
                        # 期限切れロックを強制解除
                        self.unlock(force=True)
                        # ループの最初に戻って os.makedirs を試みる
                        continue
                except Exception:
                    # 検証中のエラーは無視してリトライへ
                    pass

                # タイムアウト判定
                if time.time() - start_time > self.timeout_seconds:
                    return False

                # 0.1秒待機してリトライ
                time.sleep(0.1)

    def unlock(self, force: bool = False) -> None:
        if self.lock_dir in _process_locks and not force:
            _process_locks[self.lock_dir] -= 1
            if _process_locks[self.lock_dir] > 0:
                self.is_locked = False
                return
            del _process_locks[self.lock_dir]

        if os.path.exists(self.lock_dir):
            try:
                shutil.rmtree(self.lock_dir)
            except Exception:
                # 削除に失敗した場合は無視（他のスレッド/プロセスが削除した可能性もある）
                pass
        self.is_locked = False

    def __enter__(self) -> "exLock":
        if not self.lock():
            raise RuntimeError(f"Lock acquisition timeout: {self.lock_dir}")
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.unlock()
