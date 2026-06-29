import { useState } from 'react'

const API_URL = 'http://localhost:8000'

const authStyles = {
  page: {
    minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center',
    background: 'linear-gradient(135deg, #061208 0%, #0d2818 40%, #081a0e 100%)',
    padding: 24, position: 'relative', overflow: 'hidden',
  },
  card: {
    background: 'rgba(14,40,24,0.7)', border: '1px solid rgba(74,222,128,0.12)',
    borderRadius: 24, padding: '40px 36px', width: '100%', maxWidth: 420,
    boxShadow: '0 30px 80px rgba(0,0,0,0.5), 0 0 60px rgba(74,222,128,0.05)',
    backdropFilter: 'blur(20px)', WebkitBackdropFilter: 'blur(20px)',
    position: 'relative', zIndex: 2,
    animation: 'authCardIn 0.6s cubic-bezier(0.22,1,0.36,1)',
  },
  header: { textAlign: 'center', marginBottom: 32 },
  logoIcon: { fontSize: '2.8rem', color: '#4ade80', display: 'block', marginBottom: 10, filter: 'drop-shadow(0 8px 24px rgba(74,222,128,0.3))' },
  title: { color: '#4ade80', fontSize: '2rem', margin: 0, fontFamily: "'Playfair Display', Georgia, serif", fontWeight: 800 },
  sub: { color: '#5a8a5a', margin: '6px 0 0', fontSize: '0.85rem', letterSpacing: '1px' },
  formTitle: { color: '#d4e8d4', fontSize: '1.2rem', margin: '0 0 24px', textAlign: 'center', fontFamily: "'Playfair Display', serif", fontWeight: 600 },
  field: { marginBottom: 18 },
  label: { display: 'block', color: '#7aaa7a', fontSize: '0.78rem', marginBottom: 6, fontWeight: 600, letterSpacing: '0.5px' },
  input: {
    width: '100%', padding: '13px 16px', boxSizing: 'border-box',
    background: 'rgba(6,18,8,0.6)', border: '1px solid rgba(74,222,128,0.12)',
    borderRadius: 12, color: '#d4e8d4', fontSize: '0.92rem',
    outline: 'none', transition: 'all 0.3s', fontFamily: 'inherit',
  },
  error: {
    background: 'rgba(248,113,113,0.08)', border: '1px solid rgba(248,113,113,0.2)',
    color: '#f87171', padding: '10px 16px', borderRadius: 10, fontSize: '0.82rem',
    marginBottom: 16, textAlign: 'center',
  },
  btn: {
    width: '100%', padding: '14px', boxSizing: 'border-box',
    background: 'linear-gradient(135deg, #22c55e, #4ade80)',
    color: '#061208', border: 'none', borderRadius: 12,
    fontSize: '0.95rem', fontWeight: 700, cursor: 'pointer',
    transition: 'all 0.3s cubic-bezier(0.22,1,0.36,1)',
    fontFamily: 'inherit',
    boxShadow: '0 8px 24px rgba(74,222,128,0.25)',
  },
  toggle: { textAlign: 'center', marginTop: 24 },
  toggleText: { color: '#5a8a5a', fontSize: '0.85rem', margin: 0 },
  toggleBtn: {
    background: 'none', border: 'none', color: '#4ade80',
    fontSize: '0.85rem', cursor: 'pointer', textDecoration: 'underline',
    padding: 0, fontFamily: 'inherit', fontWeight: 600,
  },
  orb1: {
    position: 'absolute', width: 400, height: 400, borderRadius: '50%',
    background: 'radial-gradient(circle, rgba(74,222,128,0.08), transparent 70%)',
    top: '-10%', right: '-10%', pointerEvents: 'none',
    animation: 'orbFloat 8s ease-in-out infinite',
  },
  orb2: {
    position: 'absolute', width: 300, height: 300, borderRadius: '50%',
    background: 'radial-gradient(circle, rgba(212,168,67,0.06), transparent 70%)',
    bottom: '-5%', left: '-5%', pointerEvents: 'none',
    animation: 'orbFloat 10s ease-in-out infinite reverse',
  },
}

