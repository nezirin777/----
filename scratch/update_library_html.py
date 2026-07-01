import os

def main():
    filepath = os.path.join("templates", "library.html")
    with open(filepath, "r", encoding="utf-8") as f:
        lines = f.readlines()

    # 置換部分の HTML を定義
    new_html = """        <!-- タブコンテンツ 1: アイテム図鑑 -->
        <div id="tab-items" class="tab-content">
            <div class="library-container">
                <!-- 左：商品リスト＆検索 -->
                <div class="library-sidebar">
                    <!-- 簡易検索 -->
                    <form class="library-search-form" action="action.py" method="GET">
                        <input type="hidden" name="mode" value="library">
                        <input class="form-control" type="text" name="q" placeholder="商品名/説明で検索" value="{{ q }}">
                        <button class="btn btn--primary" type="submit">検索</button>
                    </form>

                    <!-- スクロールリスト -->
                    <div class="library-item-list">
                        {% if q %}
                            <div style="font-size: 0.85rem; color: #a6adc8; margin-bottom: 4px;">検索結果: {{ search_results|length }} 件</div>
                            {% for item in search_results %}
                                <a class="library-item-link {% if selected_item and selected_item.no == item.no %}active{% endif %}" href="action.py?mode=library&item_id={{ item.no }}&q={{ q }}">
                                    <img class="library-item-img" src="./image/item-no-{{ item.no }}.png" alt="" onerror="this.src='./image/item-no-1.png'">
                                    <span>{{ item.name }}</span>
                                </a>
                            {% endfor %}
                            <div style="margin-top: 8px;"><a href="action.py?mode=library" style="color: #89b4fa; text-decoration: none;">\u2190 一覧に戻る</a></div>
                        {% else %}
                            {% for item in items %}
                                <a class="library-item-link {% if selected_item and selected_item.no == item.no %}active{% endif %}" href="action.py?mode=library&item_id={{ item.no }}">
                                    <img class="library-item-img" src="./image/item-no-{{ item.no }}.png" alt="" onerror="this.src='./image/item-no-1.png'">
                                    <span>{{ item.name }}</span>
                                </a>
                            {% endfor %}
                        {% endif %}
                    </div>
                </div>

                <!-- 右：商品詳細・レシピ -->
                <div>
                    {% if selected_item %}
                        <div class="library-detail-card">
                            <div class="library-detail-header">
                                <img src="./image/item-no-{{ selected_item.no }}.png" alt="{{ selected_item.name }}" onerror="this.src='./image/item-no-1.png'">
                                <div>
                                    <h3 class="library-detail-name">{{ selected_item.name }}</h3>
                                    <span class="library-detail-no">図鑑 No.{{ selected_item.no }}</span>
                                </div>
                            </div>
                            
                            <p class="library-detail-desc">
                                {{ selected_item.info }}
                            </p>

                            <div class="library-detail-grid">
                                <div class="library-detail-info-item">
                                    <span class="library-detail-info-label">\U0001f6d2 仕入れ値（基本）</span>
                                    <span class="library-detail-info-value">{{ "{:,}".format(selected_item.cost) if selected_item.cost else '非売品' }} 円</span>
                                </div>
                                <div class="library-detail-info-item">
                                    <span class="library-detail-info-label">\U0001f4b0 市場売価（基本）</span>
                                    <span class="library-detail-info-value">{{ "{:,}".format(selected_item.price) if selected_item.price else 'なし' }} 円</span>
                                </div>
                                <div class="library-detail-info-item">
                                    <span class="library-detail-info-label">\u2696\ufe0f 単位/規模</span>
                                    <span class="library-detail-info-value">{{ selected_item.scale or '個' }}</span>
                                </div>
                                <div class="library-detail-info-item">
                                    <span class="library-detail-info-label">\U0001f4e6 倉庫上限 / 仕入枠</span>
                                    <span class="library-detail-info-value">{{ selected_item.limit or '20/10' }}</span>
                                </div>
                            </div>

                            <!-- レシピ 1: このアイテムを「使用」するレシピ（自身の効果） -->
                            {% if selected_item.use_effects %}
                                <div class="recipe-section">
                                    <h4 style="color: #a6e3a1; margin: 0; display: flex; align-items: center; gap: 8px;">\U0001f6e0\ufe0f 使用・合成効果</h4>
                                    {% for effect in selected_item.use_effects %}
                                        <div class="recipe-timeline-card">
                                            <div class="recipe-timeline-title">{{ effect.name or '合成・使用レシピ' }}</div>
                                            {% if effect.need %}
                                                <div style="font-size: 0.85rem; color: #f9e2af; margin-bottom: 4px;">
                                                    <strong>[必要条件]:</strong>
                                                    {% for n in effect.need %}
                                                        <span>{{ n.name }} ({{ n.count }}個)</span>{% if not loop.last %}, {% endif %}
                                                    {% endfor %}
                                                </div>
                                            {% endif %}
                                            
                                            <div class="recipe-flow">
                                                <!-- 材料 -->
                                                <div class="recipe-flow-materials">
                                                    {% for u in effect.use %}
                                                        <div class="recipe-material-item">
                                                            <img src="./image/item-no-{{ u.no|default(1) }}.png" class="recipe-material-img" onerror="this.src='./image/item-no-1.png'">
                                                            <span>{{ u.name }} &times; {{ u.count }}</span>
                                                        </div>
                                                    {% endfor %}
                                                </div>
                                                <!-- 矢印 -->
                                                <div class="recipe-flow-arrow">\u2794</div>
                                                <!-- 成果物 -->
                                                <div class="recipe-flow-results">
                                                    {% for g in effect['get'] %}
                                                        <div class="recipe-material-item" style="font-weight: bold; color: #a6e3a1;">
                                                            <img src="./image/item-no-{{ g.no|default(1) }}.png" class="recipe-material-img" onerror="this.src='./image/item-no-1.png'">
                                                            <span>
                                                                {{ g.name }} &times; {{ g.count }}
                                                                {% if g.probability < 100 %}
                                                                    <span style="font-weight: normal; font-size: 0.8rem; color: #a6adc8;">({{ g.probability }}%)</span>
                                                                {% endif %}
                                                            </span>
                                                        </div>
                                                    {% endfor %}
                                                </div>
                                            </div>
                                        </div>
                                    {% endfor %}
                                </div>
                            {% endif %}

                            <!-- レシピ 2: このアイテムを「材料」として使う他のレシピ -->
                            {% if used_in_recipes %}
                                <div class="recipe-section">
                                    <h4 style="color: #89b4fa; margin: 0;">\U0001f9f1 他の合成材料としての使用レシピ</h4>
                                    {% for r in used_in_recipes %}
                                        <div class="recipe-timeline-card">
                                            <div class="recipe-timeline-title"><strong>{{ r.item_name }}</strong> を使用するレシピ</div>
                                            <div class="recipe-flow">
                                                <div class="recipe-flow-materials">
                                                    {% for u in r.effect.use %}
                                                        <div class="recipe-material-item" style="{% if u.name == selected_item.name %}color: #89b4fa; font-weight: bold;{% endif %}">
                                                            <span>{{ u.name }} &times; {{ u.count }}</span>
                                                        </div>
                                                    {% endfor %}
                                                </div>
                                                <div class="recipe-flow-arrow">\u2794</div>
                                                <div class="recipe-flow-results">
                                                    {% for g in r.effect['get'] %}
                                                        <div class="recipe-material-item">
                                                            <span>{{ g.name }} &times; {{ g.count }}</span>
                                                        </div>
                                                    {% endfor %}
                                                </div>
                                            </div>
                                        </div>
                                    {% endfor %}
                                </div>
                            {% endif %}

                            <!-- レシピ 3: このアイテムを「作成」できる他のレシピ -->
                            {% if created_by_recipes %}
                                <div class="recipe-section">
                                    <h4 style="color: #f9e2af; margin: 0;">\U0001f9fa 他の合成による作成レシピ</h4>
                                    {% for r in created_by_recipes %}
                                        <div class="recipe-timeline-card">
                                            <div class="recipe-timeline-title"><strong>{{ r.item_name }}</strong> から派生・作成</div>
                                            <div class="recipe-flow">
                                                <div class="recipe-flow-materials">
                                                    {% for u in r.effect.use %}
                                                        <div class="recipe-material-item">
                                                            <span>{{ u.name }} &times; {{ u.count }}</span>
                                                        </div>
                                                    {% endfor %}
                                                </div>
                                                <div class="recipe-flow-arrow">\u2794</div>
                                                <div class="recipe-flow-results">
                                                    {% for g in r.effect['get'] %}
                                                        <div class="recipe-material-item" style="{% if g.name == selected_item.name %}color: #a6e3a1; font-weight: bold;{% endif %}">
                                                            <span>{{ g.name }} &times; {{ g.count }}</span>
                                                        </div>
                                                    {% endfor %}
                                                </div>
                                            </div>
                                        </div>
                                    {% endfor %}
                                </div>
                            {% endif %}
                        </div>
                    {% else %}
                        <div class="library-detail-card" style="align-items: center; justify-content: center; min-height: 300px; color: #a6adc8;">
                            <span style="font-size: 3rem; margin-bottom: var(--space-s);">\U0001f4d6</span>
                            <p style="margin: 0; font-size: 1.1rem;">左の商品リストから詳細を見たい商品を選択してください。</p>
                        </div>
                    {% endif %}
                </div>
            </div>
"""

    # 41行目 (インデックス 40) から 219行目 (インデックス 218) までを置換
    lines[40:219] = [new_html]

    with open(filepath, "w", encoding="utf-8") as f:
        f.writelines(lines)
    print("Successfully updated templates/library.html")

if __name__ == "__main__":
    main()
