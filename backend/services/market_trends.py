"""番茄小说市场风向数据服务 — 手动抓取，本地缓存，prompt 注入。"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from typing import Any
from urllib.request import urlopen, Request
from urllib.error import URLError

logger = logging.getLogger(__name__)

FANQIE_API_URL = "https://fairyland-town.github.io/Fanqie/api/lastest/all.json"
CACHE_FILENAME = "market_trends.json"


def fetch_fanqie_trends() -> dict[str, Any]:
    """从番茄风向标 API 拉取最新数据。"""
    req = Request(FANQIE_API_URL, headers={"User-Agent": "NovelForge/1.0"})
    try:
        with urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (URLError, json.JSONDecodeError) as exc:
        logger.error("拉取番茄数据失败: %s", exc)
        raise RuntimeError(f"拉取番茄数据失败: {exc}") from exc

    # 提取关键信息
    categories = data.get("categories", [])
    result = {
        "date": data.get("date", ""),
        "prev_date": data.get("prev_date", ""),
        "fetched_at": datetime.now().isoformat(),
        "categories": [],
    }

    for cat in categories:
        cat_data = {
            "name": cat.get("name", ""),
            "books": [],
            "trend": cat.get("trend", {}),
        }
        for book in cat.get("books", [])[:20]:
            cat_data["books"].append({
                "title": book.get("title", ""),
                "author": book.get("author", ""),
                "reads": book.get("reads", ""),
                "intro": book.get("intro", "")[:150],
            })
        result["categories"].append(cat_data)

    return result


def save_trends(data: dict[str, Any], workspace_path: str) -> str:
    """保存市场数据到 workspace 目录。"""
    path = os.path.join(workspace_path, CACHE_FILENAME)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    logger.info("市场数据已保存: %s", path)
    return path


def load_trends(workspace_path: str) -> dict[str, Any] | None:
    """从本地缓存加载市场数据。"""
    path = os.path.join(workspace_path, CACHE_FILENAME)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def build_trends_prompt_context(data: dict[str, Any]) -> str:
    """将市场数据格式化为 prompt 注入文本。"""
    if not data or not data.get("categories"):
        return ""

    lines = [f"## 当前番茄男频阅读榜市场风向（数据日期: {data.get('date', '未知')}）\n"]

    # 热门分类（按 trend 中的 reads_growth_total 排序）
    categories = data.get("categories", [])
    cat_scores = []
    for cat in categories:
        trend = cat.get("trend", {})
        growth = 0
        for rg in trend.get("reads_growth", []):
            try:
                g = str(rg.get("growth", "0")).replace("+", "").replace("万", "")
                growth += float(g) * 10000 if "万" in str(rg.get("growth", "")) else float(g)
            except (ValueError, TypeError):
                pass
        cat_scores.append((cat["name"], growth, cat))

    cat_scores.sort(key=lambda x: x[1], reverse=True)

    # Top 5 分类
    lines.append("### 热门分类 Top 5")
    for i, (name, growth, _) in enumerate(cat_scores[:5], 1):
        growth_str = f"+{growth/10000:.1f}万" if growth >= 10000 else f"+{int(growth)}"
        lines.append(f"{i}. {name} — 阅读增长 {growth_str}")
    lines.append("")

    # 各分类 Top 3 爆款
    lines.append("### 各分类 Top 3 爆款书目")
    for cat in categories:
        books = cat.get("books", [])[:3]
        if not books:
            continue
        lines.append(f"\n【{cat['name']}】")
        for j, book in enumerate(books, 1):
            intro = book.get("intro", "")[:80]
            lines.append(f"  {j}. 《{book['title']}》— 在读 {book['reads']} | {intro}")
    lines.append("")

    # 高频题材关键词（从书名和简介中提取）
    all_text = " ".join(
        f"{b['title']} {b['intro']}"
        for cat in categories
        for b in cat.get("books", [])
    )
    keywords = [
        "重生", "系统", "穿越", "无敌", "升级", "打怪", "签到",
        "赘婿", "兵王", "神医", "战神", "龙王",
        "修仙", "修真", "渡劫", "飞升",
        "玄幻", "斗气", "武魂", "血脉", "觉醒",
        "都市", "逆袭", "打脸",
        "末世", "废土", "丧尸", "异能",
        "历史", "架空", "三国", "争霸",
        "灵异", "诡异", "探险", "盗墓",
        "科幻", "星际", "机甲",
        "游戏", "网游", "电竞",
        "军旅", "特种兵",
    ]
    keyword_counts = []
    for kw in keywords:
        count = all_text.count(kw)
        if count > 0:
            keyword_counts.append((kw, count))
    keyword_counts.sort(key=lambda x: x[1], reverse=True)

    if keyword_counts:
        lines.append("### 高频题材关键词")
        lines.append("、".join(f"{kw}({cnt}本)" for kw, cnt in keyword_counts[:15]))
        lines.append("")

    # 趋势摘要
    lines.append("### 趋势摘要")
    for cat in categories[:5]:
        trend = cat.get("trend", {})
        summary = trend.get("summary", "")
        if summary and summary != "首日数据，暂无趋势对比。":
            lines.append(f"- {cat['name']}: {summary[:100]}")

    return "\n".join(lines)


def get_trending_keywords(data: dict[str, Any]) -> list[tuple[str, int]]:
    """从市场数据中提取高频关键词及出现次数。"""
    if not data or not data.get("categories"):
        return []
    all_text = " ".join(
        f"{b['title']} {b['intro']}"
        for cat in data.get("categories", [])
        for b in cat.get("books", [])
    )
    keywords = [
        "重生", "系统", "穿越", "无敌", "升级", "打怪", "签到",
        "赘婿", "兵王", "神医", "战神", "龙王",
        "修仙", "修真", "渡劫", "飞升",
        "玄幻", "斗气", "武魂", "血脉", "觉醒",
        "都市", "逆袭", "打脸",
        "末世", "废土", "丧尸", "异能",
        "历史", "架空", "三国", "争霸",
        "灵异", "诡异", "探险", "盗墓",
        "科幻", "星际", "机甲",
        "游戏", "网游", "电竞",
        "军旅", "特种兵",
    ]
    result = []
    for kw in keywords:
        count = all_text.count(kw)
        if count > 0:
            result.append((kw, count))
    result.sort(key=lambda x: x[1], reverse=True)
    return result


def build_idea_generation_prompt(
    template_id: str,
    keywords: list[str],
    data: dict[str, Any],
) -> str:
    """构建让 AI 根据市场趋势生成小说创意的 prompt。"""
    # 收集所有分类的 Top 书目作为参考
    ref_books = []
    for cat in data.get("categories", []):
        for book in cat.get("books", [])[:3]:
            ref_books.append(
                f"[{cat['name']}] 《{book['title']}》— 在读 {book['reads']}\n  简介: {book['intro'][:80]}"
            )

    books_text = "\n".join(ref_books[:20]) if ref_books else "（无参考书目）"
    keywords_text = "、".join(keywords) if keywords else "（未选择关键词）"

    # 模板名称映射
    template_names = {
        "tomato_爽文": "番茄无脑爽文",
        "fanqie_都市逆袭": "番茄都市逆袭",
        "fanqie_历史争霸": "番茄历史争霸",
        "qidian_硬核玄幻": "起点硬核玄幻",
        "qidian_凡人修仙": "起点凡人流修仙",
        "naodong_无限流": "无限流脑洞",
        "game_第四天灾": "游戏第四天灾",
        "survival_生存经营": "生存经营流",
        "lightnovel_二次元": "轻小说二次元",
    }
    template_name = template_names.get(template_id, template_id)

    return f"""你是一位顶级网文策划编辑，擅长洞察市场趋势并设计爆款小说创意。

