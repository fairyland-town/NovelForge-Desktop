/* ──────────────────────────────────────────────
   Loading — ⌛ 动态沙漏/漏斗组件
   全站统一加载动画，工业网文风高燃动效
   ────────────────────────────────────────────── */

interface Props {
  /** 加载时显示的文案（如不传则只显示漏斗图标） */
  text?: string
  /** 是否显示为微型模式（用在按钮内部） */
  mini?: boolean
}

export default function Loading({ text, mini = false }: Props) {
  return (
    <div
      className={`inline-flex flex-col items-center justify-center gap-3 ${
        mini ? '' : 'py-12'
      }`}
    >
      {/* ⌛ 沙漏漏斗图标 — 慢速自转 + 呼吸缩放 + 上下翻转 */}
      <span className="relative inline-block hourglass-animation">
        {/* 使用纯 SVG 绘制工业风沙漏/漏斗 */}
        <svg
          viewBox="0 0 64 64"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          className={mini ? 'w-5 h-5' : 'w-12 h-12'}
        >
          {/* 漏斗主体 — 上宽下窄 */}
          <path
            d="M10 6 C10 6, 32 28, 32 32 C32 36, 10 58, 10 58 L54 58 C54 58, 32 36, 32 32 C32 28, 54 6, 54 6 Z"
            fill="white"
            fillOpacity="0.75"
            stroke="white"
            strokeWidth="4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          {/* 上部横梁 */}
          <line
            x1="8" y1="6" x2="56" y2="6"
            stroke="white"
            strokeWidth="5"
            strokeLinecap="round"
          />
          {/* 下部横梁 */}
          <line
            x1="8" y1="58" x2="56" y2="58"
            stroke="white"
            strokeWidth="5"
            strokeLinecap="round"
          />
          {/* 顶部吊绳 */}
          <path
            d="M32 2 L32 6"
            stroke="white"
            strokeWidth="3.5"
            strokeLinecap="round"
          />
          {/* 底部吊绳 */}
          <path
            d="M32 62 L32 58"
            stroke="white"
            strokeWidth="3.5"
            strokeLinecap="round"
          />
          {/* 流动的沙砾 — 上段（动态流光线） */}
          <line
            x1="32" y1="12" x2="32" y2="28"
            stroke="#fde047"
            strokeWidth="5"
            strokeLinecap="round"
            className="animate-hourglassFlow"
          />
          {/* 流动的沙砾 — 下段 */}
          <line
            x1="32" y1="36" x2="32" y2="52"
            stroke="#fde047"
            strokeWidth="5"
            strokeLinecap="round"
            className="animate-hourglassFlow"
          />
          {/* 堆沙 — 底部三角 */}
          <path
            d="M14 52 Q32 40, 50 52"
            fill="#fde047"
            className="animate-hourglassPulse"
          />
          {/* 堆沙 — 上部三角（越来越少） */}
          <path
            d="M24 12 Q32 4, 40 12"
            fill="#fde047"
            className="animate-hourglassPulse"
          />
          {/* 高光装饰点 */}
          <circle
            cx="26" cy="20" r="3"
            fill="#fef08a"
            className="animate-ping"
          />
          <circle
            cx="38" cy="44" r="3"
            fill="#fef08a"
            className="animate-ping"
          />

        </svg>
      </span>

      {/* 文案 */}
      {text && (
        <p
          className={`font-medium text-white/90 animate-pulse tracking-wide text-center ${
            mini ? 'text-xs' : 'text-sm'
          }`}
        >
          {text}
        </p>
      )}
    </div>
  )
}
