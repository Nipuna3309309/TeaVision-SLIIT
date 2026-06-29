import { useState, useEffect } from 'react'

const QUICK_ACTIONS = [
  { id: 'detection', icon: 'fa-solid fa-camera', title: 'Quick Leaf Scan', description: 'Take a photo and instantly identify leaf types, freshness, and damage', gradient: 'linear-gradient(135deg, #1a5c2e, #2d8a4e)' },
  { id: 'grading', icon: 'fa-solid fa-star-half-stroke', title: 'Grade My Tea', description: 'Upload a photo to get an AI-powered quality assessment', gradient: 'linear-gradient(135deg, #8a6b1a, #c9a227)' },
  { id: 'disease', icon: 'fa-solid fa-virus', title: 'Disease Check', description: 'Scan a leaf to check for blister blight, red rust, or other diseases', gradient: 'linear-gradient(135deg, #7a2020, #c44040)' },
  { id: 'yield', icon: 'fa-solid fa-chart-column', title: 'Yield Forecast', description: 'See predicted tea yield for your fields next month', gradient: 'linear-gradient(135deg, #1a3a6b, #2d5aaa)' },
  { id: 'smart-auction-simulation', icon: 'fa-solid fa-gavel', title: 'Market & Auction', description: 'Simulate auctions and forecast tea prices', gradient: 'linear-gradient(135deg, #5a1a6b, #8a2daa)' },
]

const OBJECTIVES = [
  { num: 1, student: 'IT22154576', title: 'Tea Freshness Grading & Classification', desc: 'Automated quality assessment using computer vision and ML', pages: ['detection', 'grading', 'knowledge'], labels: ['Inspect Leaves', 'Grade Quality', 'Tea Handbook'], color: '#4ade80', stats: [{ label: 'ML Accuracy', value: '96.36%' }, { label: 'YOLO Classes', value: '7' }, { label: 'Knowledge Docs', value: '156' }] },
  { num: 2, student: 'IT22222268', title: 'Tea Yield Forecasting & Digitization', desc: 'Logbook OCR and monthly yield forecasting', pages: ['yield', 'ocr'], labels: ['Yield Forecast', 'Digitize Logbook'], color: '#c9a227', stats: [{ label: 'SARIMAX Models', value: '44' }, { label: 'Fields', value: '3 Div.' }, { label: 'OCR', value: 'PaddleOCR' }] },
  { num: 3, student: 'IT22247018', title: 'Market Demand Forecasting', desc: 'Smart auction planning and price prediction', pages: ['smart-auction-simulation', 'tea-price-forecast'], labels: ['Auction Sim', 'Price Forecast'], color: '#60a5fa', stats: [{ label: 'Data Rows', value: '1.5M+' }, { label: 'Period', value: '2023-25' }, { label: 'Method', value: 'Ensemble' }] },
  { num: 4, student: 'IT22142146', title: 'Disease, Pest & Invasive Detection', desc: 'AI disease identification with treatment guidance', pages: ['disease', 'invasive', 'seasonal', 'treatment'], labels: ['Disease', 'Weeds', 'Season Risk', 'Treatment'], color: '#f87171', stats: [{ label: 'Disease Classes', value: '6' }, { label: 'Invasive Sp.', value: '2' }, { label: 'Images', value: '7,500+' }] },
]

const tips = [
  { icon: 'fa-solid fa-lightbulb', text: 'Pluck only "two leaves and a bud" for the highest quality tea.' },
  { icon: 'fa-solid fa-cloud-rain', text: 'High humidity increases Blister Blight risk — spray early!' },
  { icon: 'fa-solid fa-ruler', text: 'Maintain 2-3 foot spacing between bushes for air circulation.' },
  { icon: 'fa-solid fa-leaf', text: 'Fresh buds appear bright green — brown edges mean lower quality.' },
  { icon: 'fa-solid fa-temperature-half', text: 'Best picking time is early morning when leaves have peak moisture.' },
]

