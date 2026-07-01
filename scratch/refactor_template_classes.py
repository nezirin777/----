from __future__ import annotations

import re
from collections import OrderedDict, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_DIR = ROOT / "templates"
GAME_CSS = ROOT / "css_js" / "re_game.css"

TOKEN_PROPS: dict[str, OrderedDict[str, str]] = {
    "d-flex": OrderedDict([("display", "flex")]),
    "items-center": OrderedDict([("align-items", "center")]),
    "justify-center": OrderedDict([("justify-content", "center")]),
    "justify-between": OrderedDict([("justify-content", "space-between")]),
    "justify-start": OrderedDict([("justify-content", "flex-start")]),
    "justify-end": OrderedDict([("justify-content", "flex-end")]),
    "flex-wrap": OrderedDict([("flex-wrap", "wrap")]),
    "gap-xs": OrderedDict([("gap", "var(--space-xs)")]),
    "gap-s": OrderedDict([("gap", "var(--space-s)")]),
    "gap-m": OrderedDict([("gap", "var(--space-m)")]),
    "m-0": OrderedDict([("margin", "0")]),
    "mt-0": OrderedDict([("margin-top", "0")]),
    "mt-xs": OrderedDict([("margin-top", "var(--space-xs)")]),
    "mt-s": OrderedDict([("margin-top", "var(--space-s)")]),
    "mt-m": OrderedDict([("margin-top", "var(--space-m)")]),
    "mb-0": OrderedDict([("margin-bottom", "0")]),
    "mb-xs": OrderedDict([("margin-bottom", "var(--space-xs)")]),
    "mb-s": OrderedDict([("margin-bottom", "var(--space-s)")]),
    "mb-m": OrderedDict([("margin-bottom", "var(--space-m)")]),
    "p-s": OrderedDict([("padding", "var(--space-s)")]),
    "p-m": OrderedDict([("padding", "var(--space-m)")]),
    "p-l": OrderedDict([("padding", "var(--space-l)")]),
    "w-full": OrderedDict([("width", "100%")]),
    "w-auto": OrderedDict([("width", "auto")]),
    "d-block": OrderedDict([("display", "block")]),
    "d-inline-block": OrderedDict([("display", "inline-block")]),
    "overflow-x": OrderedDict([("overflow-x", "auto")]),
    "align-start": OrderedDict([("align-self", "flex-start")]),
    "text-center": OrderedDict([("text-align", "center")]),
    "text-left": OrderedDict([("text-align", "left")]),
    "text-right": OrderedDict([("text-align", "right")]),
    "u-text-center": OrderedDict([("text-align", "center")]),
    "u-text-left": OrderedDict([("text-align", "left")]),
    "u-text-right": OrderedDict([("text-align", "right")]),
    "font-bold": OrderedDict([("font-weight", "bold")]),
    "u-text-bold": OrderedDict([("font-weight", "bold")]),
    "text-sm": OrderedDict([("font-size", "85%")]),
    "text-lg": OrderedDict([("font-size", "115%")]),
    "text-xl": OrderedDict([("font-size", "135%")]),
    "text-muted": OrderedDict([("color", "var(--text-muted)")]),
    "text-bright": OrderedDict([("color", "var(--text-strong)")]),
    "text-primary": OrderedDict([("color", "var(--text-strong)")]),
    "text-secondary": OrderedDict([("color", "var(--primary-dark)")]),
    "u-color-secondary": OrderedDict([("color", "var(--primary-dark)")]),
    "text-success": OrderedDict([("color", "var(--green)")]),
    "text-green": OrderedDict([("color", "var(--green)")]),
    "u-color-success": OrderedDict([("color", "var(--green)")]),
    "text-yellow": OrderedDict([("color", "var(--yellow)")]),
    "u-color-gold": OrderedDict([("color", "var(--yellow)")]),
    "text-red": OrderedDict([("color", "var(--red)")]),
    "u-color-danger": OrderedDict([("color", "var(--red)")]),
    "text-blue": OrderedDict([("color", "var(--blue)")]),
    "text-purple": OrderedDict([("color", "var(--purple)")]),
    "u-bg-warning-light": OrderedDict(
        [
            ("background-color", "#fffddd"),
            ("border", "1px solid #c9a400"),
        ]
    ),
}

