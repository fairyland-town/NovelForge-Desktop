"""统一 JSON 提取工具 — 从 LLM 输出中提取纯 JSON。

所有从 LLM 输出中提取 JSON 的逻辑必须使用此模块，禁止各处自行实现。

用法：
    from utils.json_extractor import extract_json_raw, parse_llm_json

    # 提取原始 JSON 字符串
    raw_json = extract_json_raw(llm_output)

    # 直接解析为 dict/list
    data = parse_llm_json(llm_output, context="chapter_metadata")
"""

from __future__ import annotations

import json
import logging
import re

logger = logging.getLogger(__name__)


def extract_json_raw(raw: str) -> str:
    """从 LLM 输出中提取纯 JSON 字符串（去掉 Markdown 代码块包裹等干扰）。

    支持提取：
    - Markdown 代码块包裹的 JSON（```json ... ```）
    - 顶层 JSON 数组 [...]
    - 顶层 JSON 对象 {...}

    使用 json.JSONDecoder.raw_decode 精准提取第一个
    完整的 JSON 对象/数组，避免贪婪匹配导致的 "Extra data" 错误。

    Args:
        raw: LLM 的原始输出文本。

    Returns:
        提取出的 JSON 字符串（未解析）。
    """
    # 第 1 步：尝试匹配 ```json ... ``` 代码块
    m = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", raw, re.DOTALL)
    if m:
        candidate = m.group(1).strip()
        # 验证是否为有效 JSON
        try:
            json.loads(candidate)
            return candidate
        except json.JSONDecodeError:
            pass
        # 尝试 raw_decode 提取第一个有效 JSON
        try:
            decoder = json.JSONDecoder()
            _obj, pos = decoder.raw_decode(candidate)
            return candidate[:pos]
        except (json.JSONDecodeError, Exception):
            # 降级：用正则提取候选文本中的 JSON
            m2 = re.search(r"(\{.*\}|\[.*\])", candidate, re.DOTALL)
            if m2:
                candidate = m2.group(1)
                try:
                    decoder = json.JSONDecoder()
                    _obj, pos = decoder.raw_decode(candidate)
                    return candidate[:pos]
                except (json.JSONDecodeError, Exception):
                    pass

    # 第 2 步：判断 { 和 [ 哪个先出现，优先尝试匹配外层结构
    obj_start = raw.find("{")
    arr_start = raw.find("[")

    if arr_start >= 0 and (obj_start < 0 or arr_start < obj_start):
        # [ 出现在 { 之前 → 外层是数组 → 优先尝试解析数组
        try:
            decoder = json.JSONDecoder()
            _obj, pos = decoder.raw_decode(raw, arr_start)
            return raw[arr_start : arr_start + pos]
        except (json.JSONDecodeError, Exception):
            pass
        # 数组解析失败，降级尝试对象
        if obj_start >= 0:
            try:
                decoder = json.JSONDecoder()
                _obj, pos = decoder.raw_decode(raw, obj_start)
                return raw[obj_start : obj_start + pos]
            except (json.JSONDecodeError, Exception):
                pass
    elif obj_start >= 0:
        # { 出现在 [ 之前或无 [ → 外层是对象 → 优先尝试解析对象
        try:
            decoder = json.JSONDecoder()
            _obj, pos = decoder.raw_decode(raw, obj_start)
            return raw[obj_start : obj_start + pos]
        except (json.JSONDecodeError, Exception):
            pass
        # 对象解析失败，降级尝试数组
        if arr_start >= 0:
            try:
                decoder = json.JSONDecoder()
                _obj, pos = decoder.raw_decode(raw, arr_start)
                return raw[arr_start : arr_start + pos]
            except (json.JSONDecodeError, Exception):
                pass

    # 第 3 步：兜底 — 用正则贪婪匹配
    m = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", raw, re.DOTALL)
    if m:
        return m.group(1).strip()
    m = re.search(r"\[.*\]", raw, re.DOTALL)
    if m:
        return m.group(0).strip()
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if m:
        return m.group(0).strip()
    return raw.strip()


def _repair_truncated_json(text: str) -> str:
    """修复 token 截断导致的不完整 JSON（补全未闭合的引号和括号）。"""
    # 统计未闭合的引号数（忽略转义引号）
    in_string = False
    escape_next = False
    quote_count = 0
    for ch in text:
        if escape_next:
            escape_next = False
            continue
        if ch == "\\":
            escape_next = True
            continue
        if ch == '"':
            quote_count += 1
            in_string = not in_string
    # 奇数个引号 → 有未闭合的字符串，补上闭合引号
    if quote_count % 2 != 0:
        text += '"'
    # 用栈追踪未闭合的 { [ ，补上对应的闭合符号
    stack: list[str] = []
    in_str = False
    esc = False
    for ch in text:
        if esc:
            esc = False
            continue
        if ch == "\\":
            esc = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if in_str:
            continue
        if ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]":
            if stack and stack[-1] == ch:
                stack.pop()
    for closer in reversed(stack):
        text += closer
    return text


def parse_llm_json(raw_text: str, context: str = "") -> dict | list:
    """从 LLM 输出中提取并解析 JSON。

    5 级修复兜底：
    1. 直接解析
    2. 中文引号替换 + 尾逗号移除 + 单引号替换
    3. 截断修复（补全未闭合的引号和括号）
    4. 正则贪婪匹配兜底

    Args:
        raw_text: LLM 的原始输出文本。
        context: 上下文标识，用于日志。

    Returns:
        解析后的 dict 或 list。

    Raises:
        ValueError: 无法从 LLM 输出中提取有效 JSON。
    """
    cleaned = extract_json_raw(raw_text)

    # 第 1 步：直接解析
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # 第 2 步：处理 LLM 常见的 JSON 格式问题
    fixed = cleaned.replace(""", '"').replace(""", '"')
    fixed = fixed.replace("'", "'").replace("'", "'")
    fixed = fixed.replace("'", '"')
    fixed = re.sub(r",\s*([\]}])", r"\1", fixed)
    try:
        return json.loads(fixed)
    except json.JSONDecodeError:
        pass

    # 第 3 步：截断修复（补全未闭合的引号和括号）
    try:
        repaired = _repair_truncated_json(fixed)
        return json.loads(repaired)
    except json.JSONDecodeError:
        pass

    # 第 4 步：正则贪婪匹配兜底
    m = re.search(r"\{[\s\S]*\}", cleaned)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            pass
    m = re.search(r"\[[\s\S]*\]", cleaned)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            pass

    # 全部失败
    error_msg = "无法从 LLM 输出中提取有效 JSON"
    if context:
        error_msg += f"（{context}）"
    error_msg += f": {cleaned[:200]}..."
    logger.error(error_msg)
    raise ValueError(error_msg)
