import { useState, useEffect } from 'react'
import './DashboardPage.css'

const API_BASE = 'http://localhost:8000'

const COMPONENTS = [
  {
    id: 'detection',
    icon: '🔬',
    title: 'Leaf Detection',
    student: 'IT22142146',
    description: 'YOLOv8 deep learning model with SAHI for detecting 7 tea leaf classes including damage spots, diseased leaves, and fresh buds.',
    tech: ['YOLOv8', 'SAHI', 'OpenCV', 'FastAPI'],
    color: '#4CAF50',
  },
  {
    id: 'grading',
    icon: '🏆',
    title: 'Automated Freshness Grading & Classification',
    student: 'IT22154576',
    description: '10 classical ML models extracting 25 hand-crafted features (color, texture, shape) to classify tea leaf quality as high or medium.',
    tech: ['Scikit-learn', 'MLP', 'SVM', 'AdaBoost'],
    color: '#FF9800',
  },
  {
    id: 'knowledge',
    icon: '📚',
    title: 'Tea Knowledge RAG System',
    student: 'IT22222268',
    description: 'Retrieval-Augmented Generation system with 156 curated documents, BM25 + Sentence-BERT hybrid search across 13 categories.',
    tech: ['FAISS', 'BM25', 'Sentence-BERT', 'React'],
    color: '#2196F3',
  },
  {
    id: 'seasonal-prediction',
    icon: '🌦️',
    title: 'Seasonal Disease Prediction',
    student: 'IT22142146',
    description: 'Predictive analytics for tea seasonal disease risk based on seasonal data.',
    tech: ['Disease Risk', 'Seasonal', 'Analytics'],
    color: '#9C27B0',
  },
  {
    id: 'disease-classification',
    icon: '🦠',
    title: 'Tea Leaf & Pest Disease Identification',
    student: 'IT22142146',
    description: 'Custom CNN model for multi-class classification of tea leaf diseases and pests from uploaded images, featuring Grad-CAM visual interpretability.',
    tech: ['CNN', 'Image Classification', 'XAI'],
    color: '#E91E63',
  },
  {
    id: 'invasive-species',
    icon: '🪴',
    title: 'Invasive Species Detection & Solutions',
    student: 'IT22142146',
    description: 'Deep learning CNN model designed to identify common invasive plant species in tea plantations to support sustainable crop management.',
    tech: ['CNN', 'Plant Detection', 'React'],
    color: '#00BCD4',
  },
  {
    id: 'treatment-guidance',
    icon: '💊',
    title: 'Treatment Guidance',
    student: 'IT22142146',
    description: 'Get organic, manual and chemical treatment and prevention methods for specific tea diseases.',
    tech: ['Advisory Module', 'FastAPI', 'React'],
    color: '#FF5722',
  },
  {
    id: 'chatbot',
    icon: '🤖',
    title: 'Tea AI Assistant',
    student: 'IT22142146',
    description: 'Unified conversational & voice assistant for real-time tea disease guidance and plantation FAQs.',
    tech: ['NLP', 'Voice AI', 'FAQ'],
    color: '#a8e063',
  },
]

function DashboardPage({ onNavigate }) {
  const [models, setModels] = useState(null)
  const [stats, setStats] = useState(null)

  useEffect(() => {
    fetch(`${API_BASE}/models`).then(r => r.json()).then(setModels).catch(() => {})
    fetch(`${API_BASE}/stats`).then(r => r.json()).then(setStats).catch(() => {})
  }, [])

  const totalYolo = models?.yolo_models?.filter(m => m.available).length || 0
  const totalMl = models?.ml_models?.filter(m => m.available).length || 0

  return (
    <div className="dashboard-page">
      <div className="dash-header">
        <h1>🍃 AI-Driven Tea Production & Quality System</h1>
        <p>Project 25-26J-133 | BSc (Hons) IT - Data Science | SLIIT</p>
      </div>

      {/* Stats Row */}
      <div className="dash-stats-row">
        <div className="dash-stat">
          <span className="dash-stat-value">{totalYolo + totalMl}</span>
          <span className="dash-stat-label">AI Models</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">7</span>
          <span className="dash-stat-label">Detection Classes</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats?.total_documents || 156}</span>
          <span className="dash-stat-label">Knowledge Docs</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">8</span>
          <span className="dash-stat-label">Components</span>
        </div>
      </div>

      {/* Components Grid */}
      <h2 className="dash-section-title">Research Components</h2>
      <div className="dash-components-grid">
        {COMPONENTS.map((comp) => (
          <div
            key={comp.id}
            className="dash-component-card"
            style={{ borderTopColor: comp.color }}
            onClick={() => onNavigate(comp.id)}
          >
            <div className="dash-comp-header">
              <span className="dash-comp-icon">{comp.icon}</span>
              <span className="dash-comp-student">{comp.student}</span>
            </div>
            <h3>{comp.title}</h3>
            <p>{comp.description}</p>
            <div className="dash-comp-tech">
              {comp.tech.map((t, i) => (
                <span key={i} className="dash-tech-tag" style={{ borderColor: comp.color, color: comp.color }}>
                  {t}
                </span>
              ))}
            </div>
            <button className="dash-comp-btn" style={{ backgroundColor: comp.color }}>
              Open &rarr;
            </button>
          </div>
        ))}
      </div>

      {/* Models Overview */}
      {models && (
        <>
          <h2 className="dash-section-title">Available Models</h2>
          <div className="dash-models-grid">
            <div className="dash-models-section">
              <h3>🔬 Detection Models (YOLOv8)</h3>
              {models.yolo_models.map((m) => (
                <div key={m.id} className={`dash-model-row ${!m.available ? 'unavailable' : ''}`}>
                  <div className="dash-model-info">
                    <span className="dash-model-name">{m.name}</span>
                    <span className="dash-model-desc">{m.description}</span>
                  </div>
                  <span className="dash-model-tag">{m.tag}</span>
                </div>
              ))}
            </div>

            <div className="dash-models-section">
              <h3>🏆 Classification Models (ML)</h3>
              {models.ml_models.map((m) => (
                <div key={m.id} className={`dash-model-row ${!m.available ? 'unavailable' : ''}`}>
                  <div className="dash-model-info">
                    <span className="dash-model-name">{m.name}</span>
                    <span className="dash-model-desc">{m.description}</span>
                  </div>
                  <div className="dash-model-stats">
                    {m.test_acc && <span className="dash-model-acc">{m.test_acc}%</span>}
                    <span className="dash-model-tag">{m.tag}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  )
}

export default DashboardPage
