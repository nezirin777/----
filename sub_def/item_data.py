import os
import re
import pickle
from typing import Any

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CGI_PATH = os.path.join(PROJECT_ROOT, "data", "inc-item-data.cgi")
_REBEL_CGI_PATH = os.path.join(PROJECT_ROOT, "data", "inc-rebel-data.cgi")
_CACHE_PATH = os.path.join(PROJECT_ROOT, "data", "item_master.pickle")

# キャッシュ変数 (シングルトンパターン)
_item_master_cache: dict[str, Any] | None = None

def _eval_expression(expr: str, defines: dict[str, Any]) -> Any:
    """
    簡単な数式や変数参照式を安全にパースして評価する
    """
    expr = expr.strip()
    if not expr:
        return ""
    
    # 割り算式の中の変数展開 (例: times/job_book_time_rate)
    for k, v in defines.items():
        if k in expr:
            expr = expr.replace(k, str(v))
            
    # 数式 (例: 12*60*60)
    # 安全に四則演算 (除算を除く) のみを eval する (英字が含まれない場合のみ)
    if re.match(r'^[0-9\+\-\*\(\)\s\.]+$', expr):
        try:
            return eval(expr, {"__builtins__": None}, {})
        except Exception:
            return expr
    return expr

def parse_item_data_cgi(file_paths: list[str]) -> dict[str, Any]:
    """
    DSLテキストファイルを解析して辞書に変換する
    """
    defines = {}
    items_list = []
    items_by_id = {}
    items_by_name = {}
    jobs = {}

    current_section = None
    current_item = None
    current_use = None

    for file_path in file_paths:
        if not os.path.exists(file_path):
            continue

        with open(file_path, "r", encoding="cp932", errors="replace") as f:
            lines = [line.strip() for line in f]

        for line in lines:
            # インラインコメントの除去
            if "#" in line:
                line = line.split("#", 1)[0].strip()
                
            # 空行の無視
            if not line:
                continue

            # セクション切り替えの検出
            if line.upper().startswith("@@DEFINE"):
                current_section = "DEFINE"
                continue
            elif line.upper().startswith("@@ITEM"):
                current_section = "ITEM"
                if current_item:
                    if current_use is not None:
                        current_item["use_effects"].append(current_use)
                        current_use = None
                    items_list.append(current_item)
                current_item = {"use_effects": []}
                continue
            elif line.upper().startswith("@@USE"):
                if current_section == "ITEM" and current_item:
                    if current_use is not None:
                        current_item["use_effects"].append(current_use)
                    current_use = {"use": [], "get": [], "need": []}
                continue

            # 各セクションでのデータ処理
            tokens = re.split(r'\s+', line, maxsplit=1)
            if len(tokens) < 2:
                continue
            
            raw_key, value = tokens[0], tokens[1].strip()
            key_lower = raw_key.lower()

            if current_section == "DEFINE":
                if key_lower == "set":
                    sub_tokens = value.split(None, 1)
                    if len(sub_tokens) == 2:
                        k, v = sub_tokens[0], sub_tokens[1]
                        defines[k] = _eval_expression(v, defines)
                elif key_lower == "job":
                    sub_tokens = value.split(None, 1)
                    if len(sub_tokens) == 2:
                        k, v = sub_tokens[0], sub_tokens[1]
                        jobs[k] = v
                else:
                    # 定義変数は大文字小文字をそのまま保持
                    defines[raw_key] = _eval_expression(value, defines)

            elif current_section == "ITEM":
                if current_use is not None:
                    if key_lower == "use":
                        parts = value.split(None, 1)
                        if len(parts) == 2:
                            current_use["use"].append({
                                "count": int(parts[0]),
                                "name": parts[1]
                            })
                    elif key_lower == "get":
                        parts = value.split(None, 2)
                        if len(parts) >= 2:
                            prob = parts[2].replace("%", "") if len(parts) == 3 else "100"
                            current_use["get"].append({
                                "count": int(parts[0]),
                                "name": parts[1],
                                "probability": int(prob) if prob.isdigit() else 100
                            })
                    elif key_lower == "need":
                        parts = value.split(None, 1)
                        if len(parts) == 2:
                            if "need" not in current_use:
                                current_use["need"] = []
                            current_use["need"].append({
                                "count": int(parts[0]),
                                "name": parts[1]
                            })
                    else:
                        current_use[key_lower] = _eval_expression(value, defines)
                else:
                    if key_lower == "no":
                        current_item["no"] = _parse_number(value, defines)
                    elif key_lower == "code":
                        current_item["code"] = value
                    elif key_lower == "type":
                        type_num = None
                        for k, v in defines.items():
                            if k.startswith("type") and k[4:].isdigit():
                                if str(v) == value:
                                    type_num = int(k[4:])
                                    break
                        if type_num is not None:
                            current_item["type"] = type_num
                        else:
                            current_item["type"] = _parse_number(value, defines)
                    elif key_lower in ("price", "money", "\\"):
                        price = _parse_number(value, defines)
                        current_item["price"] = price
                        if price > 0:
                            if "limit" not in current_item:
                                limit = int(1000000 / price)
                                limit = max(1, min(2000, limit))
                                if limit > 100:
                                    limit = int((limit / 10) + 0.5) * 10
                                current_item["limit"] = limit
                                current_item["wslimit"] = limit
                            if "cost" not in current_item or current_item["cost"] == 0:
                                current_item["cost"] = int(price / 10)
                            if "popular" not in current_item:
                                popular = int(price * 2 * 6 * 6 / 10)
                                current_item["popular"] = popular
                                current_item["point"] = int(popular * 100 / 24 / 36)
                    elif key_lower == "pop":
                        if value.lower().startswith("lv"):
                            lv_val = float(value[2:])
                            if lv_val > 0:
                                popular = int(current_item.get("popular", 0) / lv_val * 5)
                                popular = max(1, popular)
                            else:
                                popular = 0
                            current_item["popular"] = popular
                        else:
                            popular = _parse_time(value, defines)
                            current_item["popular"] = popular
                        current_item["point"] = int(popular * 100 / 24 / 36)
                    elif key_lower == "point":
                        if value.lower().startswith("lv"):
                            lv_val = float(value[2:])
                            current_item["point"] = int(current_item.get("point", 0) * lv_val / 5)
                        else:
                            current_item["point"] = _parse_number(value, defines)
                    elif key_lower == "cost":
                        current_item["cost"] = _parse_number(value, defines)
                    elif key_lower == "base":
                        parts = value.split("/")
                        if len(parts) == 2:
                            current_item["pricebase"] = _parse_number(parts[0], defines)
                            current_item["pricehalf"] = _parse_number(parts[1], defines)
                    elif key_lower == "plus":
                        current_item["plus"] = _parse_time(value, defines)
                    elif key_lower == "scale":
                        current_item["scale"] = value
                    elif key_lower == "param":
                        current_item["param"] = value
                    elif key_lower == "name":
                        current_item["name"] = value
                    elif key_lower == "info":
                        current_item["info"] = value
                    elif key_lower == "limit":
                        parts = value.split("/")
                        limit_part = parts[0]
                        if limit_part.lower().startswith("lv"):
                            lv_val = float(limit_part[2:])
                            current_item["limit"] = int(current_item.get("limit", 0) * lv_val / 5)
                        else:
                            current_item["limit"] = _parse_number(limit_part, defines)
                        
                        if len(parts) == 2:
                            current_item["wslimit"] = _parse_number(parts[1], defines)
                        else:
                            current_item["wslimit"] = current_item["limit"]
                    else:
                        current_item[key_lower] = _eval_expression(value, defines)

    # 最後のアイテムを追加
    if current_item:
        if current_use is not None:
            current_item["use_effects"].append(current_use)
        items_list.append(current_item)

    # O(1) 検索用インデックスの構築
    for item in items_list:
        item_id = item.get("no")
        item_name = item.get("name")
        if item_id is not None:
            items_by_id[item_id] = item
        if item_name:
            items_by_name[item_name] = item

    return {
        "defines": defines,
        "jobs": jobs,
        "items": items_list,
        "items_by_id": items_by_id,
        "items_by_name": items_by_name
    }

