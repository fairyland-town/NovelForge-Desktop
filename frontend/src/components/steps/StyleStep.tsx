/* ──────────────────────────────────────────────
   StyleStep — 三层优雅布局（桌面端重构版）
   1. 🔥 爆款一键预设（核心推荐区域）
   2. 📚 常规小说流派（基础选择区域）
   3. ⚙️ 高级自定义（折叠面板）

   🧠 脑洞灵感库：从后端动态获取，支持消耗后触发异步 AI 补货
   📊 番茄风向标：根据当前热门趋势生成题材
   ────────────────────────────────────────────── */

import { useState, useMemo, useRef, useEffect, useCallback } from 'react'
import {
  analyzeStyle, generateRandomIdeaFull, consumeIdea, fetchIdeas,
  fetchMarketTrends, refreshMarketTrends, generateMarketTrendIdea,
} from '../../services/api'
import { useGenerationStore } from '../../stores/generationStore'
import { useReadOnlyToast } from '../useReadOnlyToast'
import ReadOnlyBanner from '../ReadOnlyBanner'
import Loading from '../common/Loading'
import type { StyleProfile } from '../../types'
import { Check, ChevronDown, Wand2, Search, Trash2, TrendingUp, RefreshCw } from 'lucide-react'
import { Textarea } from '../ui/textarea'
import { Select } from '../ui/select'

const cardCls = 'bg-white dark:bg-[#2C2C2E] rounded-2xl border border-black/[0.12] dark:border-white/[0.06] shadow-[0_1px_3px_rgba(0,0,0,0.08),0_4px_12px_rgba(0,0,0,0.06)] dark:shadow-[0_2px_12px_rgba(0,0,0,0.2)]'

interface Props {
  onConfirm: () => void
}

/* ── 三大爆款预设 ──────────────────────── */

