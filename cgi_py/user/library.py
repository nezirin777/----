import os
import sys
from sub_def.item_data import load_item_master
from sub_def.utils import print_html, error, redirect

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def library_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    図書館画面 (GET)
    """
    username = session.get("username")

    # クエリパラメータから選択されたアイテムIDを取得
    selected_id_str = FORM.get("item_id", "")
    selected_id = None
    if selected_id_str.isdigit():
        selected_id = int(selected_id_str)

    master = load_item_master()
    items = master["items"]
    jobs = master["jobs"]

    selected_item = None
    if selected_id is not None:
        for item in items:
            if item.get("no") == selected_id:
                selected_item = item
                break

    # レシピ逆引きデータの生成
    # 1. あるアイテムを材料(use)として使用する他のアイテムのレシピ
    # 2. あるアイテムを成果物(get)として作成する他のアイテム의レシピ
    used_in_recipes = [] # このアイテムを材料として使うレシピ
    created_by_recipes = [] # このアイテムを作成できるレシピ

    if selected_item:
        selected_name = selected_item.get("name")
        for item in items:
            for effect in item.get("use_effects", []):
                # このアイテムが get に含まれるか？ (作成レシピ)
                is_creator = False
                for g in effect.get("get", []):
                    if g.get("name") == selected_name:
                        is_creator = True
                        break
                
                # このアイテムが use に含まれるか？ (材料レシピ。ただし、自分自身の効果は除く)
                is_material = False
                if item.get("name") != selected_name:
                    for u in effect.get("use", []):
                        if u.get("name") == selected_name:
                            is_material = True
                            break

                if is_creator:
                    created_by_recipes.append({
                        "item_no": item.get("no"),
                        "item_name": item.get("name"),
                        "effect": effect
                    })
                if is_material:
                    used_in_recipes.append({
                        "item_no": item.get("no"),
                        "item_name": item.get("name"),
                        "effect": effect
                    })

    # 商品検索用リスト (名前とIDのみ)
    search_items = []
    for item in items:
        search_items.append({
            "no": item.get("no"),
            "name": item.get("name")
        })

    # 検索キーワード
    q = FORM.get("q", "").strip()
    search_results = []
    if q:
        for item in items:
            name = item.get("name", "")
            info = item.get("info", "")
            if q.lower() in name.lower() or q.lower() in info.lower():
                search_results.append(item)

    context = {
        "title": "図書館",
        "username": username,
        "items": search_items,
        "selected_item": selected_item,
        "used_in_recipes": used_in_recipes,
        "created_by_recipes": created_by_recipes,
        "jobs": jobs,
        "q": q,
        "search_results": search_results,
        "items_raw": items,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("library.html", context, cookies_to_set)