const d = {
  page: { padding: '28px 32px', maxWidth: 1100, fontFamily: "'DM Sans', system-ui, sans-serif" },
  hero: {
    background: 'linear-gradient(135deg, #0a2014 0%, #163524 50%, #0a2014 100%)',
    borderRadius: 20, padding: '36px 40px', marginBottom: 32,
    position: 'relative', overflow: 'hidden',
    border: '1px solid rgba(74,222,128,0.08)',
    boxShadow: '0 20px 60px rgba(0,0,0,0.3)',
  },
  heroContent: { position: 'relative', zIndex: 2, display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 32 },
  heroText: { flex: 1 },
  heroTitle: { fontSize: '2.2rem', color: '#fff', margin: '0 0 8px', fontFamily: "'Playfair Display', Georgia, serif", fontWeight: 800, letterSpacing: '-0.5px' },
  heroTitleAccent: { background: 'linear-gradient(135deg, #4ade80, #d4a843)', WebkitBackgroundClip: 'text', backgroundClip: 'text', color: 'transparent' },
  heroSub: { color: '#7aaa7a', fontSize: '1rem', margin: 0, lineHeight: 1.6 },
  tip: {
    display: 'flex', alignItems: 'center', gap: 12,
    marginTop: 18, padding: '12px 18px',
    background: 'rgba(255,255,255,0.03)', borderRadius: 14,
    border: '1px solid rgba(74,222,128,0.08)',
    color: '#8aaf8a', fontSize: '0.82rem', lineHeight: 1.5,
    transition: 'all 0.4s',
  },
  leaf3dWrap: { width: 140, height: 140, flexShrink: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', perspective: '400px' },
  sectionTitle: { color: '#b8d4b8', fontSize: '1.05rem', margin: '0 0 18px', fontWeight: 700, display: 'flex', alignItems: 'center', gap: 8 },
  sectionTitleGold: { color: '#d4a843', fontSize: '0.7rem', fontWeight: 600, letterSpacing: '2px', textTransform: 'uppercase', marginLeft: 8 },
  quickGrid: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 16, marginBottom: 36 },
  actionCard: (gradient) => ({
    position: 'relative', border: 'none', borderRadius: 18,
    padding: '24px 20px', color: 'white', cursor: 'pointer',
    textAlign: 'left', overflow: 'hidden', fontFamily: 'inherit',
    minHeight: 160, display: 'flex', flexDirection: 'column',
    background: gradient,
    boxShadow: '0 8px 24px rgba(0,0,0,0.3)',
    transition: 'all 0.35s cubic-bezier(0.22,1,0.36,1)',
    border: '1px solid rgba(255,255,255,0.06)',
  }),
  actionIcon: { fontSize: '1.6rem', marginBottom: 14, display: 'block', opacity: 0.9 },
  actionTitle: { fontSize: '1rem', fontWeight: 700, margin: '0 0 6px', fontFamily: "'Playfair Display', serif" },
  actionDesc: { fontSize: '0.72rem', opacity: 0.75, lineHeight: 1.5, flex: 1, margin: 0 },
  actionArrow: { position: 'absolute', bottom: 16, right: 18, fontSize: '1rem', opacity: 0.4, transition: 'all 0.25s' },
  objGrid: { display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 18, marginBottom: 28 },
  objCard: (color) => ({
    background: 'rgba(14,40,24,0.5)', border: '1px solid rgba(74,222,128,0.06)',
    borderLeft: `4px solid ${color}`, borderRadius: 16,
    padding: '22px 24px', transition: 'all 0.3s',
    backdropFilter: 'blur(10px)',
  }),
  objHeader: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 10 },
  objNum: (color) => ({ fontSize: '0.6rem', fontWeight: 700, color: '#fff', padding: '4px 10px', borderRadius: 8, background: color, letterSpacing: '0.5px', fontFamily: "'DM Sans', sans-serif" }),
  objStudent: { fontSize: '0.62rem', color: '#5a8a5a', fontWeight: 600, fontFamily: 'monospace' },
  objTitle: { color: '#d4e8d4', fontSize: '0.92rem', fontWeight: 700, margin: '0 0 4px', fontFamily: "'Playfair Display', serif" },
  objDesc: { fontSize: '0.75rem', color: '#5a8a5a', margin: '0 0 12px' },
  objStats: { display: 'flex', gap: 16, padding: '10px 0', borderTop: '1px solid rgba(74,222,128,0.06)', marginBottom: 12 },
  objStatVal: (color) => ({ fontSize: '0.88rem', fontWeight: 700, color, display: 'block' }),
  objStatLbl: { fontSize: '0.58rem', color: '#4a7a4a', display: 'block', marginTop: 2 },
  objLinks: { display: 'flex', flexWrap: 'wrap', gap: 8 },
  objLink: (color) => ({
    fontSize: '0.68rem', fontWeight: 600, padding: '5px 12px', borderRadius: 8,
    border: `1px solid ${color}30`, background: `${color}10`, color,
    cursor: 'pointer', transition: 'all 0.2s', fontFamily: 'inherit',
  }),
}