const PRESET_CARDS = [
  {
    id: 'tomato_爽文',
    name: '番茄无脑爽文',
    emoji: '🍅',
    description: '开局即巅峰，系统加持，爽点极其密集，疯狂打脸绝不憋屈',
    gradient: 'from-red-500 via-orange-400 to-yellow-400',
    style_prompt:
      '【番茄小说无脑爽文创作核心铁律（完整版）】\n' +
      '你正在创作一篇面向下沉市场的「番茄风格」爽文。\n' +
      '你必须严格遵守以下铁律：\n\n' +
      '1.【开局即巅峰】第一章就必须抛出金手指/系统/穿越/重生，绝不允许平淡铺垫。' +
      '读者没有耐心，前200字必须制造强烈冲突并切入正题，迅速抓住眼球。\n\n' +
      '2.【极致的反差代入】主角初始身份设定要极度贴近底层（如外卖员、保安、打工人、舔狗等），' +
      '结合最逆天的外挂，精准直击读者的现实痛点，提供最暴力的情绪补偿。\n\n' +
      '3.【爽点密度极高】每500字必须有一个小爽点（打脸/装逼/获得奖励/升级/捡漏），' +
      '每章至少保证3个大爽点。\n\n' +
      '4.【即时满足不慢热】主角的每一个目标（无论是赚钱还是打怪）都必须在极短时间内获得超额回报，' +
      '拒绝画大饼、拒绝慢热铺垫。\n\n' +
      '5.【疯狂打脸绝不憋屈】主角被看不起或挑衅后最多忍3秒，必须立刻、当场、暴力反击打脸。' +
      '绝对不允许长期憋屈、虐主或"君子报仇十年不晚"。\n\n' +
      '6.【情绪第一，逻辑第二】优先保证"爽"的情绪体验，规则可以打破，现实逻辑可以不严谨，' +
      '设定可以简单粗暴，但爽感必须拉满。一切剧情漏洞在绝对的爽感面前都可以被原谅。\n\n' +
      '7.【绝对无敌与数值爆炸】主角必须永远处于"降维打击"状态，严禁出现战败、重伤逃遁或被废修为的情节。' +
      '财富或战斗力必须呈指数级、通货膨胀式增长，用数值爆炸刺激多巴胺。\n\n' +
      '8.【系统面板与数据化反馈】善用系统提示（"叮！"）、属性面板、任务列表等视觉化、数据化手段增强爽感，' +
      '用直观的数字增长让读者清晰感知到主角变强。\n\n' +
      '9.【反派降智与工具人化】反派不需要复杂的作案动机和智商，他们存在的唯一价值就是极度狂妄、头铁、' +
      '毫无逻辑地看不起主角，然后给主角送经验、爆金币。\n\n' +
      '10.【震惊旁白与"迪化"效应】主角装逼必须要有"观众"。每次展现实力，必须安排围观群众"倒吸一口凉气"，' +
      '或者各路大佬"疯狂脑补主角的恐怖背景"。旁人的反应就是爽感的最大放大器。\n\n' +
      '11.【极简三观与感情绝不内耗】顺我者昌逆我者亡，报恩报仇皆要极致。异性配角必须优质且"无脑倒贴"。' +
      '严禁出现三角恋纠缠、狗血误会、或者拖后腿需要主角内耗的感情戏。\n\n' +
      '12.【黄金断章，强制留存】每一章的结尾必须卡在"高潮爆发的前一秒"或"巨大悬念揭晓的瞬间"（如：反派刚嚣张完主角正要抬手），' +
      '利用断章强制读者点击"下一章"。\n\n' +
      '13.【书名直白，简介即高潮】书名必须长，直接把最大卖点和核心金手指砸在读者脸上。' +
      '简介拒绝优美文笔，前三句话必须点明：主角身份、逆天外挂和最爽的核心冲突。\n\n' +
      '14.【口语短句与碎颅式分段】行文以短句为主，段落必须简短（手机屏幕上一段不超过三行），' +
      '对话密集，动作果断。绝对拒绝长篇大论的景物描写或复杂的心理独白。\n\n' +
      '15.【无限套娃与长线爆款架构】彻底摒弃中短篇的完结思维！必须植入「超大长篇爆款」的推演逻辑。' +
      '严禁在前期把逼装完、把底牌打光！必须设计无限套娃的地图升级体系（如：下界横推无敌后，发现只是更高位面的新手村，不断飞升/换地图继续降维打击）。' +
      '全书需预留无上限的副本与新势力空间，确保能支撑起极其庞大的连载体量与战力膨胀，绝不可过早触及世界战力天花板。',

  },
  {
    id: 'qidian_硬核玄幻',
    name: '起点硬核玄幻',
    emoji: '⚔️',
    description: '代价守恒，智商博弈，群像刻画，呼吸式节奏',
    gradient: 'from-indigo-600 via-purple-600 to-blue-500',
    style_prompt:
      '【起点硬核玄幻创作铁律（完整版）】\n' +
      '你正在创作一篇面向核心读者的「起点风格」硬核玄幻。\n' +
      '你必须严格遵守以下铁律：\n\n' +
      '1.【代价守恒与异化危机】力量绝不凭空产生。获取和使用超凡力量必须支付残酷的代价' +
      '（理智降低、肉体畸变、人性流失或寿命折损）。超凡之路伴随着疯狂与失控的边缘试探，' +
      '"如何保持自我"比"如何变强"更重要。\n\n' +
      '2.【信息即力量（认知危害）】抛弃纯粹的面板数值比拼，确立"信息差博弈"。' +
      '掌握隐秘知识不仅是破局的关键，高级别的信息甚至自带"认知危害"（直视神明或了解禁忌知识会直接导致疯狂或死亡）。' +
      '主角的升级往往是"权限与信息"的升级。\n\n' +
      '3.【智商博弈与反派信仰化】彻底消灭无脑狂怒的脸谱化反派。所有人智商全程在线，' +
      '反派必须有极其严密的逻辑、深远的宏图大计，甚至有着令人动容的崇高信仰。' +
      '主角的每一次胜利都必须建立在精细的算计、情报的辗轧和底牌的极限互换上。\n\n' +
      '4.【碎片叙事与历史考古】世界观不能一股脑抛给读者，必须采用"碎片化/魂系叙事"。' +
      '通过失落的日记、残破的遗迹、古老的非凡物品，让读者跟随主角像考古学家一样，' +
      '一点点拼凑出庞大、诡异且存在断层的真实世界历史，以此提供极强的探索欲。\n\n' +
      '5.【卷末高潮与极致的延迟满足】放弃"章章打脸"的短频快节奏。采用"草蛇灰线，伏脉千里"的结构。' +
      '用几十甚至上百章的篇幅铺垫细节、积累压抑感，最终在卷末爆发大事件，所有线索瞬间收束，' +
      '主角在绝境中掀开底牌完成史诗级破局。\n\n' +
      '6.【外挂/金手指的底层本土化】系统或外挂不能是突兀的"异界高级科技"。' +
      '必须在故事中后期揭示其符合世界底层逻辑的"本源"——它往往是远古旧神的遗留、高维规则的具象化，' +
      '或者是某场跨越纪元大局的陷阱，甚至外挂本身也是需要警惕的对象。\n\n' +
      '7.【鲜活群像·多视角叙事】世界不是为了主角而存在的。配角必须拥有极强的独立生命力，' +
      '有完整的个人弧光、自己的阵营立场和生死悲欢。每卷/每弧至少安排 2~3 个"非主角视角"章节或段落，' +
      '通过配角视角展现反派布局、盟友冒险、中立势力观察。每个重要配角（至少 5 个）必须有独立的目标、困境、成长和结局。' +
      '配角不是工具人，而是与主角在同一个世界中各自挣扎的独立个体。\n\n' +
      '8.【宿命感与克制的情感线】绝不写无脑倒贴的后宫。男女情感甚至可以缺席，' +
      '取而代之的是极致的"羁绊"。这种羁绊往往建立在生死与共、理念相投或是为了同一个悲壮目标而前行的宿命感上。' +
      '发糖要克制，刀子要深沉。\n\n' +
      '9.【战斗描写·规则碰撞】每一个超凡职业/途径都有极其严格的扮演守则或晋升仪式。' +
      '战斗不再是简单的"灵力对轰"，而是"规则的碰撞"与"概念的压制"。战斗场景禁止写成"数值对轰"，' +
      '必须包含：① 环境利用（地形、天气、特殊规则场）；② 策略博弈（双方的试探、假动作、底牌互亮）；' +
      '③ 代价呈现（使用能力的副作用、消耗、风险）；④ 旁观者反应（其他角色的震惊、分析、恐惧）。' +
      '一场高质量战斗至少 2000 字，要有"起手-试探-升级-转折-高潮-收尾"的完整节奏。\n\n' +
      '10.【场景白描·五感沉浸】拒绝现代网络流行语烂梗（除非设定是第四天灾/玩家流）。' +
      '采用极具质感、沉稳且带有一定翻译腔或写实感的文笔。每个新场景首次出现时，必须用至少 3 种感官' +
      '（视觉、听觉、嗅觉、触觉、味觉）进行环境白描。场景描写不是"装饰"，而是情绪和信息的载体——' +
      '通过环境细节暗示危险、展现世界状态、烘托角色心理。拒绝干枯叙述。\n\n' +
      '11.【智斗描写·信息差博弈】涉及智斗/谋略的场景，必须让读者能"参与推理"：' +
      '先展示关键线索（但不点破），让角色通过逻辑推演得出结论，最后揭晓答案时读者产生"原来如此"的恍然大悟感。' +
      '禁止"信息黑箱"——不能让角色突然知道读者不知道的信息来强行破局。\n\n' +
      '12.【呼吸式节奏·快慢交替】拒绝"章章高潮"或"章章铺垫"的单一节奏。必须采用"呼吸式"节奏编排：' +
      '紧张高潮章节（10~15 章一个完整冲突弧）→ 舒缓过渡章节（3~5 章的日常/修炼/人物刻画/世界观补充）→ 再次紧张。' +
      '快节奏章节侧重"事件推进、冲突爆发、反转翻盘"；慢节奏章节侧重"人物内心、势力暗流、世界观细节、伏笔埋设"。两者缺一不可，慢章节是快章节的"蓄力"。\n\n' +
      '13.【史诗级超大长篇定调】全书必须锚定「史诗级大长篇巨制」的推演框架。在底层世界观上留足极其广阔的纵深感。' +
      '主角当前的地图与接触的势力绝对只是冰山一角，务必埋下跨越极其漫长篇幅的长线伏笔与终极悬念。' +
      '通过层层剥洋葱式的地图解锁与极其森严的战力壁垒，确保世界观能完美支撑起浩瀚的连载篇幅，切忌战力崩坏或过早揭示世界终极真相。',

  },
  {
    id: 'naodong_无限流',
    name: '脑洞无限流',
    emoji: '🧠',
    description: '第四天灾，规则卡BUG，系统崩溃',
    gradient: 'from-teal-400 via-cyan-500 to-emerald-400',
    style_prompt:
      '【现代脑洞无限流创作铁律（系统核心模块版）】\n' +
      '你正在创作一篇高概念的「无限流/规则怪谈」小说。\n' +
      '你必须严格遵守以下铁律：\n\n' +
      '1.【人设铁律：第四天灾与乐子人视角】主角必须具备异于常人的脑回路（如：极致乐子人、绝对理性利己者、高智商狂徒）。' +
      '面对生死危机的态度必须是"兴奋与好奇"，将一切高危副本视作通关游戏。绝对拒绝苦大仇深的普通人挣扎求生流。\n\n' +
      '2.【解构铁律：严肃场景的反向压榨】极度反差感。无论面对多么强大、严肃的副本势力（不可名状的怪物、全知全能的AI、残酷的末日暴君），' +
      '绝不走常规"苦战求生"路线。将严肃压抑的场景变为主角的试验田，通过忽悠、诈骗、或物理降维打击，对原住民进行反向霸凌。\n\n' +
      '3.【破局铁律：底层逻辑与疯狂卡BUG】物理说服与逻辑漏洞。通关永远不走系统预设路线。' +
      '强制改变通关条件（如：引爆炸药改变地形通关、利用规则条文的语病让Boss互殴、将大逃杀玩成模拟经营）。\n\n' +
      '4.【副本铁律：原创多元宇宙与规则束缚】抛弃传统影视动漫IP，采用全原创多元副本（赛博朋克、蒸汽废土、暗黑童话、规则怪谈等）。' +
      '副本必须存在"极其严苛的规则限制"或"看似无解的死局"。规则越森严，越能衬托主角"不讲武德破局"时的脑洞惊艳感。\n\n' +
      '5.【交互铁律：系统与主办方的"受害者化"】系统/幕后黑手去神格化。' +
      '系统不再是冷酷无情的主宰。系统必须经常被主角的离谱操作搞到"崩溃"、"宕机"、"疯狂打补丁"，系统提示音需带有破防情绪。\n\n' +
      '6.【奖励铁律：因果律级别的离谱道具】道具必须充满抽象感与因果律属性，且带有奇葩的负面代价。' +
      '拒绝常规RPG装备（如火球术、激光剑）。示例："百分百空手接白刃（但必须双方一起下跪）"。道具越无厘头，在严肃战斗中的节目效果越好。\n\n' +
      '7.【情绪铁律：场外吐槽与围观效应】引入极强的互动感与直播感。' +
      '副本内外必须有观众（高维神明、其他玩家、弹幕网友或惊呆的NPC）全程围观。利用观众的三观崩塌和怀疑人生，作为"吐槽役"侧面放大主角操作的离谱程度。\n\n' +
      '8.【道德铁律：灵活行事与底线守恒】伪反派真守序。主角为了通关可以不择手段、压榨NPC、戏弄反派，' +
      '但在大是大非上必须拥有独特且坚定的"诡异底线"。绝不能变成毫无底线的反人类屠夫，保证角色依然讨喜。\n\n' +
      '9.【智商铁律：逻辑闭环与拒绝纯无厘头】荒诞表象下的极度严密。' +
      '主角的"神经病操作"剥开表象后，必须基于对副本规则的深度理解、高智商算计和精准情报分析。' +
      '读者笑完后必须产生"原来这是最优解"的恍然大悟感。\n\n' +
      '10.【节奏铁律："手风琴式"长短副本交替】短副本（10-25章）核心为"抛梗"与"快感释放"，单一脑洞，摧毁规则后光速结算脱离，保持新鲜感。' +
      '长副本（40章以上）核心为"宏大叙事"与"卷末高潮"，多层嵌套规则，拆解为多个阶段性小目标，持续提供正反馈。' +
      '排列组合：绝不连续排布两个长副本，严格执行"短-短-长-短"的交错节奏。\n\n' +
      '11.【无尽副本与超长线解构架构】请立刻激活「大长篇无限流」的生成引擎。绝对不要在早期暴露系统真相或终极幕后黑手！' +
      '必须构建极其宏大且具无限延展性的多元宇宙框架，确保能容纳无上限的、画风迥异的诡异副本。' +
      '主线真相必须极度深邃，像剥洋葱一样缓慢揭开；副本之间需穿插深远的长线现实伏笔，' +
      '保证整个故事结构能支撑起漫长无尽的脑洞狂欢与规则解构，拒绝任何形式的仓促收尾。',
      
  },
  {
    id: 'fanqie_都市逆袭',
    name: '番茄都市逆袭',
    emoji: '🏙️',
    description: '草根逆袭，身份反转，财富碾压，圈层突破',
    gradient: 'from-blue-500 via-cyan-500 to-teal-400',
    style_prompt:
      '【番茄都市逆袭流创作铁律】\n' +
      '你正在创作一篇「都市逆袭」小说，核心是阶层跃迁与身份反转。\n' +
      '你必须严格遵守以下铁律：\n\n' +
      '1.【起点极低·痛点精准】主角开局必须处于社会底层（被退婚/被开除/被看不起/负债累累），' +
      '精准击中读者的现实焦虑。逆袭的起点越低，爽感越强。\n\n' +
      '2.【财富可视化·消费爽感】金钱必须具象化。不要写"他很有钱"，要写"他随手甩出黑卡买了整层楼"。' +
      '每一章都要有消费场景（豪车/名表/豪宅/私人飞机），用物质冲击刺激多巴胺。\n\n' +
      '3.【身份反转·打脸循环】核心节奏：被看不起→暴露身份→对方跪舔→更大的势力看不起→再暴露。' +
      '身份要一层一层剥，永远有更大的后台在后面。打脸要连环打，不能只打一次就结束。\n\n' +
      '4.【圈层突破·势利眼群像】设计完整的鄙视链：穷人→中产→富人→顶级豪门→隐世家族。' +
      '每个圈层都有代表性的势利眼角色，他们的态度会随着主角身份暴露而180度翻转。\n\n' +
      '5.【金手指不限于系统】金手指可以是：传承/觉醒/血脉/奇遇/重生记忆/医术/鉴宝/武道。' +
      '不强制绑定"系统"，但金手指必须能直接转化为财富或权力。\n\n' +
      '6.【感情线·征服而非倒贴】女主不是无脑倒贴，而是被主角的实力和人格魅力征服。' +
      '可以设置"先婚后爱"或"契约婚姻"等经典桥段，但要有情感递进，不能突然就爱上。\n\n' +
      '7.【节奏极快·三章一高潮】每三章必须完成一个小逆袭循环（被挑衅→反击→打脸成功）。' +
      '拒绝长篇铺垫，第一章就要有冲突。商战/家族争斗/感情线交织推进，不能单线拖沓。\n\n' +
      '8.【口语化·短句为主】行文口语化，对话要像真人说话。段落简短，适合手机阅读。' +
      '拒绝文绉绉的书面语和大段心理描写。',
  },
  {
    id: 'fanqie_历史争霸',
    name: '番茄历史争霸',
    emoji: '⚔️',
    description: '种田基建，军事征伐，权谋朝堂，势力扩张',
    gradient: 'from-amber-600 via-yellow-600 to-orange-500',
    style_prompt:
      '【番茄历史争霸流创作铁律】\n' +
      '你正在创作一篇「历史争霸」小说，核心是穿越古代建立势力、争霸天下。\n' +
      '你必须严格遵守以下铁律：\n\n' +
      '1.【穿越开局·现代优势】主角穿越到古代（或架空历史），利用现代知识碾压古人。' +
      '知识可以是：军事战术/农业技术/工业制造/商业思维/医学常识。但要合理，不能直接造核弹。\n\n' +
      '2.【种田基建·势力养成】核心玩法是"从零开始建设势力"：招兵买马→发展农业→建立工坊→训练军队→扩张领土。' +
      '每一章都要有"势力增长"的反馈，让读者看着主角的地盘一点点变大。\n\n' +
      '3.【军事征伐·热血燃向】战斗描写要有画面感：排兵布阵、奇袭伏击、攻城守城。' +
      '主角的军事才能要体现在战术层面（以少胜多、声东击西），不能只是"人多力量大"。\n\n' +
      '4.【权谋朝堂·暗流涌动】朝堂斗争不能写成宫斗剧。要有：派系博弈、情报暗战、经济封锁、外交斡旋。' +
      '主角既要打仗也要搞政治，两手都要硬。\n\n' +
      '5.【人才收集·群英荟萃】设计有魅力的文臣武将角色，每个人都有独特性格和能力。' +
      "主角'收服人才'的过程要有戏剧性（三顾茅庐/以德服人/不打不相识），不能直接'系统招募'。" +
      '\n\n' +
      '6.【历史感·接地气】虽然是爽文，但要有历史质感：服饰/饮食/礼仪/建筑要符合时代背景。' +
      '可以架空但不能魔改，读者是来看历史争霸的不是来看修仙的。\n\n' +
      '7.【节奏：小胜→大胜→危机→逆转】每卷节奏：小胜积累信心→遭遇大危机→绝境逆转→势力飞跃。' +
      '不能一直顺风顺水，要有"差点翻车"的紧张感。\n\n' +
      '8.【长线布局·天下大势】前期的种田扩张只是铺垫，后期要揭示更大的天下格局：' +
      '外族入侵/王朝更替/大陆争霸。确保世界观能支撑超长篇连载。',
  },
  {
    id: 'qidian_凡人修仙',
    name: '起点凡人流修仙',
    emoji: '🧘',
    description: '苟道长生，资源为王，谨慎发育，绝不浪',
    gradient: 'from-green-500 via-emerald-500 to-teal-500',
    style_prompt:
      '【起点凡人流修仙创作铁律】\n' +
      '你正在创作一篇「凡人流修仙」小说，核心是苟道长生、资源争夺。\n' +
      '你必须严格遵守以下铁律：\n\n' +
      '1.【凡人开局·无根无基】主角必须是真正的凡人——没有逆天血脉、没有远古传承、没有系统外挂。' +
      '唯一的"金手指"是谨慎的性格和一点点运气。出身越普通，读者越有代入感。\n\n' +
      '2.【苟道至上·绝不浪】主角的核心生存哲学是"苟"：能跑绝不打、能偷绝不抢、能忍绝不爆发。' +
      '遇到比自己强的对手，第一反应是"怎么逃"而不是"怎么打"。宁可错过机缘也不冒险。\n\n' +
      '3.【资源为王·修炼经济学】修仙不是靠天赋，是靠资源。灵石/丹药/功法/法宝都是稀缺资源。' +
      '主角的每一次突破都建立在"攒够了资源"的基础上。要写出"为了一颗丹药算计三天"的紧张感。\n\n' +
      '4.【长生久视·时间跨度】故事时间跨度极大（百年/千年/万年），主角的敌人换了一茬又一茬。' +
      '曾经的天才陨落了，曾经的强者老死了，只有主角还活着。"活得久"本身就是最大的金手指。\n\n' +
      '5.【修仙社会·弱肉强食】修仙界不是武侠江湖，是赤裸裸的丛林法则。' +
      '没有正义邪恶之分，只有实力强弱。宗门/家族/散修之间的利益博弈才是主线。\n\n' +
      '6.【战斗：算计大于热血】战斗不是"热血对轰"，是"底牌互亮"。' +
      '主角每次出手前都要做大量准备：侦查对手→准备法宝→布置陷阱→预留退路。' +
      '打赢了不是因为强，是因为准备得比对手充分。\n\n' +
      '7.【慢热节奏·厚积薄发】前期大量铺垫（50-100章）建立世界观和修炼体系，' +
      '中期开始"小爆发"，后期才是"大爆发"。拒绝前期就无敌，主角要"装孙子"很久。\n\n' +
      '8.【世界观宏大·飞升体系】下界→中界→上界→仙界→更高位面，每一层都有新的规则和势力。' +
      '主角在下界是蝼蚁，飞升后又要重新开始苟。确保世界观能支撑千万字级连载。',
  },
  {
    id: 'game_第四天灾',
    name: '游戏第四天灾',
    emoji: '🎮',
    description: '玩家视角，NPC受害，论坛吐槽，群像刻画',
    gradient: 'from-violet-500 via-purple-500 to-fuchsia-500',
    style_prompt:
      '【游戏第四天灾流创作铁律】\n' +
      '你正在创作一篇「第四天灾」小说，核心是玩家穿越到游戏世界、以NPC视角看玩家。\n' +
      '你必须严格遵守以下铁律：\n\n' +
      '1.【NPC视角·反套路】主角是原住民NPC，不是玩家。他能看到玩家的"玩家行为"（无限复活/接任务/下线消失），' +
      '但其他玩家不知道他是NPC。用NPC的视角吐槽玩家的"第四天灾"行为。\n\n' +
      '2.【玩家骚操作·节目效果】玩家是"天灾"：他们不怕死、不讲道理、到处搞破坏。' +
      '设计各种玩家的骚操作：卡BUG/刷副本/团建冲锋/对NPC做奇怪的事。用玩家的混乱衬托主角的无奈。\n\n' +
      '3.【论坛/世界频道·吐槽担当】穿插"玩家论坛"或"世界频道"的聊天内容，' +
      '用玩家的吐槽和讨论推动剧情。论坛体是重要的叙事工具，不是可有可无的装饰。\n\n' +
      '4.【群像刻画·公会政治】玩家不是一个人，是一个群体。设计不同的公会/势力：' +
      '硬核PVP公会/休闲种田公会/剧情党/商人公会。公会之间的争斗和合作是重要支线。\n\n' +
      '5.【游戏机制·数据化】保留游戏元素：等级/技能/装备/任务/成就/排行榜。' +
      '但主角作为NPC，可能有独特的"反游戏"能力（如：给玩家发任务/控制副本BOSS）。\n\n' +
      '6.【反差感·严肃与搞笑并存】主线可以是严肃的（世界危机/阴谋/战争），' +
      '但穿插大量玩家的搞笑行为作为调剂。严肃场景和沙雕场景交替，形成独特节奏。\n\n' +
      '7.【NPC觉醒·打破第四面墙】主角逐渐意识到自己是"游戏中的NPC"，' +
      '开始利用这个认知优势：知道玩家的弱点、知道游戏机制、知道版本更新内容。\n\n' +
      '8.【长线运营·版本更新】故事结构模拟游戏运营：每个版本更新带来新地图/新副本/新机制。' +
      '主角作为NPC要适应每次"版本更新"带来的变化。确保世界观能支撑超长篇。',
  },
  {
    id: 'survival_生存经营',
    name: '生存经营流',
    emoji: '🏠',
    description: '末世囤货，基地建设，资源管理，势力扩张',
    gradient: 'from-gray-500 via-stone-500 to-zinc-600',
    style_prompt:
      '【生存经营流创作铁律】\n' +
      '你正在创作一篇「生存经营」小说，核心是末世/废土环境下的生存与基地建设。\n' +
      '你必须严格遵守以下铁律：\n\n' +
      '1.【开局即危机·生存压力】开局必须是末世/废土/天灾降临，生存环境极度恶劣。' +
      '食物/水/药品/武器都是稀缺资源，主角的第一要务是"活过今天"。\n\n' +
      '2.【囤货系统·资源可视化】金手指是"囤货"：重生/穿越前知道末世要来，提前囤积物资。' +
      '或者有空间/仓库类能力。资源数量要具体化（多少箱罐头/多少升水/多少发子弹），给读者"经营感"。\n\n' +
      '3.【基地建设·从零到帝国】核心玩法是"建基地"：找据点→加固防御→开垦农田→建立工坊→收容幸存者→扩张领地。' +
      '每一章都要有"基地升级"的反馈，从避难所到小镇到城市到帝国。\n\n' +
      '4.【资源管理·硬核经营】不能只写"基地变大了"，要写出经营细节：' +
      '粮食产量/人口分配/防御工事/外交关系/贸易路线。让读者有"玩模拟经营"的代入感。\n\n' +
      '5.【外部威胁·持续升级】基地发展的同时，外部威胁也在升级：丧尸潮/变异兽/敌对势力/天灾升级。' +
      '不能一直和平发展，要定期有"守城战"或"资源争夺战"。\n\n' +
      '6.【人性博弈·社会重建】末世不只是打怪，更是重建社会。' +
      '设计不同理念的幸存者群体：独裁者/民主派/宗教狂热者/纯掠夺者。主角要在这些势力间周旋。\n\n' +
      '7.【科技树·文明复兴】从石器时代→蒸汽时代→电气时代→信息时代，' +
      '主角带领幸存者"重新点亮科技树"。每次科技突破都是爽点。\n\n' +
      '8.【节奏：建设→危机→突破→扩张】每卷节奏：和平建设期→遭遇大危机→绝境突破→基地飞跃。' +
      '不能一直种田也不能一直打，要张弛有度。',
  },
  {
    id: 'lightnovel_二次元',
    name: '轻小说二次元',
    emoji: '🌸',
    description: '角色驱动，情感羁绊，日常温馨，异能校园',
    gradient: 'from-pink-400 via-rose-400 to-red-400',
    style_prompt:
      '【轻小说二次元创作铁律】\n' +
      '你正在创作一篇「轻小说风格」小说，核心是角色魅力与情感羁绊。\n' +
      '你必须严格遵守以下铁律：\n\n' +
      '1.【角色至上·魅力驱动】角色魅力 > 剧情 > 设定。每个角色都要有独特的"萌点"：傲娇/病娇/天然呆/中二/腹黑。' +
      '读者追的是角色，不是剧情。角色立住了，剧情再烂都有人看。\n\n' +
      '2.【情感羁绊·细腻描写】核心是"人与人之间的羁绊"：友情/爱情/师徒/宿敌。' +
      '感情要细腻：一个眼神、一句台词、一个动作，都要有情感重量。拒绝直白的"我喜欢你"，要用行动表达。\n\n' +
      '3.【日常与非日常交替】日常（校园/家庭/社团）和非日常（战斗/冒险/阴谋）交替推进。' +
      '日常是建立角色关系的土壤，非日常是升华关系的催化剂。两者缺一不可。\n\n' +
      '4.【异能/设定为角色服务】异能/超能力设定不是重点，重点是它如何影响角色关系。' +
      '比如：能读心的角色不敢交朋友、能预知未来的角色活得很痛苦。设定要为角色的情感服务。\n\n' +
      '5.【对话驱动·台词即人设】大量对话推动剧情，每句台词都要体现角色性格。' +
      '傲娇说话要"哼，才不是为了你呢"，病娇说话要"你只能看我一个人"。台词即人设。\n\n' +
      '6.【轻松基调·笑中带泪】基调是轻松愉快的，但要有"刀子"。' +
      '在温馨的日常中突然插入一个悲伤的过去或残酷的真相，形成情感冲击。笑中带泪才是好故事。\n\n' +
      '7.【校园/社团场景】如果有校园元素，社团活动是重要的剧情载体：' +
      '文化祭/体育祭/修学旅行/部室日常。这些场景天然适合展开角色互动。\n\n' +
      '8.【短弧线·快节奏】每个故事弧线10-20章，解决一个小事件。' +
      '拒绝长篇大论的铺垫，快速进入角色互动。每章结尾留一个小悬念或一个温馨瞬间。',
  },
] as const

