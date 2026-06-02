/**
 * Tauri 桌面端 API 封装
 * - 仅在 Tauri 环境中运行
 */

/** 获取 API 基础 URL：开发模式走相对路径（Vite 代理），生产模式直连后端 sidecar */
export function getApiBase(): string {
  if (import.meta.env.DEV) {
    return ''
  }
  const port = import.meta.env.VITE_TAURI_BACKEND_PORT ?? '8099'
  return `http://127.0.0.1:${port}`
}

/** 最小化窗口 */
export async function windowMinimize(): Promise<void> {
  const { getCurrentWindow } = await import('@tauri-apps/api/window')
  getCurrentWindow().minimize()
}

/** 切换最大化 */
export async function windowToggleMaximize(): Promise<void> {
  const { getCurrentWindow } = await import('@tauri-apps/api/window')
  const win = getCurrentWindow()
  const maximized = await win.isMaximized()
  maximized ? win.unmaximize() : win.maximize()
}

/** 关闭窗口 */
export async function windowClose(): Promise<void> {
  const { getCurrentWindow } = await import('@tauri-apps/api/window')
  getCurrentWindow().close()
}
