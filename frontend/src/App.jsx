import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AgentProvider } from './hooks/useAgent'
import { ConfirmProvider } from './hooks/useConfirm'
import { PrefsProvider } from './hooks/usePrefs'
import { ToastProvider } from './hooks/useToast'
import { UiProvider } from './hooks/useUi'
import AppLayout from './layouts/AppLayout'
import Dashboard from './pages/Dashboard'
import LiveTracking from './pages/LiveTracking'
import Calibration from './pages/Calibration'
import CursorControl from './pages/CursorControl'
import Settings from './pages/Settings'
import Analytics from './pages/Analytics'
import Help from './pages/Help'
import NotFound from './pages/NotFound'

export default function App() {
  return (
    <PrefsProvider>
      <ToastProvider>
        <ConfirmProvider>
          <BrowserRouter>
            <AgentProvider>
              <UiProvider>
                <Routes>
                  <Route element={<AppLayout />}>
                    <Route index element={<Dashboard />} />
                    <Route path="live" element={<LiveTracking />} />
                    <Route path="calibration" element={<Calibration />} />
                    <Route path="control" element={<CursorControl />} />
                    <Route path="analytics" element={<Analytics />} />
                    <Route path="settings" element={<Settings />} />
                    <Route path="help" element={<Help />} />
                    <Route path="*" element={<NotFound />} />
                  </Route>
                </Routes>
              </UiProvider>
            </AgentProvider>
          </BrowserRouter>
        </ConfirmProvider>
      </ToastProvider>
    </PrefsProvider>
  )
}
