import { useState, Fragment } from 'react'

const SECTIONS = [
  {
    group: 'Field Work',
    icon: 'fa-solid fa-seedling',
    items: [
      { id: 'detection', icon: 'fa-solid fa-microscope', label: 'Inspect My Leaves', desc: 'Scan & identify leaf types' },
      { id: 'grading', icon: 'fa-solid fa-star', label: 'Grade My Tea', desc: 'Check freshness quality' },
      { id: 'disease', icon: 'fa-solid fa-magnifying-glass', label: 'Check for Disease', desc: 'Identify leaf diseases' },
      { id: 'invasive', icon: 'fa-solid fa-leaf', label: 'Identify Weeds', desc: 'Spot invasive species' },
    ],
  },
  {
    group: 'Guidance',
    icon: 'fa-solid fa-kit-medical',
    items: [
      { id: 'treatment', icon: 'fa-solid fa-pills', label: 'What Should I Do?', desc: 'Treatment recommendations' },
      { id: 'seasonal', icon: 'fa-solid fa-cloud-sun', label: 'Season Risk Alert', desc: 'Outbreak prediction' },
      { id: 'chat', icon: 'fa-solid fa-comments', label: 'Ask an Expert', desc: 'AI chat & voice' },
    ],
  },
  {
    group: 'My Estate Data',
    icon: 'fa-solid fa-chart-pie',
    items: [
      { id: 'yield', icon: 'fa-solid fa-chart-line', label: 'Monthly Yield Forecast', desc: 'Monthly prediction' },
      { id: 'ocr', icon: 'fa-solid fa-file-pen', label: 'Digitize Yield Logbook', desc: 'Scan handwritten records' },
      { id: 'cloud-gallery', icon: 'fa-solid fa-cloud', label: 'Cloud Gallery', desc: 'View mobile uploads' },
      { id: 'knowledge', icon: 'fa-solid fa-book', label: 'Tea Handbook', desc: 'Search tea knowledge' },
    ],
  },
  {
    group: 'Market & Auction',
    icon: 'fa-solid fa-coins',
    items: [
      { id: 'smart-auction-simulation', icon: 'fa-solid fa-robot', label: 'Auction Simulation', desc: 'MAS Decision System' },
      { id: 'tea-price-forecast', icon: 'fa-solid fa-arrow-trend-up', label: 'Price Forecasting', desc: 'ARIMA Prediction' },
    ],
  },
]