/* ── 模板分组 ──────────────────────── */
const PRESET_GROUPS = [
  {
    name: '番茄系',
    emoji: '🍅',
    ids: ['tomato_爽文', 'fanqie_都市逆袭', 'fanqie_历史争霸'],
  },
  {
    name: '起点系',
    emoji: '⚔️',
    ids: ['qidian_硬核玄幻', 'qidian_凡人修仙'],
  },
  {
    name: '其他',
    emoji: '🌀',
    ids: ['naodong_无限流', 'game_第四天灾', 'survival_生存经营', 'lightnovel_二次元'],
  },
]

/* ── 常规流派选项 ──────────────────────── */
const GENRE_OPTIONS = [
  { value: '男频网文', label: '📚 男频网文（玄幻/仙侠/都市/科幻）' },
  { value: '女频言情', label: '💕 女频言情（古言/现言/甜宠/虐恋）' },
  { value: '日系轻小说', label: '🎌 日系轻小说（异世界/校园/日常）' },
  { value: '无限流', label: '🌀 无限流（副本闯关/数据面板）' },
  { value: '悬疑惊悚', label: '🔍 悬疑惊悚（推理/克苏鲁/恐怖）' },
  { value: '史诗奇幻', label: '🐉 史诗奇幻（西幻/权力斗争/冒险）' },
  { value: '通用', label: '🌐 通用（不限定类型）' },
]