function AuthPage({ onLogin }) {
  const [isSignup, setIsSignup] = useState(false)
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    if (!email || !password) { setError('Please fill in all fields'); return }
    if (isSignup && !name) { setError('Please enter your name'); return }
    setLoading(true)

    const endpoint = isSignup ? '/auth/signup' : '/auth/login'
    const body = isSignup ? { name, email, password } : { email, password }

    try {
      const res = await fetch(`${API_URL}${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      const data = await res.json()
      if (!res.ok) {
        const detail = data.detail
        setError(
          typeof detail === 'string' ? detail
          : Array.isArray(detail) ? detail.map(e => e.msg).join(', ')
          : 'Something went wrong'
        )
        setLoading(false)
        return
      }
      localStorage.setItem('token', data.token)
      localStorage.setItem('user', JSON.stringify(data.user))
      onLogin(data.user)
    } catch (err) {
      setError('Cannot connect to server')
    } finally {
      setLoading(false)
    }
  }

  const focusStyle = (e) => { e.target.style.borderColor = 'rgba(74,222,128,0.4)'; e.target.style.boxShadow = '0 0 0 3px rgba(74,222,128,0.08)' }
  const blurStyle = (e) => { e.target.style.borderColor = 'rgba(74,222,128,0.12)'; e.target.style.boxShadow = 'none' }

  return (
    <div style={authStyles.page}>
      <div style={authStyles.orb1}></div>
      <div style={authStyles.orb2}></div>

      <style>{`
        @keyframes authCardIn {
          from { opacity: 0; transform: translateY(30px) scale(0.96); }
          to { opacity: 1; transform: translateY(0) scale(1); }
        }
        @keyframes orbFloat {
          0%, 100% { transform: translate(0, 0) scale(1); }
          50% { transform: translate(20px, -20px) scale(1.05); }
        }
        @keyframes leafDrift {
          0% { transform: translateY(-20px) rotate(0deg); opacity: 0; }
          10% { opacity: 0.3; }
          90% { opacity: 0.3; }
          100% { transform: translateY(100vh) rotate(360deg); opacity: 0; }
        }
      `}</style>

      {Array.from({ length: 10 }).map((_, i) => (
        <i key={i} className="fa-solid fa-leaf" style={{
          position: 'absolute',
          left: `${8 + Math.random() * 84}%`,
          top: '-20px',
          fontSize: `${8 + Math.random() * 12}px`,
          color: '#4ade80',
          opacity: 0,
          animation: `leafDrift ${8 + Math.random() * 8}s ${Math.random() * 6}s linear infinite`,
          pointerEvents: 'none', zIndex: 1,
        }}></i>
      ))}

      <div style={authStyles.card}>
        <div style={authStyles.header}>
          <i className="fa-solid fa-leaf" style={authStyles.logoIcon}></i>
          <h1 style={authStyles.title}>TeaVision</h1>
          <p style={authStyles.sub}>Smart Tea Estate Assistant</p>
        </div>

        <form onSubmit={handleSubmit}>
          <h2 style={authStyles.formTitle}>{isSignup ? 'Create Account' : 'Welcome Back'}</h2>

          {isSignup && (
            <div style={authStyles.field}>
              <label style={authStyles.label}>Name</label>
              <input style={authStyles.input} type="text" value={name} onChange={e => setName(e.target.value)}
                placeholder="Your full name" onFocus={focusStyle} onBlur={blurStyle} />
            </div>
          )}

          <div style={authStyles.field}>
            <label style={authStyles.label}>Email</label>
            <input style={authStyles.input} type="email" value={email} onChange={e => setEmail(e.target.value)}
              placeholder="you@example.com" onFocus={focusStyle} onBlur={blurStyle} />
          </div>

          <div style={authStyles.field}>
            <label style={authStyles.label}>Password</label>
            <input style={authStyles.input} type="password" value={password} onChange={e => setPassword(e.target.value)}
              placeholder="Enter password" onFocus={focusStyle} onBlur={blurStyle} />
          </div>

          {error && <div style={authStyles.error}>{error}</div>}

          <button type="submit" style={authStyles.btn} disabled={loading}
            onMouseEnter={e => { e.currentTarget.style.transform = 'translateY(-2px)'; e.currentTarget.style.boxShadow = '0 12px 32px rgba(74,222,128,0.35)' }}
            onMouseLeave={e => { e.currentTarget.style.transform = 'translateY(0)'; e.currentTarget.style.boxShadow = '0 8px 24px rgba(74,222,128,0.25)' }}
          >
            {loading ? 'Please wait...' : isSignup ? 'Sign Up' : 'Log In'}
          </button>
        </form>

        <div style={authStyles.toggle}>
          <p style={authStyles.toggleText}>
            {isSignup ? 'Already have an account? ' : "Don't have an account? "}
            <button style={authStyles.toggleBtn} onClick={() => { setIsSignup(!isSignup); setError('') }}>
              {isSignup ? 'Log In' : 'Sign Up'}
            </button>
          </p>
        </div>
      </div>
    </div>
  )
}

export default AuthPage
