import os

def main():
    filepath = os.path.join("templates", "library.html")
    
    content = """{% extends "base.html" %}

{% block navigation %}
<nav>
    {% if username %}
        <span>経営者: <strong>{{ username }}</strong> 様</span>
        <a href="action.py?mode=my_page">店長室へ戻る</a>
    {% else %}
        <span>ゲスト 様</span>
        <a href="index.py">トップページへ戻る</a>
    {% endif %}
</nav>
{% endblock %}

{% block content %}
<div class="card">
    <div>
        <h2 class="card-title">図書館</h2>
        <p>世界のすべての商品データ、合成レシピ、職業の知識、およびゲームのルールを閲覧できます。</p>

        <!-- アドバイザー吹き出しブロック -->
        <div class="layout-cluster" style="background-color: #f3f4f6; padding: var(--space-m); border-radius: var(--radius-m); margin-bottom: var(--space-l); border: 1px solid var(--gray);">
            <div style="display: flex; align-items: center; gap: var(--space-s); margin-bottom: var(--space-xs);">
                <img src="./image/kao/kaolib.png" alt="司書" style="width: 32px; height: 32px; image-rendering: pixelated; filter: drop-shadow(1px 1px 0px rgba(0,0,0,0.4));">
                <div style="font-weight: bold; color: var(--text-color);">司書</div>
            </div>
            <div style="color: var(--text-color); font-size: 0.95rem; line-height: 1.5;">
                本棚へようこそ。ここでは職人のためのレシピや、商人の心得に関する様々な文献を保管しています。<br>
                知りたい商品をクリックするか、上の検索フォームから探してみてください。
            </div>
        </div>

        <!-- タブナビゲーション -->
        <div style="display: flex; gap: var(--space-xs); margin-bottom: var(--space-m); border-bottom: 2px solid var(--text-color); padding-bottom: var(--space-s);">
            <button id="btn-tab-items" class="tab-link active" onclick="switchTab('items')">📖 アイテム図鑑</button>
            <button id="btn-tab-jobs" class="tab-link" onclick="switchTab('jobs')">👤 職業一覧</button>
            <button id="btn-tab-help" class="tab-link" onclick="switchTab('help')">❓ 利用案内</button>
        </div>

        <!-- タブコンテンツ 1: アイテム図鑑 -->
        <div id="tab-items" class="tab-content active">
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
                                <a class="library-item-link {% if selected_item and selected_item.no == item.no %}active{% endif %}" href="javascript:void(0)" data-no="{{ item.no }}" onclick="selectItem({{ item.no }})">
                                    <img class="library-item-img" src="./image/item-no-{{ item.no }}.png" alt="" onerror="this.src='./image/item-no-1.png'">
                                    <span>{{ item.name }}</span>
                                </a>
                            {% endfor %}
                            <div style="margin-top: 8px;"><a href="action.py?mode=library" style="color: #1d4ed8; text-decoration: none; font-weight: bold;">\u2190 一覧に戻る</a></div>
                        {% else %}
                            {% for item in items %}
                                <a class="library-item-link {% if selected_item and selected_item.no == item.no %}active{% endif %}" href="javascript:void(0)" data-no="{{ item.no }}" onclick="selectItem({{ item.no }})">
                                    <img class="library-item-img" src="./image/item-no-{{ item.no }}.png" alt="" onerror="this.src='./image/item-no-1.png'">
                                    <span>{{ item.name }}</span>
                                </a>
                            {% endfor %}
                        {% endif %}
                    </div>
                </div>

                <!-- 右：商品詳細・レシピ (JavaScript により動的に書き換え) -->
                <div id="item-detail-panel">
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
        </div>

        <!-- タブコンテンツ 2: 職業一覧 -->
        <div id="tab-jobs" class="tab-content" style="display: none;">
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: var(--space-m); margin-top: var(--space-m);">
                {% for job_id, job_name in jobs.items() %}
                    {% set img_name = 'job.gif' %}
                    {% if '武器' in job_name or '鍛冶' in job_name %}{% set img_name = 'jobweapon.gif' %}
                    {% elif '防具' in job_name or '甲冑' in job_name %}{% set img_name = 'jobarmor.gif' %}
                    {% elif '薬' in job_name %}{% set img_name = 'jobdrug.gif' %}
                    {% elif '本' in job_name or '司書' in job_name %}{% set img_name = 'jobbook.gif' %}
                    {% elif '道具' in job_name %}{% set img_name = 'jobtool.gif' %}
                    {% elif '素材' in job_name or '木工' in job_name %}{% set img_name = 'jobmaterial.gif' %}
                    {% elif '家畜' in job_name or '牧場' in job_name %}{% set img_name = 'jobcow.gif' %}
                    {% elif '行商' in job_name %}{% set img_name = 'jobpeddle.gif' %}
                    {% elif '宿屋' in job_name or 'ゲスト' in job_name %}{% set img_name = 'jobguest.gif' %}
                    {% endif %}

                    <div style="background-color: #252538; border: 1px solid #313244; padding: var(--space-m); border-radius: var(--radius-m); display: flex; flex-direction: column; gap: var(--space-s); transition: all 0.2s ease;" onmouseover="this.style.borderColor='#89b4fa'; this.style.transform='translateY(-2px)'" onmouseout="this.style.borderColor='#313244'; this.style.transform='none'">
                        <div style="display: flex; align-items: center; gap: var(--space-s);">
                            <img src="./image/job/{{ img_name }}" alt="{{ job_name }}" style="width: 32px; height: 32px; image-rendering: pixelated; filter: drop-shadow(1px 1px 0px rgba(0,0,0,0.5));">
                            <div>
                                <h4 style="margin: 0; color: #89b4fa; font-size: 1.1rem;">{{ job_name }}</h4>
                                <span style="font-size: 0.8rem; color: #f9e2af;">職業 ID: {{ job_id }}</span>
                            </div>
                        </div>
                        <p style="margin: 0; color: #cdd6f4; font-size: 0.88rem; line-height: 1.5;">
                            {% if '武器' in job_name %}剣や槍などの武器製造・販売に特化した職業。合成によって強力な武器を作り出すことができます。
                            {% elif '防具' in job_name %}鎧や盾などの防具製造・販売を行う職業。高い耐久性を持つ防具の合成レシピを持ちます。
                            {% elif '薬' in job_name %}ポーションや薬草などの医薬品・回復アイテムの専門職。調合と販売で安定した収益を得られます。
                            {% elif '本' in job_name %}魔導書や知識の書などを扱う職業。図書館での研究や高度な合成レシピの習得に優れています。
                            {% elif '道具' in job_name %}冒険や店舗経営に役立つ様々な道具・便利アイテムを販売する職業。
                            {% elif '素材' in job_name %}鉱石や原木などの合成に必要な基本素材を専門に扱う職業。他職の材料供給を支えます。
                            {% elif '家畜' in job_name %}牛や鶏などの動物・家畜製品を扱う職業。畜産による特殊な生産レシピを持ちます。
                            {% elif '行商' in job_name %}各地を旅しながら仕入れや取引を行う職業。通常とは異なる仕入れルートを活かせます。
                            {% elif '宿屋' in job_name %}旅人や冒険者のための宿舎を運営する職業。店舗への客足（人気度）が上昇しやすくなります。
                            {% else %}国の防衛や治安維持を担当する職業。爵位戦での戦闘力が高く、お城から安定した給料を受け取れます。
                            {% endif %}
                        </p>
                    </div>
                {% endfor %}
            </div>
        </div>

        <!-- タブコンテンツ 3: 利用案内 -->
        <div id="tab-help" class="tab-content" style="display: none; margin-top: var(--space-m);">
            <div style="display: flex; flex-direction: column; gap: var(--space-m);">
                <details style="background-color: #252538; border: 1px solid #313244; border-radius: var(--radius-m); padding: var(--space-m); cursor: pointer;" open>
                    <summary style="font-weight: bold; color: #89b4fa; font-size: 1.1rem; outline: none; margin-bottom: 8px;">🏪 商売の基本ルール</summary>
                    <p style="margin: 0; color: #cdd6f4; font-size: 0.95rem; line-height: 1.6; cursor: default;">
                        まずは「仕入れ」から商品を安く手に入れましょう。その後、「陳列棚」にアイテムを並べることで、街を訪れる他のプレイヤーや、時間経過でやってくるNPC観光客があなたの店から購入していきます。<br>
                        仕入れ値と売値の差額（粗利）が店長の純利益になります。
                    </p>
                </details>

                <details style="background-color: #252538; border: 1px solid #313244; border-radius: var(--radius-m); padding: var(--space-m); cursor: pointer;">
                    <summary style="font-weight: bold; color: #89b4fa; font-size: 1.1rem; outline: none; margin-bottom: 8px;">🧪 合成とレシピ</summary>
                    <p style="margin: 0; color: #cdd6f4; font-size: 0.95rem; line-height: 1.6; cursor: default;">
                        倉庫に持っているアイテムを使用し、他の素材と「合成」することで、より上位の商品を作り出すことができます。合成には成功率が設定されており、成功すると利益率の高いレア商品が手に入りますが、失敗すると材料を失ってしまうので注意しましょう。レシピは図書館でいつでも確認できます。
                    </p>
                </details>

                <details style="background-color: #252538; border: 1px solid #313244; border-radius: var(--radius-m); padding: var(--space-m); cursor: pointer;">
                    <summary style="font-weight: bold; color: #89b4fa; font-size: 1.1rem; outline: none; margin-bottom: 8px;">👑 爵位と街の発展</summary>
                    <p style="margin: 0; color: #cdd6f4; font-size: 0.95rem; line-height: 1.6; cursor: default;">
                        プレイヤー全員 of 納税や売買活動により、街の「発展度」が上昇していきます。街が発展すると、より豪華な建物や道路になり、仕入れられる商品ラインナップや就ける職業も増えていきます。爵位が高くなるほど、国の要職への就任や、さまざまな恩恵を受ける権利が得られます。
                    </p>
                </details>
            </div>
        </div>
    </div>
</div>

<script>
// 全アイテムの生データを受け取る
const ALL_ITEMS = {{ items_raw|tojson }};
const urlParams = new URLSearchParams(window.location.search);

function selectItem(itemId) {
    const item = ALL_ITEMS.find(x => x.no === itemId);
    if (!item) return;

    // 左側のリンクのアクティブ切り替え
    document.querySelectorAll('.library-item-link').forEach(el => el.classList.remove('active'));
    const activeLink = document.querySelector(`.library-item-link[data-no="${itemId}"]`);
    if (activeLink) activeLink.classList.add('active');

    // 右側の詳細表示の組み立て
    const panel = document.getElementById('item-detail-panel');
    if (!panel) return;

    // 基本情報
    const costText = item.cost ? Number(item.cost).toLocaleString() + ' 円' : '非売品';
    const priceText = item.price ? Number(item.price).toLocaleString() + ' 円' : 'なし';
    const scaleText = item.scale || '個';
    const limitText = item.limit || '20/10';

    let html = `
        <div class="library-detail-card">
            <div class="library-detail-header">
                <img src="./image/item-no-${item.no}.png" alt="${item.name}" onerror="this.src='./image/item-no-1.png'">
                <div>
                    <h3 class="library-detail-name">${item.name}</h3>
                    <span class="library-detail-no">図鑑 No.${item.no}</span>
                </div>
            </div>
            
            <p class="library-detail-desc">
                ${item.info || ''}
            </p>

            <div class="library-detail-grid">
                <div class="library-detail-info-item">
                    <span class="library-detail-info-label">🛒 仕入れ値（基本）</span>
                    <span class="library-detail-info-value">${costText}</span>
                </div>
                <div class="library-detail-info-item">
                    <span class="library-detail-info-label">💰 市場売価（基本）</span>
                    <span class="library-detail-info-value">${priceText}</span>
                </div>
                <div class="library-detail-info-item">
                    <span class="library-detail-info-label">⚖️ 単位/規模</span>
                    <span class="library-detail-info-value">${scaleText}</span>
                </div>
                <div class="library-detail-info-item">
                    <span class="library-detail-info-label">📦 倉庫上限 / 仕入枠</span>
                    <span class="library-detail-info-value">${limitText}</span>
                </div>
            </div>
    `;

    // 1. 使用・合成効果 (use_effects)
    if (item.use_effects && item.use_effects.length > 0) {
        html += `
            <div class="recipe-section">
                <h4 style="color: #a6e3a1; margin: 0; display: flex; align-items: center; gap: 8px;">🛠️ 使用・合成効果</h4>
        `;
        effect_loop: for (let effect of item.use_effects) {
            let needHtml = '';
            if (effect.need && effect.need.length > 0) {
                const needs = effect.need.map(n => `<span>${n.name} (${n.count}個)</span>`).join(', ');
                needHtml = `<div style="font-size: 0.85rem; color: #f9e2af; margin-bottom: 4px;"><strong>[必要条件]:</strong> ${needs}</div>`;
            }

            const materialsHtml = (effect.use || []).map(u => `
                <div class="recipe-material-item">
                    <img src="./image/item-no-${u.no || 1}.png" class="recipe-material-img" onerror="this.src='./image/item-no-1.png'">
                    <span>${u.name} &times; ${u.count}</span>
                </div>
            `).join('');

            const resultsHtml = (effect.get || []).map(g => {
                const prob = g.probability < 100 ? `<span style="font-weight: normal; font-size: 0.8rem; color: #a6adc8;">(${g.probability}%)</span>` : '';
                return `
                    <div class="recipe-material-item" style="font-weight: bold; color: #a6e3a1;">
                        <img src="./image/item-no-${g.no || 1}.png" class="recipe-material-img" onerror="this.src='./image/item-no-1.png'">
                        <span>${g.name} &times; ${g.count} ${prob}</span>
                    </div>
                `;
            }).join('');

            html += `
                <div class="recipe-timeline-card">
                    <div class="recipe-timeline-title">${effect.name || '合成・使用レシピ'}</div>
                    ${needHtml}
                    <div class="recipe-flow">
                        <div class="recipe-flow-materials">${materialsHtml}</div>
                        <div class="recipe-flow-arrow">➔</div>
                        <div class="recipe-flow-results">${resultsHtml}</div>
                    </div>
                </div>
            `;
        }
        html += `</div>`;
    }

    // 逆引きレシピ
    const usedInRecipes = [];
    const createdByRecipes = [];

    ALL_ITEMS.forEach(otherItem => {
        (otherItem.use_effects || []).forEach(effect => {
            let isCreator = false;
            (effect.get || []).forEach(g => {
                if (g.name === item.name) isCreator = true;
            });
            
            let isMaterial = false;
            if (otherItem.name !== item.name) {
                (effect.use || []).forEach(u => {
                    if (u.name === item.name) isMaterial = true;
                });
            }
            
            if (isCreator) {
                createdByRecipes.push({
                    item_no: otherItem.no,
                    item_name: otherItem.name,
                    effect: effect
                });
            }
            if (isMaterial) {
                usedInRecipes.push({
                    item_no: otherItem.no,
                    item_name: otherItem.name,
                    effect: effect
                });
            }
        });
    });

    // 2. 材料として使う他のレシピ
    if (usedInRecipes.length > 0) {
        html += `
            <div class="recipe-section">
                <h4 style="color: #89b4fa; margin: 0;">🧱 他の合成材料としての使用レシピ</h4>
        `;
        usedInRecipes.forEach(r => {
            const materialsHtml = (r.effect.use || []).map(u => {
                const style = u.name === item.name ? 'color: #89b4fa; font-weight: bold;' : '';
                return `<div class="recipe-material-item" style="${style}"><span>${u.name} &times; ${u.count}</span></div>`;
            }).join('');

            const resultsHtml = (r.effect.get || []).map(g => `
                <div class="recipe-material-item"><span>${g.name} &times; ${g.count}</span></div>
            `).join('');

            html += `
                <div class="recipe-timeline-card">
                    <div class="recipe-timeline-title"><strong>${r.item_name}</strong> を使用するレシピ</div>
                    <div class="recipe-flow">
                        <div class="recipe-flow-materials">${materialsHtml}</div>
                        <div class="recipe-flow-arrow">➔</div>
                        <div class="recipe-flow-results">${resultsHtml}</div>
                    </div>
                </div>
            `;
        });
        html += `</div>`;
    }

    // 3. 作成できる他のレシピ
    if (createdByRecipes.length > 0) {
        html += `
            <div class="recipe-section">
                <h4 style="color: #f9e2af; margin: 0;">🧪 他の合成による作成レシピ</h4>
        `;
        createdByRecipes.forEach(r => {
            const materialsHtml = (r.effect.use || []).map(u => `
                <div class="recipe-material-item"><span>${u.name} &times; ${u.count}</span></div>
            `).join('');

            const resultsHtml = (r.effect.get || []).map(g => {
                const style = g.name === item.name ? 'color: #a6e3a1; font-weight: bold;' : '';
                return `<div class="recipe-material-item" style="${style}"><span>${g.name} &times; ${g.count}</span></div>`;
            }).join('');

            html += `
                <div class="recipe-timeline-card">
                    <div class="recipe-timeline-title"><strong>${r.item_name}</strong> から派生・作成</div>
                    <div class="recipe-flow">
                        <div class="recipe-flow-materials">${materialsHtml}</div>
                        <div class="recipe-flow-arrow">➔</div>
                        <div class="recipe-flow-results">${resultsHtml}</div>
                    </div>
                </div>
            `;
        });
        html += `</div>`;
    }

    html += `</div>`;
    panel.innerHTML = html;

    // URLのパラメータを更新
    const newUrl = window.location.protocol + "//" + window.location.host + window.location.pathname + `?mode=library&item_id=${itemId}` + (urlParams.get('q') ? `&q=${urlParams.get('q')}` : '');
    window.history.pushState({ path: newUrl }, '', newUrl);
}

function switchTab(tabName) {
    // すべてのタブコンテンツを非表示に
    document.querySelectorAll('.tab-content').forEach(el => {
        el.style.display = 'none';
        el.classList.remove('active');
    });
    // すべてのタブリンクの active クラスを削除
    document.querySelectorAll('.tab-link').forEach(el => {
        el.classList.remove('active');
    });
    
    // 対象のタブコンテンツを表示
    var activeTab = document.getElementById('tab-' + tabName);
    if (activeTab) {
        activeTab.style.display = 'block';
        activeTab.classList.add('active');
    }
    
    // 対象のタブリンクを active に
    var activeBtn = document.getElementById('btn-tab-' + tabName);
    if (activeBtn) {
        activeBtn.classList.add('active');
    }
}

// 初期タブ設定
window.addEventListener('DOMContentLoaded', (event) => {
    var isJob = urlParams.get('tab') === 'jobs';
    var isHelp = urlParams.get('tab') === 'help';
    if (isJob) {
        switchTab('jobs');
    } else if (isHelp) {
        switchTab('help');
    } else {
        switchTab('items');
    }
});
</script>
{% endblock %}
"""

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    print("Successfully updated templates/library.html to SPA model")

if __name__ == "__main__":
    main()
