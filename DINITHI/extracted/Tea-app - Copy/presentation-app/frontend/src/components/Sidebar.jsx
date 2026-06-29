import './Sidebar.css'

const Sidebar = ({ activePage, onPageChange, onConnectPhone }) => {
  return (
    <nav className="sidebar">
      <div className="sidebar-header">
        <span className="sidebar-logo">🍃</span>
        <h2>Tea Analysis</h2>
        <p className="sidebar-subtitle">Project 25-26J-133</p>
      </div>

      <div className="sidebar-nav">
        <button
          className={`nav-item ${activePage === 'dashboard' ? 'active' : ''}`}
          onClick={() => onPageChange('dashboard')}
        >
          <span className="nav-icon">📊</span>
          <div className="nav-text">
            <span className="nav-label">Dashboard</span>
            <span className="nav-desc">System Overview</span>
          </div>
        </button>

        <div className="nav-divider">
          <span>Components</span>
        </div>

        <button
          className={`nav-item ${activePage === 'detection' ? 'active' : ''}`}
          onClick={() => onPageChange('detection')}
        >
          <span className="nav-icon">🔬</span>
          <div className="nav-text">
            <span className="nav-label">Leaf Detection</span>
            <span className="nav-desc">YOLOv8 + SAHI</span>
          </div>
        </button>

        <button
          className={`nav-item ${activePage === 'grading' ? 'active' : ''}`}
          onClick={() => onPageChange('grading')}
        >
          <span className="nav-icon">🏆</span>
          <div className="nav-text">
            <span className="nav-label">Quality Grading</span>
            <span className="nav-desc">ML Classification</span>
          </div>
        </button>

        <button
          className={`nav-item ${activePage === 'knowledge' ? 'active' : ''}`}
          onClick={() => onPageChange('knowledge')}
        >
          <span className="nav-icon">📚</span>
          <div className="nav-text">
            <span className="nav-label">Knowledge Base</span>
            <span className="nav-desc">RAG Search</span>
          </div>
        </button>

        <button
          className={`nav-item ${activePage === 'disease-classification' ? 'active' : ''}`}
          onClick={() => onPageChange('disease-classification')}
        >
          <span className="nav-icon">🦠</span>
          <div className="nav-text">
            <span className="nav-label">Disease Classify</span>
            <span className="nav-desc">Identify Diseases</span>
          </div>
        </button>

        <button
          className={`nav-item ${activePage === 'invasive-species' ? 'active' : ''}`}
          onClick={() => onPageChange('invasive-species')}
        >
          <span className="nav-icon">🪴</span>
          <div className="nav-text">
            <span className="nav-label">Invasive Species</span>
            <span className="nav-desc">Detect Species</span>
          </div>
        </button>

        <button
          className={`nav-item ${activePage === 'seasonal-prediction' ? 'active' : ''}`}
          onClick={() => onPageChange('seasonal-prediction')}
        >
          <span className="nav-icon">🌦️</span>
          <div className="nav-text">
            <span className="nav-label">Seasonal Predict</span>
            <span className="nav-desc">Predict Diseases</span>
          </div>
        </button>

        <button
          className={`nav-item ${activePage === 'treatment-guidance' ? 'active' : ''}`}
          onClick={() => onPageChange('treatment-guidance')}
        >
          <span className="nav-icon">💊</span>
          <div className="nav-text">
            <span className="nav-label">Treatment Guide</span>
            <span className="nav-desc">Disease Treatments</span>
          </div>
        </button>

        <button
          className={`nav-item ${activePage === 'chatbot' ? 'active' : ''}`}
          onClick={() => onPageChange('chatbot')}
        >
          <span className="nav-icon">🤖</span>
          <div className="nav-text">
            <span className="nav-label">Tea AI Assistant</span>
            <span className="nav-desc">Ask NLP Chatbot</span>
          </div>
        </button>

        <div className="nav-divider">
          <span>Tools</span>
        </div>

        <button className="nav-item nav-phone" onClick={onConnectPhone}>
          <span className="nav-icon">📱</span>
          <div className="nav-text">
            <span className="nav-label">Connect Phone</span>
            <span className="nav-desc">Scan QR to capture</span>
          </div>
        </button>
      </div>

      <div className="sidebar-footer">
        <div className="sidebar-team">
          <p>IT22154576 | IT22222268</p>
          <p>IT22247018 | IT22142146</p>
        </div>
        <p className="sidebar-footer-sub">SLIIT | 2025</p>
      </div>
    </nav>
  )
}

export default Sidebar