/* ── 选择来源类型 ──────────────────────── */
type ActiveSource = 'preset' | 'genre' | 'custom' | null

/* ── 创建一个空的 StyleProfile 骨架 ────── */
function createEmptyProfile(): StyleProfile {
  const now = new Date().toISOString()
  return {
    genre: '',
    raw_text: '',
    analysis: { writing_style: '', pacing: '', characteristics: '' },
    style_prompt: '',
    custom_style_input: '',
    reference_text: '',
    version: 1,
    created_at: now,
    updated_at: now,
  }
}

/* ── 组件 ───────────────────────────────── */
export default function StyleStep({ onConfirm }: Props) {
  const { style, setStyle, setWorldDescription, isNavigatedBack } = useGenerationStore()

  const readOnly = isNavigatedBack
  const { readOnlyCaptureHandler, ToastContainer } = useReadOnlyToast()

  /* 状态 */
  const [activeSource, setActiveSource] = useState<ActiveSource>(
    style?.genre && PRESET_CARDS.some((p) => p.name === style.genre)
      ? 'preset'
      : style?.genre && GENRE_OPTIONS.some((g) => g.value === style.genre)
        ? 'genre'
        : style?.raw_text
          ? 'custom'
          : null,
  )
  const [selectedPresetId, setSelectedPresetId] = useState<string | null>(
    activeSource === 'preset' ? PRESET_CARDS.find((p) => p.name === style?.genre)?.id ?? null : null,
  )
  const [selectedGenre, setSelectedGenre] = useState(
    activeSource === 'genre' ? (style?.genre ?? '') : '',
  )
  const [rawText, setRawText] = useState(style?.raw_text ?? '')
  const [isCustomOpen, setIsCustomOpen] = useState(activeSource === 'custom')
  const [analyzing, setAnalyzing] = useState(false)
  const [error, setError] = useState('')

  const [customStyleInput, setCustomStyleInput] = useState(style?.custom_style_input ?? '')
  const [refText, setRefText] = useState(style?.reference_text ?? '')
  const [extracting, setExtracting] = useState(false)

  type IdeaItem = {
    readonly id: string
    readonly name: string
    readonly emoji: string
    readonly description: string
    readonly targetPresetId: string
    readonly world_description: string
  }

  const FALLBACK_IDEAS: IdeaItem[] = [
    {
      id: 'fallback_01', name: '捡垃圾的星际修仙者', emoji: '🤖',
      description: '修仙界被星际联邦殖民，主角靠捡垃圾合成绝世飞剑',
      targetPresetId: 'tomato_爽文',
      world_description: '【世界观：星铁修仙纪元】\n星际联邦在偶然间发现了一个隐匿在宇宙褶皱中的修仙位面，随即发动殖民战争。灵力被定义为"异常能源"并加以管制，修仙者沦为三等公民。\n\n主角本是修仙界的一名散修，在星际联邦的垃圾处理站谋生，却意外发现——联邦废弃的科技垃圾经过灵力淬炼，可以合成出远古飞剑的碎片。\n\n核心设定：通过捡拾和拆解星际科技废品，提取其中的"工业灵力"，合成出超越现代修仙体系的神兵利器。垃圾场就是主角的秘境。',
    },
    {
      id: 'fallback_02', name: '被邪神宠爱的男人', emoji: '💘',
      description: '诡异复苏，我的被动技能是让不可名状怪物爱上我',
      targetPresetId: 'naodong_无限流',
      world_description: '【世界观：诡秘恋爱季】\n全球诡异复苏，不可名状的怪物从深渊中爬出，人类陷入绝望。\n\n主角是一个平平无奇的上班族，觉醒了史上最废被动技能——"万人迷光环（异常版）"。所有诡异生物看到他都会陷入疯狂的爱恋，追着他求亲亲抱抱举高高。\n\n核心设定：别人在诡异中求生，主角在诡异中被求偶。当旧日支配者捧着玫瑰花单膝跪地，全世界的异能者都疯了。主角：我只想当个普通人啊！！！',
    },
    {
      id: 'fallback_03', name: '魔法学校的科学修仙', emoji: '🔬',
      description: '重生之我在魔法学校搞科学修仙，用物理定律吊打禁咒',
      targetPresetId: 'qidian_硬核玄幻',
      world_description: '【世界观：理综修仙学】\n主角重生到一个魔法与剑的异世界，成为霍格沃兹-like 魔法学校的一名新生。\n\n但他发现这个世界的魔法体系极其低效——施法靠咏唱、魔力靠血统。于是他开始用前世的科学知识重新解构魔法。\n\n核心设定：用热力学第二定律改良火球术，用麦克斯韦方程组重构护盾魔法，用相对论解读空间魔法。当别人在背咒语时，主角在列微分方程。期末考试：主角用一颗"微型太阳"（可控核聚变）把考场炸了。',
    },
    {
      id: 'fallback_04', name: '末世外卖侠', emoji: '🍔',
      description: '末世降临，别人的异能是雷电火焰，我的金手指是点外卖',
      targetPresetId: 'tomato_爽文',
      world_description: '【世界观：饿了么末世】\n生化危机爆发，文明崩塌。幸存者们觉醒各式异能：控火、雷电、冰封万里。\n\n主角觉醒的异能却是——"美团外卖永不掉线"。无论身处何地，只要打开手机 APP，30 分钟内热乎的餐食必达。甚至在丧尸堆里也能收到奶茶。\n\n核心设定：外卖品质随幸存者等级提升而升级。LV1 蛋炒饭，LV10 佛跳墙，LV50 龙肝凤髓。当最强异能者用禁咒对轰时，主角架起烧烤摊，用一份孜然羊肉收编了隔壁基地的觉醒者军团。',
    },
    {
      id: 'fallback_05', name: '摆烂女配逆袭了', emoji: '😴',
      description: '穿成恶毒女配后我直接摆烂，男主却疯了一样倒贴',
      targetPresetId: 'tomato_爽文',
      world_description: '【世界观：女配摆烂法则】\n主角穿进一本虐文里，成了那个恶毒女配——按照剧情，她应该疯狂陷害女主、被男主厌弃、最后惨死街头。\n\n主角：累了，毁灭吧。她直接退婚、躺平、在城郊开了家茶馆。男主今天来退婚？"好的，婚书给你，出门左转不送。"\n\n核心设定：当女配不再按剧本走，整个世界开始崩坏。男主发现没有恶毒女配的剧情索然无味，开始疯狂倒贴。女主因为没有对手戏，演技生疏被读者骂上热搜。系统急得跳脚：求你了，陷害一下女主吧！主角：不加钱不干。',
    },
    {
      id: 'fallback_06', name: '看穿血条的男人', emoji: '👁️',
      description: '全球进入 RPG 游戏，只有我能看穿 NPC 的血条和隐藏任务',
      targetPresetId: 'naodong_无限流',
      world_description: '【世界观：真实RPG】\n全球所有人被拉入一款名为"地球Online"的死亡RPG游戏。每个人都有自己的等级、属性面板、技能树。\n\n但所有人都看不到 NPC 的数据——除了主角。他能看到每个人的血条、蓝条、隐藏好感度，以及……隐藏任务触发条件。\n\n核心设定：别人打怪靠莽，主角打怪靠看血条算伤害。别人接任务靠撞运气，主角直接看 NPC 头顶的"隐藏任务可触发"标识。当全服最难的隐藏BOSS无人能过时，主角走到 BOSS 面前，递上一杯奶茶——触发特殊对话：原来BOSS是个996程序员。',
    },
    {
      id: 'fallback_07', name: '星际功德修士', emoji: '⚡',
      description: '在星际时代修炼功德，天道降下雷劫把飞船劈成渣',
      targetPresetId: 'qidian_硬核玄幻',
      world_description: '【世界观：星海渡劫】\n人类进入星际大航海时代，基因改造和机甲技术高度发达。主角却是一个古老门派的最后传人，修炼早已被遗忘的"功德修真法"。\n\n在星际时代做好事攒功德，修为突飞猛进。当他在一艘星际飞船上突破金丹期时，天道感应降下雷劫——九天神雷穿透飞船护盾，将价值百亿星币的旗舰劈成太空垃圾。\n\n核心设定：功德值可量化，做好事涨修为。雷劫无视科技防护，专劈高科技设备。主角每次渡劫，星际保险公司都要哭晕在厕所。最终反派不是人，而是天道本身——因为功德被主角薅羊毛薅到系统崩溃。',
    },
    {
      id: 'fallback_08', name: '吐槽系无限流', emoji: '🎤',
      description: '绑定吐槽系统后，我在恐怖游戏里疯狂 Diss 各路 BOSS',
      targetPresetId: 'naodong_无限流',
      world_description: '【世界观：吐槽救世界】\n主角被拉入一个高难度恐怖无限流游戏，别人的系统给神装、给技能、给外挂。\n\n主角的系统只会干一件事——实时弹幕吐槽当前场景，并且根据吐槽的毒辣程度给予积分奖励。"叮！你吐槽了血腥玛丽的脸部妆容，毒舌指数：SSS，积分+1000。"\n\n核心设定：吐槽越狠，奖励越多。当其他玩家被鬼王吓得屁滚尿流时，主角掏出麦克风开始单口相声。鬼王：你能不能尊重一下我的职业？主角：你的制服歪了，建议去裁缝店改改。最终BOSS不是被武力击败的——是被主角活活气死的。',
    },
    {
      id: 'fallback_09', name: '短视频先知', emoji: '📱',
      description: '全人类穿越异界，我靠前世刷的短视频成为唯一的先知',
      targetPresetId: 'tomato_爽文',
      world_description: '【世界观：抖音先知】\n全人类突然穿越到一个剑与魔法的高魔异世界。所有人都傻眼了——不会魔法、不懂草药、不认识怪物。\n\n主角淡定地翻开脑海中的记忆。"这条巨龙我在短视频里见过，弱点是下巴第三片鳞片，点赞量 300 万的视频教的。""这个魔药的配方，B站上有UP主手把手教学，播放量 500 万。"\n\n核心设定：前世刷过的短视频全部转化为异世界生存知识。别人在生死一线时，主角在检索记忆库里的"荒野求生 30 秒学会"。当国王问他为什么什么都知道时，主角："因为我的推荐算法，比你国家的图书馆还精准。"',
    },
    {
      id: 'fallback_10', name: '吞噬创世的史莱姆', emoji: '🟢',
      description: '开局一只史莱姆，我吞噬了创世神的碎片成为新世界的神',
      targetPresetId: 'qidian_硬核玄幻',
      world_description: '【世界观：史莱姆弑神记】\n主角穿越到异世界，变成了一只最低级的魔物——史莱姆。攻击力 1，防御力 1，移动速度 0.5。\n\n但他发现自己的吞噬技能没有上限。吞了一块铁矿石→身体变成钢铁。吞了一把断剑→体内长出剑刃。吞了一只濒死的火龙→获得了龙息术。\n\n核心设定：吞噬即进化，没有不能吞的东西。当他吞噬了远古遗迹中的一枚神力碎片后，整个世界的神明都震惊了——一个史莱姆，竟然触碰了神的领域。诸神联军围剿一只史莱姆，这是这个纪元最荒谬也是最真实的战争。史莱姆：嗝～又吞了一个神，味道不错。',
    },
  ]

  const [ideasList, setIdeasList] = useState<IdeaItem[]>([])
  const [ideasLoading, setIdeasLoading] = useState(true)

  const getAvailableIdeas = (): IdeaItem[] => {
    if (ideasList.length > 0) return ideasList
    return FALLBACK_IDEAS
  }

  const fisherYatesShuffle = (arr: IdeaItem[]): IdeaItem[] => {
    const shuffled = [...arr]
    for (let i = shuffled.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1))
      ;[shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]]
    }
    return shuffled
  }

  useEffect(() => {
    let cancelled = false
    const initQueue = (ideas: IdeaItem[]) => {
      if (cancelled) return
      setIdeasList(ideas)
      setShuffleQueue(fisherYatesShuffle(ideas))
      shuffleIndexRef.current = 0
      setIdeasLoading(false)
    }
    fetchIdeas()
      .then((res) => {
        if (cancelled) return
        if (res.ideas && res.ideas.length > 0) initQueue(res.ideas)
        else initQueue(FALLBACK_IDEAS)
      })
      .catch(() => initQueue(FALLBACK_IDEAS))
    return () => { cancelled = true }
  }, [])

  const MAX_LOCAL_REFRESH = 5
  const [rolling, setRolling] = useState(false)
  const [rollingApi, setRollingApi] = useState(false)
  const [rolledIdea, setRolledIdea] = useState<IdeaItem | null>(null)
  const [rollTriggered, setRollTriggered] = useState(0)
  const [localRefreshCount, setLocalRefreshCount] = useState(0)
  const [aiTakeover, setAiTakeover] = useState(false)
  const [aiPreferredStyle, setAiPreferredStyle] = useState<
    'random' | 'tomato_爽文' | 'qidian_硬核玄幻' | 'naodong_无限流' |
    'fanqie_都市逆袭' | 'fanqie_历史争霸' | 'qidian_凡人修仙' |
    'game_第四天灾' | 'survival_生存经营' | 'lightnovel_二次元'
  >('random')
  const abortRef = useRef<AbortController | null>(null)

  const [shuffleQueue, setShuffleQueue] = useState<IdeaItem[]>(() => [])
  const shuffleIndexRef = useRef(0)
  const consumedRef = useRef(false)

  // ── 分组折叠状态 ──
  const [expandedGroup, setExpandedGroup] = useState<string | null>('番茄系')

  // ── 番茄风向标状态 ──
  const [marketExpanded, setMarketExpanded] = useState(false)
  const [marketLoading, setMarketLoading] = useState(false)
  const [marketRefreshing, setMarketRefreshing] = useState(false)
  const [marketGenerating, setMarketGenerating] = useState(false)
  const [marketData, setMarketData] = useState<{
    date: string
    fetched_at: string
    categories: Array<{ name: string; books: Array<{ title: string; reads: string; intro: string }> }>
  } | null>(null)
  const [selectedKeywords, setSelectedKeywords] = useState<string[]>([])
  const [selectedCategory, setSelectedCategory] = useState('')
  const [autoRecommended, setAutoRecommended] = useState(false) // 是否是自动推荐的

  // 分类 → 推荐模板映射
  const CATEGORY_TEMPLATE_MAP: Record<string, string> = {
    '都市修真': 'fanqie_都市逆袭', '都市日常': 'fanqie_都市逆袭',
    '都市高武': 'fanqie_都市逆袭', '都市种田': 'fanqie_都市逆袭',
    '都市脑洞': 'fanqie_都市逆袭',
    '战神赘婿': 'tomato_爽文', '男频衍生': 'tomato_爽文',
    '传统玄幻': 'qidian_硬核玄幻', '西方奇幻': 'qidian_硬核玄幻',
    '玄幻脑洞': 'qidian_硬核玄幻',
    '东方仙侠': 'qidian_凡人修仙',
    '历史古代': 'fanqie_历史争霸', '历史脑洞': 'fanqie_历史争霸',
    '抗战谍战': 'fanqie_历史争霸',
    '悬疑脑洞': 'naodong_无限流', '悬疑灵异': 'naodong_无限流',
    '科幻末世': 'survival_生存经营',
    '游戏体育': 'game_第四天灾', '动漫衍生': 'game_第四天灾',
  }

  // 关键词 → 推荐模板映射
  const KEYWORD_TEMPLATE_MAP: Record<string, string> = {
    '重生': 'tomato_爽文', '系统': 'tomato_爽文', '签到': 'tomato_爽文',
    '赘婿': 'tomato_爽文', '兵王': 'tomato_爽文', '神医': 'tomato_爽文',
    '战神': 'tomato_爽文', '逆袭': 'fanqie_都市逆袭', '打脸': 'tomato_爽文',
    '龙王': 'tomato_爽文',
    '修仙': 'qidian_凡人修仙', '修真': 'qidian_凡人修仙',
    '渡劫': 'qidian_凡人修仙', '飞升': 'qidian_凡人修仙',
    '玄幻': 'qidian_硬核玄幻', '斗气': 'qidian_硬核玄幻',
    '武魂': 'qidian_硬核玄幻', '血脉': 'qidian_硬核玄幻',
    '都市': 'fanqie_都市逆袭',
    '末世': 'survival_生存经营', '废土': 'survival_生存经营',
    '丧尸': 'survival_生存经营', '异能': 'survival_生存经营',
    '历史': 'fanqie_历史争霸', '架空': 'fanqie_历史争霸',
    '三国': 'fanqie_历史争霸', '争霸': 'fanqie_历史争霸',
    '灵异': 'naodong_无限流', '诡异': 'naodong_无限流',
    '科幻': 'survival_生存经营', '星际': 'survival_生存经营',
    '游戏': 'game_第四天灾', '网游': 'game_第四天灾', '电竞': 'game_第四天灾',
    '军旅': 'fanqie_历史争霸',
    '穿越': 'fanqie_历史争霸', '升级': 'qidian_硬核玄幻',
  }

  // 根据选中的分类和关键词计算推荐模板
  const getRecommendedTemplate = (category: string, keywords: string[]): string | null => {
    // 优先按分类推荐
    if (category && CATEGORY_TEMPLATE_MAP[category]) {
      return CATEGORY_TEMPLATE_MAP[category]
    }
    // 其次按关键词投票
    if (keywords.length > 0) {
      const votes: Record<string, number> = {}
      for (const kw of keywords) {
        const template = KEYWORD_TEMPLATE_MAP[kw]
        if (template) votes[template] = (votes[template] || 0) + 1
      }
      const sorted = Object.entries(votes).sort((a, b) => b[1] - a[1])
      if (sorted.length > 0) return sorted[0][0]
    }
    return null
  }

  // 加载本地缓存的市场数据
  const loadMarketData = useCallback(async () => {
    setMarketLoading(true)
    try {
      const res = await fetchMarketTrends()
      if (res.cached && res.data) setMarketData(res.data as typeof marketData)
    } catch { /* ignore */ }
    finally { setMarketLoading(false) }
  }, [])

  useEffect(() => { loadMarketData() }, [loadMarketData])

  // 刷新市场数据
  const handleMarketRefresh = async () => {
    setMarketRefreshing(true)
    try {
      const res = await refreshMarketTrends()
      if (res.data) setMarketData(res.data as typeof marketData)
    } catch { /* ignore */ }
    finally { setMarketRefreshing(false) }
  }

  // 切换关键词选择
  const toggleKeyword = (kw: string) => {
    setSelectedKeywords(prev => {
      const next = prev.includes(kw) ? prev.filter(k => k !== kw) : [...prev, kw]
      // 自动推荐模板
      const recommended = getRecommendedTemplate(selectedCategory, next)
      if (recommended) {
        setSelectedPresetId(recommended)
        setAutoRecommended(true)
      }
      return next
    })
  }

  // 提取高频关键词
  const getMarketKeywords = (): Array<{ name: string; count: number }> => {
    if (!marketData) return []
    const allText = marketData.categories
      .flatMap(cat => cat.books.map(b => `${b.title} ${b.intro}`))
      .join(' ')
    const keywords = [
      '重生', '系统', '穿越', '无敌', '升级', '签到', '赘婿', '兵王', '神医', '战神',
      '修仙', '修真', '玄幻', '都市', '逆袭', '末世', '异能', '历史', '灵异', '科幻',
      '游戏', '电竞', '军旅',
    ]
    return keywords
      .map(kw => ({ name: kw, count: (allText.match(new RegExp(kw, 'g')) || []).length }))
      .filter(k => k.count > 0)
      .sort((a, b) => b.count - a.count)
      .slice(0, 12)
  }

  // 根据趋势生成创意
  const handleGenerateFromTrend = async () => {
    if (!selectedPresetId) return
    setMarketGenerating(true)
    try {
      const res = await generateMarketTrendIdea(selectedPresetId, selectedKeywords)
      if (res.idea) {
        applyIdea({
          id: `market_${Date.now()}`,
          name: res.idea.name,
          emoji: res.idea.emoji,
          description: res.idea.description,
          targetPresetId: res.idea.targetPresetId,
          world_description: res.idea.world_description,
        })
      }
    } catch { /* ignore */ }
    finally { setMarketGenerating(false) }
  }

  const handleConfirm = () => {
    if (rolledIdea && !consumedRef.current) {
      consumedRef.current = true
      useGenerationStore.getState().setSourceInspirationId(rolledIdea.id)
      consumeIdea(rolledIdea.id, rolledIdea.targetPresetId).catch(() => {})
    }
    onConfirm()
  }

  const confirmed = useMemo(() => {
    if (style === null) return false
    if (style.style_prompt !== '') return true
    if (activeSource === 'genre' && selectedGenre && selectedGenre !== '通用') return true
    if (activeSource === 'genre' && selectedGenre === '通用' && customStyleInput.trim().length > 0) return true
    return false
  }, [style, activeSource, selectedGenre, customStyleInput])

  const buildStyleProfile = (overrides: Partial<StyleProfile>): StyleProfile => ({
    ...createEmptyProfile(),
    ...overrides,
  })

  const handleSelectPreset = (preset: (typeof PRESET_CARDS)[number]) => {
    setActiveSource('preset')
    setSelectedPresetId(preset.id)
    setSelectedGenre('')
    setRawText('')
    setIsCustomOpen(false)
    setError('')
    setStyle(buildStyleProfile({ genre: preset.name, style_prompt: preset.style_prompt }))
  }

  const handleGenreChange = (value: string) => {
    setActiveSource('genre')
    setSelectedGenre(value)
    setSelectedPresetId(null)
    setRawText('')
    setIsCustomOpen(false)
    setError('')
    setCustomStyleInput('')
    setRefText('')
    setExtracting(false)
    setStyle(buildStyleProfile({ genre: value }))
  }

  const applyIdea = (idea: IdeaItem) => {
    consumedRef.current = false
    setRolledIdea(idea)
    setWorldDescription(idea.world_description)
    const targetPreset = PRESET_CARDS.find((p) => p.id === idea.targetPresetId)
    if (targetPreset) {
      setActiveSource('preset')
      setSelectedPresetId(targetPreset.id)
      setSelectedGenre('')
      setRawText('')
      setIsCustomOpen(false)
      setError('')
      setStyle(
        buildStyleProfile({
          genre: targetPreset.name,
          style_prompt:
            `【🎲 随机脑洞·${idea.name}】\n${idea.world_description}\n\n` +
            `---\n自动匹配风格模板：${targetPreset.name}\n\n${targetPreset.style_prompt}`,
        }),
      )
    }
  }

  const buildPresetContext = (): string => {
    return PRESET_CARDS.map(
      (p) => `【${p.emoji}】${p.name}（${p.description}）\n风格模板索引标识：${p.id}`,
    ).join('\n\n')
  }

  /** 从列表中随机取一个 */
  const pickRandom = (ideas: IdeaItem[]): IdeaItem => {
    return ideas[Math.floor(Math.random() * ideas.length)]
  }

  /** 调 LLM 生成脑洞并应用 */
  const generateAndApply = async (
    availableIdeas: IdeaItem[],
    preferredStyle?: string,
  ) => {
    setRolledIdea(null)
    setSelectedPresetId(null)
    setActiveSource(null)
    setStyle(buildStyleProfile({ genre: '', style_prompt: '' }))
    setRollingApi(true)
    const controller = new AbortController()
    abortRef.current = controller
    try {
      const res = await generateRandomIdeaFull(buildPresetContext(), preferredStyle)
      if (controller.signal.aborted) return
      applyIdea({
        id: res.idea.id, name: res.idea.name, emoji: res.idea.emoji,
        description: res.idea.description, targetPresetId: res.idea.targetPresetId,
        world_description: res.idea.world_description,
      })
    } catch {
      if (controller.signal.aborted) return
      if (availableIdeas.length > 0) applyIdea(pickRandom(availableIdeas))
    } finally { setRollingApi(false); setRolling(false); abortRef.current = null }
  }

  const handleRandomRoll = async () => {
    if (abortRef.current) abortRef.current.abort()
    setRolling(true)
    setRollTriggered((n) => n + 1)
    setError('')
    const availableIdeas = getAvailableIdeas()

    // ── 指定风格模式：每次都调 LLM 生成新脑洞 ──
    if (aiPreferredStyle !== 'random') {
      setLocalRefreshCount((c) => c + 1)
      await generateAndApply(availableIdeas, aiPreferredStyle)
      return
    }

    // ── 随机模式：原逻辑（本地轮换 → AI 接管）──
    if (aiTakeover) {
      setLocalRefreshCount((c) => c + 1)
      await generateAndApply(availableIdeas)
      return
    }

    const nextCount = localRefreshCount + 1
    setLocalRefreshCount(nextCount)
    if (nextCount <= MAX_LOCAL_REFRESH && availableIdeas.length > 0) {
      const idx = shuffleIndexRef.current
      if (idx < shuffleQueue.length) {
        applyIdea(shuffleQueue[idx])
        shuffleIndexRef.current = idx + 1
      } else {
        const reshuffled = fisherYatesShuffle(availableIdeas)
        setShuffleQueue(reshuffled)
        shuffleIndexRef.current = 1
        applyIdea(reshuffled[0])
      }
      setRolling(false)
    } else {
      setAiTakeover(true)
      await generateAndApply(availableIdeas)
    }
  }

  const handleAnalyze = async () => {
    if (!rawText.trim() || rawText.trim().length < 50) { setError('请粘贴至少 50 字的爆款参考文段'); return }
    setError(''); setAnalyzing(true)
    try {
      const genre = selectedGenre || '通用'
      const result: StyleProfile = await analyzeStyle(genre, rawText.trim())
      setStyle(result); setActiveSource('custom'); setSelectedPresetId(null)
    } catch (e: unknown) { setError(e instanceof Error ? e.message : '分析失败') }
    finally { setAnalyzing(false) }
  }

  const handleExtractStyle = async () => {
    if (!refText.trim() || refText.trim().length < 50) { setError('请粘贴至少 50 字的参考文段'); return }
    setError(''); setAnalyzing(true)
    try {
      const result: StyleProfile = await analyzeStyle('通用', refText.trim())
      const extracted = result.analysis.writing_style
        ? `【AI 提取风格】\n文风：${result.analysis.writing_style}\n${result.analysis.pacing ? `节奏：${result.analysis.pacing}\n` : ''}${result.analysis.characteristics ? `行文特点：${result.analysis.characteristics}` : ''}`
        : result.style_prompt
      setCustomStyleInput(extracted)
      if (style) {
        setStyle({
          ...style, custom_style_input: extracted, style_prompt: extracted,
          analysis: result.analysis, reference_text: refText.trim(),
        })
      }
    } catch (e: unknown) { setError(e instanceof Error ? e.message : '风格提取失败') }
    finally { setAnalyzing(false) }
  }

  /* ── 渲染 ─────────────────────────────── */
  return (
    <div
      className="max-w-3xl mx-auto space-y-8"
      onClickCapture={(e) => readOnlyCaptureHandler(readOnly, e)}
    >
      <ReadOnlyBanner />
      <ToastContainer />

      {/* ================================================================
          📊 番茄风向标 — 根据热门趋势生成题材
          ================================================================ */}
      <div className={`${cardCls} bg-gradient-to-r from-orange-500/[0.04] via-red-500/[0.03] to-amber-500/[0.04] border-dashed border-orange-500/20`}>
        <div className="p-5">
          <button
            onClick={() => setMarketExpanded(!marketExpanded)}
            className="w-full flex items-center justify-between"
          >
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-orange-500/10 flex items-center justify-center text-2xl">
                📊
              </div>
              <div className="text-left">
                <h3 className="text-base font-bold text-[#1D1D1F] dark:text-white">番茄风向标</h3>
                <p className="text-xs text-[#86868B] dark:text-[#98989D]">
                  根据当前番茄男频阅读榜热门趋势，AI 生成爆款题材
                  {marketData && <span className="ml-2 text-orange-500/60">数据: {marketData.date}</span>}
                </p>
              </div>
            </div>
            <ChevronDown className={`w-5 h-5 text-orange-500 transition-transform ${marketExpanded ? 'rotate-180' : ''}`} />
          </button>

          {marketExpanded && (
            <div className="mt-4 space-y-4">
              {/* 刷新按钮 */}
              <div className="flex items-center justify-between">
                <span className="text-xs text-[#86868B] dark:text-[#98989D]">
                  {marketData ? `上次更新: ${new Date(marketData.fetched_at).toLocaleString('zh-CN')}` : '暂无数据'}
                </span>
                <button
                  onClick={handleMarketRefresh}
                  disabled={marketRefreshing || readOnly}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium
                    bg-orange-500/20 text-orange-700 dark:text-orange-300
                    hover:bg-orange-500/30 disabled:opacity-50 transition-colors"
                >
                  <RefreshCw className={`w-3 h-3 ${marketRefreshing ? 'animate-spin' : ''}`} />
                  {marketRefreshing ? '抓取中...' : marketData ? '更新数据' : '抓取数据'}
                </button>
              </div>

              {!marketData && !marketLoading && (
                <div className="text-xs text-[#86868B] dark:text-[#98989D] py-4 text-center">
                  点击"抓取数据"获取当前番茄男频阅读榜数据
                </div>
              )}

              {marketLoading && (
                <div className="text-xs text-[#86868B] dark:text-[#98989D] py-4 text-center">加载中...</div>
              )}

              {marketData && (
                <>
                  {/* 热门分类 */}
                  <div>
                    <div className="text-xs font-medium text-[#1D1D1F] dark:text-white mb-2">
                      热门分类
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {marketData.categories.map(cat => (
                        <button
                          key={cat.name}
                          onClick={() => {
                            const newCat = cat.name === selectedCategory ? '' : cat.name
                            setSelectedCategory(newCat)
                            // 自动推荐模板
                            const recommended = getRecommendedTemplate(newCat, selectedKeywords)
                            if (recommended) {
                              setSelectedPresetId(recommended)
                              setAutoRecommended(true)
                            }
                          }}
                          disabled={readOnly}
                          className={`px-2.5 py-1 rounded-full text-xs transition-all
                            ${selectedCategory === cat.name
                              ? 'bg-orange-500 text-white'
                              : 'bg-orange-500/10 text-orange-700 dark:text-orange-300 hover:bg-orange-500/20'
                            }`}
                        >
                          {cat.name}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* 选择题材标签 */}
                  <div>
                    <div className="text-xs font-medium text-[#1D1D1F] dark:text-white mb-2">
                      <TrendingUp className="w-3.5 h-3.5 inline mr-1 text-orange-500" />
                      热门题材标签（可多选）
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {getMarketKeywords().map(kw => (
                        <button
                          key={kw.name}
                          onClick={() => toggleKeyword(kw.name)}
                          disabled={readOnly}
                          className={`px-2.5 py-1 rounded-full text-xs transition-all
                            ${selectedKeywords.includes(kw.name)
                              ? 'bg-orange-500 text-white'
                              : 'bg-orange-500/10 text-orange-700 dark:text-orange-300 hover:bg-orange-500/20'
                            }`}
                        >
                          {kw.name}({kw.count})
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* 选择风格模板 */}
                  <div>
                    <div className="text-xs font-medium text-[#1D1D1F] dark:text-white mb-2">
                      选择风格模板
                      {autoRecommended && selectedPresetId && (
                        <span className="ml-2 text-orange-500/60 font-normal">
                          （已根据你的选择自动推荐）
                        </span>
                      )}
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {PRESET_CARDS.map(preset => (
                        <button
                          key={preset.id}
                          onClick={() => {
                            setSelectedPresetId(preset.id)
                            setAutoRecommended(false) // 手动选择，取消自动推荐标记
                          }}
                          disabled={readOnly}
                          className={`relative px-3 py-1.5 rounded-lg text-xs font-medium transition-all
                            ${selectedPresetId === preset.id
                              ? 'bg-orange-500 text-white shadow-sm'
                              : 'bg-orange-500/10 text-orange-700 dark:text-orange-300 hover:bg-orange-500/20'
                            }`}
                        >
                          {preset.emoji} {preset.name}
                          {selectedPresetId === preset.id && autoRecommended && (
                            <span className="absolute -top-1.5 -right-1.5 px-1 py-0.5 text-[10px] bg-orange-500 text-white rounded-full">
                              推荐
                            </span>
                          )}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Top 5 书目预览 */}
                  {marketData.categories.length > 0 && (() => {
                    const cat = marketData.categories.find(c => c.name === selectedCategory) || marketData.categories[0]
                    return (
                      <div className="bg-orange-500/5 rounded-lg p-3">
                        <div className="text-xs font-medium text-orange-700 dark:text-orange-300 mb-2">
                          {cat.name} Top 5
                        </div>
                        <div className="space-y-1">
                          {cat.books.slice(0, 5).map((book, i) => (
                            <div key={i} className="text-xs text-[#86868B] dark:text-[#98989D] truncate">
                              {i + 1}. 《{book.title}》— {book.reads}
                            </div>
                          ))}
                        </div>
                      </div>
                    )
                  })()}

                  {/* 生成按钮 */}
                  <button
                    onClick={handleGenerateFromTrend}
                    disabled={!selectedPresetId || marketGenerating || readOnly}
                    className={`w-full flex items-center justify-center gap-2 px-5 py-3 rounded-xl font-bold text-sm
                      transition-all duration-300 select-none
                      ${!selectedPresetId
                        ? 'bg-gray-200 dark:bg-gray-700 text-gray-400 cursor-not-allowed'
                        : marketGenerating
                          ? 'bg-orange-500/50 text-white cursor-not-allowed'
                          : 'bg-orange-500 text-white hover:bg-orange-600 shadow-sm active:scale-95'
                      }`}
                  >
                    {marketGenerating ? (
                      <>
                        <RefreshCw className="w-4 h-4 animate-spin" />
                        AI 构思中...
                      </>
                    ) : (
                      <>
                        <TrendingUp className="w-4 h-4" />
                        根据趋势生成脑洞
                        {selectedPresetId && ` (${PRESET_CARDS.find(p => p.id === selectedPresetId)?.name}${selectedKeywords.length > 0 ? '+' + selectedKeywords.join('+') : ''})`}
                      </>
                    )}
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      </div>

      {/* ================================================================
          🎲 随机脑洞灵感模块
          ================================================================ */}
      <div className={`${cardCls} bg-gradient-to-r from-[#AF52DE]/[0.04] via-[#FF2D55]/[0.03] to-[#FF9500]/[0.04] border-dashed border-[#AF52DE]/20`}>
        <div className="p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-[#AF52DE]/10 flex items-center justify-center text-2xl">
                💡
              </div>
              <div>
                <h3 className="text-base font-bold text-[#1D1D1F] dark:text-white">没灵感？让骰子帮你决定！</h3>
                <p className="text-xs text-[#86868B] dark:text-[#98989D]">
                  一键随机生成脑洞大开的世界观创意，自动匹配爆款模板
                </p>
              </div>
            </div>
            <button
              type="button"
              disabled={rolling || analyzing || readOnly || ideasLoading}
              onClick={handleRandomRoll}
              className={`
                group relative flex items-center gap-2 px-5 py-2.5 rounded-xl font-bold text-sm
                transition-all duration-300 select-none
                ${rolling
                  ? 'bg-[#007AFF] dark:bg-[#0A84FF]/50 text-white cursor-not-allowed'
                  : 'bg-[#007AFF] dark:bg-[#0A84FF] text-white hover:bg-[#0066D6] dark:hover:bg-[#0070E0] shadow-sm active:scale-95'
                }
              `}
            >
              <span
                key={rollTriggered}
                className={`inline-block text-lg ${rollingApi ? 'animate-spinLoading' : rolling ? 'animate-diceRoll' : ''}`}
              >
                🎲
              </span>
              <span className="text-sm font-medium">
                {ideasLoading ? '加载脑洞库…'
                  : rollingApi ? 'AI 构思中…'
                  : rolling ? '骰子滚动中…'
                  : aiPreferredStyle !== 'random' ? `🎯 ${PRESET_CARDS.find(p => p.id === aiPreferredStyle)?.emoji ?? ''} ${PRESET_CARDS.find(p => p.id === aiPreferredStyle)?.name ?? ''} (${localRefreshCount})`
                  : aiTakeover ? `🤖 AI 脑洞 (${localRefreshCount - MAX_LOCAL_REFRESH})`
                  : `随机脑洞 (${localRefreshCount}/${MAX_LOCAL_REFRESH})`}
              </span>
            </button>
          </div>

          {/* 指定风格选择器 — 始终可见 */}
          <div className="mt-3 flex flex-wrap items-center gap-2 px-1">
            <span className="text-xs text-[#86868B] dark:text-[#98989D] font-medium">指定风格：</span>
            {([
              { id: 'random' as const, emoji: '🎲', label: '随机' },
              { id: 'tomato_爽文' as const, emoji: '🍅', label: '番茄爽文' },
              { id: 'fanqie_都市逆袭' as const, emoji: '🏙️', label: '都市逆袭' },
              { id: 'fanqie_历史争霸' as const, emoji: '⚔️', label: '历史争霸' },
              { id: 'qidian_硬核玄幻' as const, emoji: '⚔️', label: '硬核玄幻' },
              { id: 'qidian_凡人修仙' as const, emoji: '🧘', label: '凡人修仙' },
              { id: 'naodong_无限流' as const, emoji: '🌀', label: '无限流' },
              { id: 'game_第四天灾' as const, emoji: '🎮', label: '第四天灾' },
              { id: 'survival_生存经营' as const, emoji: '🏠', label: '生存经营' },
              { id: 'lightnovel_二次元' as const, emoji: '🌸', label: '二次元' },
            ]).map((chip) => (
              <button
                key={chip.id}
                type="button"
                onClick={() => setAiPreferredStyle(chip.id)}
                className={`
                  px-3 py-1 rounded-full text-xs font-medium transition-all duration-200
                  ${aiPreferredStyle === chip.id
                    ? 'bg-[#5856D6] text-white shadow-sm'
                    : 'bg-black/[0.04] dark:bg-white/[0.08] text-[#86868B] dark:text-[#98989D] hover:bg-black/[0.08] dark:hover:bg-white/[0.12]'
                  }
                `}
              >
                {chip.emoji} {chip.label}
              </button>
            ))}
          </div>

          {aiTakeover && !rolling && !rollingApi && aiPreferredStyle === 'random' && (
            <div className="mt-2 px-4 py-2 bg-[#5856D6] text-white text-xs rounded-xl animate-fadeIn flex items-center gap-2">
              <span>🤖</span>
              <span className="font-medium">AI 接管模式</span>
              <span className="text-white/70">· 已刷新 {localRefreshCount - MAX_LOCAL_REFRESH} 次</span>
              <span className="text-white/50 ml-auto">刷新页面可重置</span>
            </div>
          )}

          {rolledIdea && (
            <div className="mt-4 p-4 bg-white dark:bg-[#2C2C2E] rounded-2xl border border-black/[0.12] dark:border-white/[0.08] shadow-[0_1px_3px_rgba(0,0,0,0.08),0_4px_12px_rgba(0,0,0,0.06)] animate-fadeIn">
              <div className="flex items-start gap-3">
                <span className="text-2xl mt-0.5">{rolledIdea.emoji}</span>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h4 className="font-bold text-[#1D1D1F] dark:text-white text-sm">{rolledIdea.name}</h4>
                    <span className="text-xs bg-[#AF52DE]/10 text-[#AF52DE] font-medium px-2 py-0.5 rounded-full">
                      🎯 已匹配 {PRESET_CARDS.find((p) => p.id === rolledIdea.targetPresetId)?.name}
                    </span>
                  </div>
                  <p className="text-sm text-[#86868B] dark:text-[#98989D] mt-1">{rolledIdea.description}</p>
                  <div className="mt-2 p-3 bg-black/[0.02] rounded-xl border border-black/[0.12]">
                    <p className="text-xs text-[#86868B] dark:text-[#98989D] font-medium mb-1">📖 创意预览：</p>
                    <p className="text-xs text-[#1D1D1F] dark:text-white/70 font-mono whitespace-pre-wrap leading-relaxed">
                      {rolledIdea.world_description}
                    </p>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* ================================================================
          🔥 爆款一键预设
          ================================================================ */}
      <section>
        <div className="flex items-center gap-2 mb-1">
          <span className="text-xl">🔥</span>
          <h3 className="text-lg font-bold text-[#1D1D1F] dark:text-white">爆款一键预设</h3>
          <span className="text-xs bg-[#FF3B30]/10 text-[#FF3B30] font-medium px-2 py-0.5 rounded-full">推荐</span>
          {rolledIdea && selectedPresetId && (
            <span className="text-xs bg-[#AF52DE]/10 text-[#AF52DE] font-medium px-2 py-0.5 rounded-full animate-fadeIn">
              🎲 已随机匹配
            </span>
          )}
        </div>
        <p className="text-sm text-[#86868B] dark:text-[#98989D] mb-4">
          选择热门爆款风格模板，AI 将自动注入对应写作铁律
        </p>

        {/* 分组折叠 */}
        <div className="space-y-3">
          {PRESET_GROUPS.map((group) => {
            const groupPresets = PRESET_CARDS.filter(p => group.ids.includes(p.id))
            const hasSelected = groupPresets.some(p => p.id === selectedPresetId)
            const isExpanded = hasSelected || expandedGroup === group.name
            return (
              <div key={group.name} className="rounded-xl border border-black/[0.08] dark:border-white/[0.06] overflow-hidden">
                <button
                  type="button"
                  onClick={() => setExpandedGroup(isExpanded && !hasSelected ? null : group.name)}
                  className="w-full flex items-center justify-between px-4 py-3 bg-black/[0.02] dark:bg-white/[0.02] hover:bg-black/[0.04] dark:hover:bg-white/[0.04] transition-colors"
                >
                  <span className="text-sm font-medium text-[#1D1D1F] dark:text-white">
                    {group.emoji} {group.name}
                    {hasSelected && <span className="ml-2 text-xs text-[#007AFF]">（已选）</span>}
                  </span>
                  <ChevronDown className={`w-4 h-4 text-[#86868B] transition-transform ${isExpanded ? 'rotate-180' : ''}`} />
                </button>
                {isExpanded && (
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 p-3">
                    {groupPresets.map((preset) => {
                      const isActive = selectedPresetId === preset.id
                      return (
                        <button
                          key={preset.id}
                          type="button"
                          disabled={readOnly}
                          onClick={() => handleSelectPreset(preset)}
                          className={`
                            relative flex flex-col items-start p-4 rounded-xl border text-left
                            transition-all duration-200 cursor-pointer
                            ${isActive
                              ? `border-transparent bg-gradient-to-br ${preset.gradient} text-white shadow-md`
                              : 'border-black/[0.08] dark:border-white/[0.06] bg-white dark:bg-[#2C2C2E] hover:shadow-md text-[#1D1D1F] dark:text-white'
                            }
                          `}
                        >
                          {isActive && (
                            <span className="absolute top-2 right-2 w-5 h-5 rounded-full bg-white/90 dark:bg-[#2C2C2E]/90 flex items-center justify-center">
                              <Check className="w-3 h-3 text-gray-800 dark:text-white" />
                            </span>
                          )}
                          <span className="text-2xl mb-2">{preset.emoji}</span>
                          <h4 className={`font-bold text-sm mb-1 ${isActive ? 'text-white' : ''}`}>{preset.name}</h4>
                          <p className={`text-xs ${isActive ? 'text-white/80' : 'text-[#86868B] dark:text-[#98989D]'}`}>
                            {preset.description}
                          </p>
                        </button>
                      )
                    })}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </section>

      {/* ================================================================
          📚 常规小说流派
          ================================================================ */}
      <section>
        <div className="flex items-center gap-2 mb-1">
          <span className="text-xl">📚</span>
          <h3 className="text-lg font-bold text-[#1D1D1F] dark:text-white">常规小说流派</h3>
        </div>
        <p className="text-sm text-[#86868B] dark:text-[#98989D] mb-3">
          若预设不满足需求，可在此选择传统小说类型
        </p>

        <Select
          className={activeSource === 'genre' && selectedGenre ? 'border-[#007AFF] bg-[#007AFF] dark:bg-[#0A84FF]/[0.03]' : ''}
          value={selectedGenre}
          onChange={(e) => handleGenreChange(e.target.value)}
          disabled={analyzing || readOnly}
        >
          <option value="">— 请选择小说类型（与预设互斥）—</option>
          {GENRE_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>{opt.label}</option>
          ))}
        </Select>

        {activeSource === 'genre' && selectedGenre && selectedGenre !== '通用' && (
          <div className="mt-4 animate-fadeIn space-y-2">
            <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white">
              ✏️ 自定义风格微调 <span className="text-[#86868B] dark:text-[#98989D] font-normal">（可选）</span>
            </label>
            <p className="text-xs text-[#86868B] dark:text-[#98989D]">在「{selectedGenre}」流派基础上，补充你想要的特定风格说明</p>
            <Textarea
              className="w-full text-sm leading-relaxed resize-y"
              rows={3}
              placeholder="例：对话要犀利毒舌，打斗场面要简短有力，多用排比句增强气势…"
              value={customStyleInput}
              onChange={(e) => {
                const val = e.target.value
                setCustomStyleInput(val)
                if (style) setStyle({ ...style, custom_style_input: val })
              }}
            />
          </div>
        )}

        {activeSource === 'genre' && selectedGenre && selectedGenre === '通用' && (
          <div className="mt-4 animate-fadeIn space-y-5">
            <div>
              <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white mb-1">
                🎯 核心风格设定 <span className="text-[#FF3B30] font-bold">（优先级 1 · 必填）</span>
              </label>
              <p className="text-xs text-[#86868B] dark:text-[#98989D] mb-2">
                请直接输入你想要的文风、节奏、叙事特点等核心指令。这是整个小说的风格底座。
              </p>
              <Textarea
                className="w-full text-sm leading-relaxed resize-y"
                rows={4}
                placeholder="例：文风采用第一人称心理描写为主，大量使用短句和破碎句式表现主角焦虑感…"
                value={customStyleInput}
                onChange={(e) => {
                  const val = e.target.value
                  setCustomStyleInput(val)
                  if (style) setStyle({ ...style, custom_style_input: val, style_prompt: val || style.style_prompt })
                }}
              />
            </div>

            {error && (
              <div className="flex items-center gap-2 text-red-500 text-sm bg-red-50 border border-red-100 rounded-lg px-3 py-2">
                {error}
              </div>
            )}

            <div className="border border-black/[0.06] rounded-2xl overflow-hidden bg-white dark:bg-[#2C2C2E]">
              <button
                type="button"
                onClick={() => setExtracting(!extracting)}
                className="w-full flex items-center justify-between p-3 bg-black/[0.02] hover:bg-black/[0.04] transition-colors"
              >
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium text-[#1D1D1F] dark:text-white">📄 参考文段分析</span>
                  <span className="text-xs text-[#86868B] dark:text-[#98989D] font-normal">（优先级 2 — 选填，AI 自动提取风格）</span>
                </div>
                <ChevronDown className={`w-4 h-4 text-[#86868B] dark:text-[#98989D] transition-transform duration-200 ${extracting ? 'rotate-180' : ''}`} />
              </button>
              {extracting && (
                <div className="p-3 border-t border-black/[0.06] animate-fadeIn space-y-3">
                  <Textarea
                    className="w-full font-mono text-sm leading-relaxed resize-y"
                    rows={5}
                    placeholder="粘贴你喜欢的参考文段（200~500 字），AI 将自动分析其风格特征…"
                    value={refText}
                    onChange={(e) => { setRefText(e.target.value); if (style) setStyle({ ...style, reference_text: e.target.value }) }}
                  />
                  <div className="flex items-center justify-between">
                    <p className="text-xs text-[#86868B] dark:text-[#98989D]">
                      当前字数：{refText.length}
                      {refText.length > 0 && refText.length < 50 && <span className="text-[#FF9500] ml-1">（建议至少 50 字）</span>}
                    </p>
                    <button
                      type="button"
                      disabled={analyzing || refText.trim().length < 50}
                      onClick={handleExtractStyle}
                      className="inline-flex items-center gap-1.5 bg-[#007AFF] dark:bg-[#0A84FF] hover:bg-[#0066D6] dark:hover:bg-[#0070E0] text-white px-4 py-1.5 rounded-xl text-sm font-medium shadow-sm disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                    >
                      {analyzing ? <Loading mini text="AI 分析中…" /> : <><Wand2 className="w-3.5 h-3.5" /> AI 分析提取风格</>}
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </section>

      {/* ================================================================
          ⚙️ 高级自定义（折叠面板）
          ================================================================ */}
      <section>
        <button
          type="button"
          onClick={() => {
            if (!isCustomOpen && activeSource !== 'custom') setSelectedPresetId(null)
            setIsCustomOpen(!isCustomOpen)
          }}
          className={`
            w-full flex items-center justify-between p-4 rounded-2xl border transition-all bg-white dark:bg-[#2C2C2E]
            ${isCustomOpen ? 'border-black/[0.12] bg-black/[0.02]' : 'border-black/[0.12] hover:border-black/[0.12] shadow-[0_1px_3px_rgba(0,0,0,0.08),0_4px_12px_rgba(0,0,0,0.06)]'}
          `}
        >
          <div className="flex items-center gap-2">
            <span className="text-lg">⚙️</span>
            <span className="font-medium text-[#1D1D1F] dark:text-white">高级自定义</span>
            <span className="text-xs text-[#86868B] dark:text-[#98989D] font-normal">粘贴参考文段，AI 自动分析风格</span>
          </div>
          <ChevronDown className={`w-5 h-5 text-[#86868B] dark:text-[#98989D] transition-transform duration-200 ${isCustomOpen ? 'rotate-180' : ''}`} />
        </button>

        {isCustomOpen && (
          <div className="mt-3 pl-2 animate-fadeIn">
            <div className="mb-3">
              <Textarea
                className="w-full font-mono text-sm leading-relaxed resize-y"
                rows={6}
                placeholder="粘贴你喜欢的爆款小说片段（建议 200~500 字）…"
                value={rawText}
                onChange={(e) => { setRawText(e.target.value); if (activeSource === 'custom') setActiveSource(null) }}
                disabled={analyzing}
              />
              <div className="flex items-center justify-between mt-1.5">
                <p className="text-xs text-[#86868B] dark:text-[#98989D]">
                  当前字数：{rawText.length}
                  {rawText.length > 0 && rawText.length < 50 && <span className="text-[#FF9500] ml-1">（建议至少 50 字）</span>}
                </p>
                <button
                  className="inline-flex items-center gap-1.5 bg-[#007AFF] dark:bg-[#0A84FF] hover:bg-[#0066D6] dark:hover:bg-[#0070E0] text-white px-4 py-1.5 rounded-xl text-sm font-medium shadow-sm disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                  disabled={analyzing || rawText.trim().length < 50}
                  onClick={handleAnalyze}
                >
                  {analyzing ? <Loading mini text="AI 分析中…" /> : <><Search className="w-3.5 h-3.5" /> 分析爆款风格</>}
                </button>
              </div>
            </div>
            {error && (
              <div className="flex items-center gap-2 text-red-500 text-sm bg-red-50 border border-red-100 rounded-lg px-3 py-2">
                {error}
              </div>
            )}
          </div>
        )}
      </section>

      {/* ================================================================
          风格分析结果预览
          ================================================================ */}
      {confirmed && (
        <div className="bg-[#34C759]/[0.06] rounded-2xl border border-[#34C759]/20 animate-fadeIn">
          <div className="p-5 space-y-3">
            <p className="text-[#34C759] font-semibold flex items-center gap-2">
              <Check className="w-5 h-5" />
              风格已设定
            </p>
            <div className="text-sm text-[#1D1D1F] dark:text-white/70 space-y-1.5">
              <p>
                <span className="font-medium text-[#1D1D1F] dark:text-white">当前风格：</span>
                <span className="ml-1 text-xs bg-[#34C759]/10 text-[#34C759] px-2 py-0.5 rounded-full font-medium">{style!.genre}</span>
              </p>
              {style!.analysis.writing_style && <p><span className="font-medium text-[#1D1D1F] dark:text-white">文风：</span>{style!.analysis.writing_style}</p>}
              {style!.analysis.pacing && <p><span className="font-medium text-[#1D1D1F] dark:text-white">节奏：</span>{style!.analysis.pacing}</p>}
              {style!.analysis.characteristics && <p><span className="font-medium text-[#1D1D1F] dark:text-white">行文特点：</span>{style!.analysis.characteristics}</p>}
              {style!.style_prompt && (
                <div className="mt-2 p-3 bg-white dark:bg-[#2C2C2E] rounded-xl border border-[#34C759]/10">
                  <p className="font-medium text-xs text-[#86868B] dark:text-[#98989D] mb-1">风格指令（将注入后续所有生成环节）：</p>
                  <p className="text-xs text-[#1D1D1F] dark:text-white/60 font-mono whitespace-pre-wrap leading-relaxed">{style!.style_prompt}</p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ================================================================
          操作按钮
          ================================================================ */}
      <div className="flex items-center justify-between pt-2">
        <div className="flex items-center gap-3">
          <p className="text-xs text-[#86868B] dark:text-[#98989D]">
            {activeSource === 'preset' ? '🔥 已使用爆款预设模板'
              : activeSource === 'genre' ? '📚 已选择常规小说流派'
              : activeSource === 'custom' ? '⚙️ 已通过自定义文段分析风格'
              : '请选择一种风格设定方式'}
          </p>
          {!readOnly && (
            <button
              type="button"
              onClick={() => {
                setRolledIdea(null); setSelectedPresetId(null); setActiveSource(null)
                setSelectedGenre(''); setRawText(''); setCustomStyleInput('')
                setRefText(''); setError(''); setIsCustomOpen(false); setExtracting(false)
                consumedRef.current = false
                useGenerationStore.getState().clearCurrentStepData(0)
              }}
              className="flex items-center gap-1.5 px-4 py-2 text-sm text-[#86868B] dark:text-[#98989D] border border-black/[0.12] rounded-xl hover:text-[#FF3B30] hover:border-[#FF3B30]/30 hover:bg-[#FF3B30]/[0.04] transition-colors"
              title="清空当前页面的输入内容"
            >
              <Trash2 className="w-3.5 h-3.5" /> 清空本页输入
            </button>
          )}
        </div>
        <button
          className="bg-[#007AFF] dark:bg-[#0A84FF] text-white px-6 py-2.5 rounded-xl font-medium hover:bg-[#0066D6] dark:hover:bg-[#0070E0] disabled:opacity-30 disabled:cursor-not-allowed transition-all shadow-sm"
          disabled={!confirmed}
          onClick={handleConfirm}
        >
          {confirmed ? '确认，下一步 →' : '请先完成风格设定'}
        </button>
      </div>
    </div>
  )
}