def _parse_time(val: str, defines: dict[str, Any]) -> int:
    """
    Perl の GetTime 相当。10d, -20m などの時間表記を数値（秒数）に変換する。
    """
    val = val.strip()
    if not val:
        return 0
    if val in defines:
        val = str(defines[val])

    # 数値と単位のパース
    m = re.match(r'^([\-\d\.]+)(|[a-zA-Z]+)$', val)
    if m:
        num = float(m.group(1))
        unit = m.group(2).lower()
        if unit == 'm':
            num *= 60
        elif unit == 'h':
            num *= 3600
        elif unit == 'd':
            num *= 86400
        elif unit == 'k':
            num *= 1000
        return int(num)
    return 0

def _parse_number(val: str, defines: dict[str, Any]) -> int:
    """
    Perl の GetNumber 相当。
    """
    val = val.strip()
    if not val:
        return 0
    if val in defines:
        val = str(defines[val])

    m = re.match(r'^([\-\d\.]+)(|m|h|d|k|%)$', val, re.IGNORECASE)
    if m:
        num = float(m.group(1))
        unit = m.group(2).lower()
        if unit == 'm':
            num *= 60
        elif unit == 'h':
            num *= 3600
        elif unit == 'd':
            num *= 86400
        elif unit == 'k':
            num *= 1000
        elif unit == '%':
            num *= 10
        return int(num)
    
    return _eval_expression(val, defines)

def load_item_master() -> dict[str, Any]:
    """
    キャッシュを読み込む。原本が更新されていたりキャッシュが無ければ再構築する。
    """
    global _item_master_cache
    if _item_master_cache is not None:
        return _item_master_cache

    need_rebuild = False
    if not os.path.exists(_CACHE_PATH):
        need_rebuild = True
    else:
        cache_mtime = os.path.getmtime(_CACHE_PATH)
        # 原本ファイルの更新時刻と比較
        for cgi_p in (_CGI_PATH, _REBEL_CGI_PATH):
            if os.path.exists(cgi_p):
                if os.path.getmtime(cgi_p) > cache_mtime:
                    need_rebuild = True
                    break

    if need_rebuild:
        # 再パースとキャッシュ書き出し
        data = parse_item_data_cgi([_CGI_PATH, _REBEL_CGI_PATH])
        os.makedirs(os.path.dirname(_CACHE_PATH), exist_ok=True)
        with open(_CACHE_PATH, "wb") as f:
            pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)
        _item_master_cache = data
    else:
        # キャッシュのロード
        with open(_CACHE_PATH, "rb") as f:
            _item_master_cache = pickle.load(f)

    return _item_master_cache

def get_item_by_id(item_id: int) -> dict[str, Any] | None:
    master = load_item_master()
    return master["items_by_id"].get(item_id)

def get_item_by_name(name: str) -> dict[str, Any] | None:
    master = load_item_master()
    return master["items_by_name"].get(name)

def get_all_items() -> list[dict[str, Any]]:
    master = load_item_master()
    return master["items"]

def get_define(key: str, default: Any = None) -> Any:
    master = load_item_master()
    return master["defines"].get(key, default)