BAD_TOKENS = set(TOKEN_PROPS)
BASE_CLASSES = {
    "card",
    "card-title",
    "card-subtitle",
    "section-title",
    "card--primary",
    "card--danger",
    "card--warning",
    "card--success",
    "card--panel",
    "card--panel-dark",
    "layout-stack",
    "layout-stack--sm",
    "layout-stack--lg",
    "layout-cluster",
    "layout-grid",
    "content-sm",
    "content-md",
    "content-lg",
    "container",
    "small-container",
    "btn",
    "btn--primary",
    "btn--secondary",
    "btn--success",
    "btn--danger",
    "btn--link",
    "btn--sm",
    "btn--block",
    "form-control",
    "form-group",
    "badge",
    "dignity-badge",
    "shop-badge",
    "param-badge",
    "alert",
    "alert--warning",
    "alert--danger",
    "alert--success",
    "section-box",
    "advisor-bubble",
    "message-box",
    "table-wrapper",
    "table-container",
    "data-table",
}

CLASS_RE = re.compile(r'class="([^"]+)"')
STATIC_CLASS = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")


def choose_target(classes: list[str]) -> str | None:
    static = [c for c in classes if STATIC_CLASS.match(c)]
    for cls in reversed(static):
        if "__" in cls and cls not in BAD_TOKENS:
            return cls
    for cls in reversed(static):
        if cls not in BAD_TOKENS and cls not in BASE_CLASSES:
            return cls
    return None


rules: dict[str, OrderedDict[str, str]] = defaultdict(OrderedDict)
conflicts: list[tuple[str, str, str, str]] = []
changed_files: list[Path] = []
changed_attrs = 0

for path in sorted(TEMPLATE_DIR.glob("*.html")):
    text = path.read_text(encoding="utf-8")

    def repl(match: re.Match[str]) -> str:
        nonlocal_changed = False
        raw = match.group(1)
        if "{%" in raw or "{{" in raw:
            return match.group(0)

        classes = [c for c in raw.split() if c]
        removed = [c for c in classes if c in BAD_TOKENS]
        if not removed:
            return match.group(0)

        target = choose_target(classes)
        if target is None:
            return match.group(0)

        kept = [c for c in classes if c not in BAD_TOKENS]
        if not kept:
            return match.group(0)

        for token in removed:
            for prop, value in TOKEN_PROPS[token].items():
                previous = rules[target].get(prop)
                if previous is not None and previous != value:
                    conflicts.append((target, prop, previous, value))
                rules[target][prop] = value

        new_raw = " ".join(kept)
        nonlocal_changed = new_raw != raw
        return f'class="{new_raw}"' if nonlocal_changed else match.group(0)

    new_text = CLASS_RE.sub(repl, text)
    if new_text != text:
        path.write_text(new_text, encoding="utf-8")
        changed_files.append(path)
        changed_attrs += 1


if rules:
    css = GAME_CSS.read_text(encoding="utf-8")
    start = "/* ====================================================== */\n/* 13. Template Domain Consolidation"
    end = "/* ====================================================== */\n/* 14. Utility"
    if start in css and end in css:
        before = css.split(start, 1)[0]
        rest = css.split(end, 1)[1]
        css = before + end + rest

    blocks = [
        "/* ====================================================== */",
        "/* 13. Template Domain Consolidation                      */",
        "/* ====================================================== */",
        "",
    ]
    for selector in sorted(rules):
        blocks.append(f".{selector} {{")
        for prop, value in rules[selector].items():
            blocks.append(f"  {prop}: {value};")
        blocks.append("}")
        blocks.append("")
    generated = "\n".join(blocks)
    marker = "/* ====================================================== */\n/* 13. Utility"
    if marker in css:
        css = css.replace(marker, generated + marker.replace("13.", "14."), 1)
    else:
        css += "\n\n" + generated
    GAME_CSS.write_text(css, encoding="utf-8")


print(f"changed_files={len(changed_files)}")
print(f"changed_attrs={changed_attrs}")
print(f"domain_rules={len(rules)}")
if conflicts:
    print("conflicts:")
    for item in conflicts[:40]:
        print(item)