function DashboardPage({ onNavigate }) {
  const [currentTip, setCurrentTip] = useState(0)
  const [hoveredCard, setHoveredCard] = useState(null)
  const [mounted, setMounted] = useState(false)

  useEffect(() => {
    setMounted(true)
    const interval = setInterval(() => setCurrentTip(p => (p + 1) % tips.length), 5000)
    return () => clearInterval(interval)
  }, [])

  return (
    <div style={d.page}>
      <style>{`
        @keyframes spin3d {
          0% { transform: rotateY(0deg) rotateX(15deg); }
          100% { transform: rotateY(360deg) rotateX(15deg); }
        }
        @keyframes fadeSlideUp {
          from { opacity: 0; transform: translateY(20px); }
          to { opacity: 1; transform: translateY(0); }
        }
        @keyframes glowPulse {
          0%, 100% { box-shadow: 0 0 20px rgba(74,222,128,0.1); }
          50% { box-shadow: 0 0 40px rgba(74,222,128,0.2); }
        }
        .dash-card-enter { animation: fadeSlideUp 0.5s cubic-bezier(0.22,1,0.36,1) both; }
        .leaf-3d {
          font-size: 72px; color: #4ade80;
          animation: spin3d 6s linear infinite;
          transform-style: preserve-3d;
          filter: drop-shadow(0 10px 30px rgba(74,222,128,0.3));
        }
        .hero-glow {
          position: absolute; width: 300px; height: 300px; border-radius: 50%;
          background: radial-gradient(circle, rgba(74,222,128,0.1), transparent 70%);
          top: -40%; right: -10%; pointer-events: none;
          animation: glowPulse 4s ease-in-out infinite;
        }
        .hero-glow-gold {
          position: absolute; width: 200px; height: 200px; border-radius: 50%;
          background: radial-gradient(circle, rgba(212,168,67,0.06), transparent 70%);
          bottom: -20%; left: 10%; pointer-events: none;
        }
        .hero-grid-bg {
          position: absolute; inset: 0;
          background-image: linear-gradient(rgba(74,222,128,0.03) 1px, transparent 1px),
            linear-gradient(90deg, rgba(74,222,128,0.03) 1px, transparent 1px);
          background-size: 40px 40px;
          mask-image: radial-gradient(ellipse 60% 60% at 70% 40%, black, transparent);
          -webkit-mask-image: radial-gradient(ellipse 60% 60% at 70% 40%, black, transparent);
          pointer-events: none;
        }
      `}</style>

      {/* Hero */}
      <div style={d.hero} className={mounted ? 'dash-card-enter' : ''}>
        <div className="hero-grid-bg"></div>
        <div className="hero-glow"></div>
        <div className="hero-glow-gold"></div>
        <div style={d.heroContent}>
          <div style={d.heroText}>
            <h1 style={d.heroTitle}>
              <span style={d.heroTitleAccent}>TeaVision</span>
            </h1>
            <p style={d.heroSub}>Your smart assistant for tea estate management — powered by AI</p>
            <div style={d.tip}>
              <i className={tips[currentTip].icon} style={{ fontSize: '1rem', flexShrink: 0, color: '#4ade80' }}></i>
              <span>{tips[currentTip].text}</span>
            </div>
          </div>
          <div style={d.leaf3dWrap}>
            <i className="fa-solid fa-leaf leaf-3d"></i>
          </div>
        </div>
      </div>

      {/* Quick Actions */}
      <h2 style={d.sectionTitle}>
        <i className="fa-solid fa-bolt" style={{ color: '#d4a843' }}></i>
        Quick Actions
        <span style={d.sectionTitleGold}>Get Started</span>
      </h2>
      <div style={d.quickGrid}>
        {QUICK_ACTIONS.map((action, i) => (
          <button
            key={action.id}
            className={mounted ? 'dash-card-enter' : ''}
            style={{
              ...d.actionCard(action.gradient),
              animationDelay: `${0.1 + i * 0.08}s`,
              transform: hoveredCard === action.id ? 'translateY(-6px) scale(1.02)' : 'translateY(0) scale(1)',
              boxShadow: hoveredCard === action.id ? '0 16px 40px rgba(0,0,0,0.4), 0 0 30px rgba(74,222,128,0.08)' : '0 8px 24px rgba(0,0,0,0.3)',
            }}
            onMouseEnter={() => setHoveredCard(action.id)}
            onMouseLeave={() => setHoveredCard(null)}
            onClick={() => onNavigate(action.id)}
          >
            <i className={action.icon} style={d.actionIcon}></i>
            <h3 style={d.actionTitle}>{action.title}</h3>
            <p style={d.actionDesc}>{action.description}</p>
            <i className="fa-solid fa-arrow-right" style={{ ...d.actionArrow, opacity: hoveredCard === action.id ? 1 : 0.4, transform: hoveredCard === action.id ? 'translateX(4px)' : 'none' }}></i>
          </button>
        ))}
      </div>

      {/* Research Objectives */}
      <h2 style={d.sectionTitle}>
        <i className="fa-solid fa-bullseye" style={{ color: '#d4a843' }}></i>
        Research Objectives
        <span style={d.sectionTitleGold}>4 Components</span>
      </h2>
      <div style={d.objGrid}>
        {OBJECTIVES.map((obj, i) => (
          <div
            key={obj.num}
            className={mounted ? 'dash-card-enter' : ''}
            style={{ ...d.objCard(obj.color), animationDelay: `${0.3 + i * 0.08}s` }}
            onMouseEnter={(e) => { e.currentTarget.style.background = 'rgba(14,40,24,0.7)'; e.currentTarget.style.borderColor = 'rgba(74,222,128,0.12)'; e.currentTarget.style.transform = 'translateY(-3px)' }}
            onMouseLeave={(e) => { e.currentTarget.style.background = 'rgba(14,40,24,0.5)'; e.currentTarget.style.borderColor = 'rgba(74,222,128,0.06)'; e.currentTarget.style.transform = 'translateY(0)' }}
          >
            <div style={d.objHeader}>
              <span style={d.objNum(obj.color)}>Obj {obj.num}</span>
              <span style={d.objStudent}>{obj.student}</span>
            </div>
            <h3 style={d.objTitle}>{obj.title}</h3>
            <p style={d.objDesc}>{obj.desc}</p>
            <div style={d.objStats}>
              {obj.stats.map((s, j) => (
                <div key={j}>
                  <span style={d.objStatVal(obj.color)}>{s.value}</span>
                  <span style={d.objStatLbl}>{s.label}</span>
                </div>
              ))}
            </div>
            <div style={d.objLinks}>
              {obj.pages.map((page, j) => (
                <button key={page} style={d.objLink(obj.color)} onClick={() => onNavigate(page)}
                  onMouseEnter={(e) => { e.currentTarget.style.background = `${obj.color}20`; e.currentTarget.style.transform = 'translateY(-1px)' }}
                  onMouseLeave={(e) => { e.currentTarget.style.background = `${obj.color}10`; e.currentTarget.style.transform = 'translateY(0)' }}
                >
                  {obj.labels[j]} <i className="fa-solid fa-arrow-right" style={{ fontSize: '0.55rem', marginLeft: 4 }}></i>
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

export default DashboardPage
