import { Outlet } from 'react-router-dom'
import TitleBar from '../components/TitleBar'
import Sidebar from '../components/Sidebar'

export default function DesktopLayout() {
  return (
    <div className="h-screen w-screen flex flex-col bg-[#F5F5F7] dark:bg-[#1C1C1E] overflow-hidden">
      <TitleBar />
      <div className="flex flex-1 min-h-0">
        <Sidebar />
        <main className="flex-1 overflow-auto p-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