## 当前市场数据

### 选定风格模板: {template_name}
### 选定题材关键词: {keywords_text}

### 当前番茄热门书目参考
{books_text}

## 任务

根据选定的风格模板和题材关键词，设计一个**全新的、有爆款潜力的小说创意**。要求：

1. **紧扣模板风格**：创意必须符合「{template_name}」的风格调性
2. **融合题材关键词**：将选定的关键词自然融入创意中
3. **差异化**：参考当前热门书目但不能照搬，要有独特的卖点和记忆点
4. **标题简短有力**：书名 10 字以内，直接点明核心卖点
5. **简介即高潮**：前三句话必须点明主角身份、核心冲突和最大卖点
6. **世界观完整**：包含核心设定、力量体系、主角金手指
7. **严禁使用任何人名**：世界观描述中绝对不能出现任何具体人名（包括但不限于：林风、叶凡、张三、李四、王五等），需要指代角色时只能用"主角""反派""女主""配角"等通用称呼。这是一个硬性要求，违反则输出无效。

## 输出格式（严格 JSON）

```json
{{
  "name": "小说名（10字以内）",
  "emoji": "一个最能代表题材的emoji",
  "description": "一句话卖点（20字内）",
  "targetPresetId": "{template_id}",
  "world_description": "【世界观：XXX】\\n完整世界观设定（200-300字）\\n\\n核心设定：XXX\\n注意：只能写'主角原是...'，不能写'主角林风原是...'，严禁出现任何人名"
}}
```

只输出 JSON，不要任何解释。"""
