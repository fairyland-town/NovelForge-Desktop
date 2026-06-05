import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { ConfirmProvider } from './components/ui/ConfirmDialog'
import DesktopLayout from './layout/DesktopLayout'
import OverviewPage from './pages/OverviewPage'
import Workbench from './pages/Workbench'
import LibraryPage from './pages/LibraryPage'
import SettingsPage from './pages/SettingsPage'
import ArcContinuationPage from './pages/ArcContinuationPage'
import ForeshadowingPage from './pages/ForeshadowingPage'

export default function App() {
  return (
    <ConfirmProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<DesktopLayout />}>
            <Route path="/" element={<Navigate to="/workbench" replace />} />
            <Route path="/overview" element={<OverviewPage />} />
            <Route path="/workbench" element={<Workbench />} />
            <Route path="/library" element={<LibraryPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/arc-continuation" element={<ArcContinuationPage />} />
            <Route path="/foreshadowing" element={<ForeshadowingPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </ConfirmProvider>
  )
}
