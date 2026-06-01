/**
 * 万无一失的 JSON 强力提取/清洗函数
 * ====================================
 * 功能：将 AI 输出的不稳定文本（可能带 ```json 标记、前导废话、尾随注释）中
 *       精准提取最外层 JSON 对象/数组并解析，解析失败返回 null，绝不抛异常。
 *
 * 适用场景：
 *  - AI 返回 "```json\n{\"name\":\"张三\"}\n```"
 *  - AI 返回 "好的，这是生成的角色：{\"name\":\"张三\"} 请注意查收"
 *  - 任何包含 JSON 但夹杂了 Markdown 标记或杂音的文本
 */
export function safeParseJson<T = unknown>(rawStr: string): T | null {
  try {
    // 第 1 步：剔除 ```json 和 ``` 标记以及前后换行/空白
    let cleanStr = rawStr
      .replace(/```json\s*/gi, '')
      .replace(/```\s*/gi, '')
      .trim()

    // 第 2 步：如果清洗后仍是空字符串，直接返回 null
    if (!cleanStr) return null

    // 第 3 步：尝试直接解析（如果已经是标准 JSON）
    try {
      return JSON.parse(cleanStr) as T
    } catch {
      // 不是标准 JSON，继续清洗
    }

    // 第 4 步：用正则精准提取最外层 {...} 或 [...] 内容
    // 优先匹配对象 {}，因为 AI 最常返回 JSON 对象
    const objectMatch = cleanStr.match(/\{[\s\S]*\}/)
    if (objectMatch) {
      cleanStr = objectMatch[0]
    } else {
      const arrayMatch = cleanStr.match(/\[[\s\S]*\]/)
      if (arrayMatch) {
        cleanStr = arrayMatch[0]
      }
    }

    return JSON.parse(cleanStr) as T
  } catch (e) {
    console.error('[safeParseJson] JSON 清洗解析失败，原始文本:', rawStr)
    return null
  }
}

/**
 * 判断一个字符串是否看起来像是未解析的 JSON 对象/数组文本。
 * 用于检测后端降级返回时将原始 LLM 文本直接填入字段的「脏数据」。
 */
export function looksLikeJsonBlob(str: string | null | undefined): boolean {
  if (!str) return false
  const trimmed = str.trim()
  // 以 { 或 [ 开头 → 可能是 JSON
  if (!trimmed.startsWith('{') && !trimmed.startsWith('[')) return false
  // 尝试解析，解析成功说明是干净 JSON（不需要再清洗）；解析失败说明是脏数据
  try {
    JSON.parse(trimmed)
    return false // 干净 JSON 不算 blob
  } catch {
    // 解析失败 → 可能是带废话的脏 JSON 或格式有问题的文本
    return trimmed.includes('"') || trimmed.includes(':')
  }
}

/**
 * 深度清洗字符串变量中的所有 ```json / ``` 标记。
 * 这是轻量级版本，仅做文本替换，不做 JSON 解析。
 */
export function stripJsonMarkers(str: string | null | undefined): string | null {
  if (!str) return null
  const cleaned = str.replace(/```json\s*/gi, '').replace(/```\s*/gi, '').trim()
  return cleaned || null
}
