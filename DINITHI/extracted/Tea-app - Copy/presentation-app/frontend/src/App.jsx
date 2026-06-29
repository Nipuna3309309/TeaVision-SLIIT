import { useState, useEffect } from 'react'
import Sidebar from './components/Sidebar'
import MobileConnect from './components/MobileConnect'
import DashboardPage from './pages/DashboardPage'
import DetectionPage from './pages/DetectionPage'
import GradingPage from './pages/GradingPage'
import KnowledgePage from './pages/KnowledgePage'
import MobileCapturePage from './pages/MobileCapturePage'
import DiseaseClassificationPage from './pages/DiseaseClassificationPage'
import InvasiveSpeciesPage from './pages/InvasiveSpeciesPage'
import SeasonalPredictionPage from './pages/SeasonalPredictionPage'
import TreatmentGuidancePage from './pages/TreatmentGuidancePage'
import ChatPage from './pages/ChatPage'
import './App.css'

function App() {
  const [activePage, setActivePage] = useState('dashboard')
  const [showMobileConnect, setShowMobileConnect] = useState(false)
  const [isMobile, setIsMobile] = useState(false)

  useEffect(() => {
    // Check if opened on mobile via QR code (#mobile in URL)
    if (window.location.hash === '#mobile') {
      setIsMobile(true)
    }
  }, [])

  // If mobile mode, render the mobile capture page (no sidebar)
  if (isMobile) {
    return <MobileCapturePage />
  }

  return (
    <div className="app-layout">
      <Sidebar
        activePage={activePage}
        onPageChange={setActivePage}
        onConnectPhone={() => setShowMobileConnect(true)}
      />
      <main className="main-content">
        {activePage === 'dashboard' && <DashboardPage onNavigate={setActivePage} />}
        {activePage === 'detection' && <DetectionPage />}
        {activePage === 'grading' && <GradingPage />}
        {activePage === 'knowledge' && <KnowledgePage />}
        {activePage === 'disease-classification' && <DiseaseClassificationPage />}
        {activePage === 'invasive-species' && <InvasiveSpeciesPage />}
        {activePage === 'seasonal-prediction' && <SeasonalPredictionPage />}
        {activePage === 'treatment-guidance' && <TreatmentGuidancePage />}
        {activePage === 'chatbot' && <ChatPage />}
      </main>

      {showMobileConnect && (
        <MobileConnect onClose={() => setShowMobileConnect(false)} />
      )}
    </div>
  )
}

export default App