const sidebarStyles = {
  sidebar: {
    position: 'fixed', left: 0, top: 0, bottom: 0, width: 272,
    background: 'linear-gradient(180deg, #081a0e 0%, #0d2818 40%, #163524 100%)',
    display: 'flex', flexDirection: 'column', zIndex: 100,
    boxShadow: '4px 0 30px rgba(0,0,0,0.4)',
    overflowY: 'auto', overflowX: 'hidden',
    borderRight: '1px solid rgba(144,238,144,0.06)',
  },
  header: {
    padding: '28px 24px 22px', textAlign: 'center', flexShrink: 0,
    borderBottom: '1px solid rgba(144,238,144,0.08)',
    background: 'linear-gradient(180deg, rgba(144,238,144,0.04), transparent)',
  },
  logoIcon: { fontSize: '1.8rem', color: '#4ade80', display: 'block', marginBottom: 6, filter: 'drop-shadow(0 4px 12px rgba(74,222,128,0.3))' },
  title: { color: '#4ade80', fontSize: '1.4rem', fontWeight: 800, margin: 0, fontFamily: "'Playfair Display', Georgia, serif", letterSpacing: '-0.5px' },
  subtitle: { color: '#5a8a5a', fontSize: '0.72rem', margin: '4px 0 0', letterSpacing: '2px', textTransform: 'uppercase', fontWeight: 600 },
  nav: { flex: 1, padding: '12px 10px', display: 'flex', flexDirection: 'column', gap: 3 },
  navItem: (active) => ({
    display: 'flex', alignItems: 'center', gap: 10,
    padding: '10px 14px', border: 'none', borderRadius: 12,
    background: active ? 'rgba(74,222,128,0.12)' : 'transparent',
    color: active ? '#4ade80' : '#8aaf8a',
    cursor: 'pointer', textAlign: 'left', width: '100%',
    borderLeft: active ? '3px solid #4ade80' : '3px solid transparent',
    transition: 'all 0.25s cubic-bezier(0.22,1,0.36,1)',
    fontFamily: 'inherit', fontSize: '0.82rem',
  }),
  navIcon: { fontSize: '0.95rem', flexShrink: 0, width: 28, textAlign: 'center', transition: 'transform 0.3s' },
  navText: { display: 'flex', flexDirection: 'column', minWidth: 0, flex: 1 },
  navLabel: { fontWeight: 600, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' },
  navDesc: { fontSize: '0.62rem', opacity: 0.5, marginTop: 2, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' },
  groupHeader: {
    display: 'flex', alignItems: 'center', gap: 8,
    padding: '8px 14px', width: '100%', border: 'none',
    background: 'transparent', cursor: 'pointer',
    transition: 'all 0.2s', fontFamily: 'inherit',
    borderRadius: 8, marginTop: 6,
  },
  groupLabel: { fontSize: '0.62rem', textTransform: 'uppercase', letterSpacing: '2px', color: '#4a7a4a', fontWeight: 700, flex: 1, textAlign: 'left' },
  groupIcon: { fontSize: '0.75rem', color: '#4a7a4a', width: 20, textAlign: 'center' },
  groupArrow: (collapsed) => ({ fontSize: '0.6rem', color: '#4a7a4a', transition: 'transform 0.3s cubic-bezier(0.22,1,0.36,1)', transform: collapsed ? 'rotate(-90deg)' : 'rotate(0deg)' }),
  groupItems: { display: 'flex', flexDirection: 'column', gap: 2, overflow: 'hidden' },
  subItem: { paddingLeft: 20 },
  footer: { padding: '16px 14px', borderTop: '1px solid rgba(144,238,144,0.08)', textAlign: 'center', flexShrink: 0 },
  userBox: {
    display: 'flex', alignItems: 'center', gap: 10,
    padding: '10px 12px', borderRadius: 12,
    background: 'rgba(74,222,128,0.06)',
    border: '1px solid rgba(74,222,128,0.08)',
    marginBottom: 10,
  },
  userAvatar: {
    width: 36, height: 36, borderRadius: 10,
    background: 'linear-gradient(135deg, #1a5c2e, #2d8a4e)',
    display: 'grid', placeItems: 'center', fontSize: '0.85rem', color: '#4ade80',
    boxShadow: '0 4px 12px rgba(74,222,128,0.2)', flexShrink: 0,
  },
  userName: { color: '#b8d4b8', fontSize: '0.82rem', fontWeight: 600, margin: 0 },
  userEmail: { color: '#5a8a5a', fontSize: '0.65rem', margin: 0 },
  logoutBtn: {
    background: 'rgba(248,113,113,0.08)', border: '1px solid rgba(248,113,113,0.15)',
    color: '#f87171', padding: '6px 14px', borderRadius: 8,
    fontSize: '0.72rem', fontWeight: 600, cursor: 'pointer',
    transition: 'all 0.2s', width: '100%', fontFamily: 'inherit',
  },
  teamText: { color: '#4a7a4a', fontSize: '0.6rem', opacity: 0.7, margin: '8px 0 0' },
  phoneBtn: {
    border: '1px dashed rgba(74,222,128,0.2)',
    background: 'transparent', color: '#5a8a5a',
    borderRadius: 12, padding: '10px 14px',
    display: 'flex', alignItems: 'center', gap: 10,
    width: '100%', cursor: 'pointer', fontFamily: 'inherit',
    transition: 'all 0.25s', fontSize: '0.82rem',
  },
}

const Icon = ({ cls, style }) => <i className={cls} style={style}></i>

function Sidebar({ activePage, onPageChange, onConnectPhone, user, onLogout }) {
  const [collapsed, setCollapsed] = useState({})
  const [hoveredItem, setHoveredItem] = useState(null)

  const toggleGroup = (group) => setCollapsed(p => ({ ...p, [group]: !p[group] }))

  return (
    <nav style={sidebarStyles.sidebar}>
      <div style={sidebarStyles.header}>
        <Icon cls="fa-solid fa-leaf" style={sidebarStyles.logoIcon} />
        <h2 style={sidebarStyles.title}>TeaVision</h2>
        <p style={sidebarStyles.subtitle}>Smart Tea Assistant</p>
      </div>

      <div style={sidebarStyles.nav}>
        <button
          style={sidebarStyles.navItem(activePage === 'dashboard')}
          onMouseEnter={(e) => { if (activePage !== 'dashboard') e.currentTarget.style.background = 'rgba(74,222,128,0.06)'; setHoveredItem('dashboard') }}
          onMouseLeave={(e) => { if (activePage !== 'dashboard') e.currentTarget.style.background = 'transparent'; setHoveredItem(null) }}
          onClick={() => onPageChange('dashboard')}
        >
          <Icon cls="fa-solid fa-house" style={{ ...sidebarStyles.navIcon, transform: hoveredItem === 'dashboard' ? 'scale(1.15)' : 'scale(1)' }} />
          <div style={sidebarStyles.navText}>
            <span style={sidebarStyles.navLabel}>Home</span>
            <span style={sidebarStyles.navDesc}>Overview & Quick Actions</span>
          </div>
        </button>

        {SECTIONS.map((section) => (
          <div key={section.group} style={{ marginTop: 2 }}>
            <button
              style={sidebarStyles.groupHeader}
              onClick={() => toggleGroup(section.group)}
              onMouseEnter={(e) => e.currentTarget.style.background = 'rgba(74,222,128,0.04)'}
              onMouseLeave={(e) => e.currentTarget.style.background = 'transparent'}
            >
              <Icon cls={section.icon} style={sidebarStyles.groupIcon} />
              <span style={sidebarStyles.groupLabel}>{section.group}</span>
              <span style={sidebarStyles.groupArrow(collapsed[section.group])}>▾</span>
            </button>

            <div style={{
              ...sidebarStyles.groupItems,
              maxHeight: collapsed[section.group] ? 0 : 400,
              opacity: collapsed[section.group] ? 0 : 1,
              transition: 'max-height 0.35s cubic-bezier(0.22,1,0.36,1), opacity 0.25s',
            }}>
              {section.items.map((item) => (
                <button
                  key={item.id}
                  style={{ ...sidebarStyles.navItem(activePage === item.id), ...sidebarStyles.subItem }}
                  onMouseEnter={(e) => { if (activePage !== item.id) e.currentTarget.style.background = 'rgba(74,222,128,0.06)'; setHoveredItem(item.id) }}
                  onMouseLeave={(e) => { if (activePage !== item.id) e.currentTarget.style.background = 'transparent'; setHoveredItem(null) }}
                  onClick={() => onPageChange(item.id)}
                >
                  <Icon cls={item.icon} style={{ ...sidebarStyles.navIcon, transform: hoveredItem === item.id ? 'scale(1.2) rotate(-8deg)' : 'scale(1)', fontSize: '0.88rem' }} />
                  <div style={sidebarStyles.navText}>
                    <span style={sidebarStyles.navLabel}>{item.label}</span>
                    <span style={sidebarStyles.navDesc}>{item.desc}</span>
                  </div>
                </button>
              ))}
            </div>
          </div>
        ))}

        <div style={{ marginTop: 6 }}>
          <div style={{ ...sidebarStyles.groupHeader, cursor: 'default' }}>
            <Icon cls="fa-solid fa-wrench" style={sidebarStyles.groupIcon} />
            <span style={sidebarStyles.groupLabel}>Tools</span>
          </div>
          <div style={sidebarStyles.groupItems}>
            <button
              style={sidebarStyles.phoneBtn}
              onClick={onConnectPhone}
              onMouseEnter={(e) => { e.currentTarget.style.borderColor = 'rgba(74,222,128,0.4)'; e.currentTarget.style.background = 'rgba(74,222,128,0.04)' }}
              onMouseLeave={(e) => { e.currentTarget.style.borderColor = 'rgba(74,222,128,0.2)'; e.currentTarget.style.background = 'transparent' }}
            >
              <Icon cls="fa-solid fa-mobile-screen" style={{ fontSize: '0.95rem' }} />
              <div style={sidebarStyles.navText}>
                <span style={sidebarStyles.navLabel}>Connect Phone</span>
                <span style={sidebarStyles.navDesc}>Scan QR to capture</span>
              </div>
            </button>
          </div>
        </div>

        <button
          style={sidebarStyles.navItem(activePage === 'contact')}
          onMouseEnter={(e) => { if (activePage !== 'contact') e.currentTarget.style.background = 'rgba(74,222,128,0.06)'; setHoveredItem('contact') }}
          onMouseLeave={(e) => { if (activePage !== 'contact') e.currentTarget.style.background = 'transparent'; setHoveredItem(null) }}
          onClick={() => onPageChange('contact')}
        >
          <Icon cls="fa-solid fa-envelope" style={{ ...sidebarStyles.navIcon, transform: hoveredItem === 'contact' ? 'scale(1.15)' : 'scale(1)' }} />
          <div style={sidebarStyles.navText}>
            <span style={sidebarStyles.navLabel}>Contact Us</span>
            <span style={sidebarStyles.navDesc}>Send us a message</span>
          </div>
        </button>
      </div>

      <div style={sidebarStyles.footer}>
        {user && (
          <Fragment>
            <div style={sidebarStyles.userBox}>
              <div style={sidebarStyles.userAvatar}><Icon cls="fa-solid fa-user" /></div>
              <div style={{ flex: 1, textAlign: 'left' }}>
                <p style={sidebarStyles.userName}>{user.name}</p>
                <p style={sidebarStyles.userEmail}>{user.email}</p>
              </div>
            </div>
            <button
              style={sidebarStyles.logoutBtn}
              onClick={onLogout}
              onMouseEnter={(e) => { e.currentTarget.style.background = 'rgba(248,113,113,0.15)' }}
              onMouseLeave={(e) => { e.currentTarget.style.background = 'rgba(248,113,113,0.08)' }}
            >
              <Icon cls="fa-solid fa-right-from-bracket" style={{ marginRight: 6 }} /> Sign Out
            </button>
          </Fragment>
        )}
        <p style={sidebarStyles.teamText}>Project 25-26J-133 | SLIIT 2025</p>
      </div>
    </nav>
  )
}

export default Sidebar
