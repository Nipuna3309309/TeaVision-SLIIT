import { useState } from 'react'
import emailjs from '@emailjs/browser'

// ── EmailJS Config ──────────────────────────────────────────
// 1. Go to https://www.emailjs.com → Sign up (free)
// 2. Email Services → Add Service → Gmail → connect your Gmail
// 3. Email Templates → Create New Template with these variables:
//    {{from_name}}, {{from_email}}, {{subject}}, {{message}}
// 4. Paste your IDs below:
const EMAILJS_SERVICE_ID = 'service_5a4rbzm'
const EMAILJS_TEMPLATE_ID = 'template_u2mzov4'
const EMAILJS_PUBLIC_KEY = 'sdUb9nObomp06BX2a'
// ─────────────────────────────────────────────────────────────

const styles = {
  container: {
    maxWidth: 700,
    margin: '0 auto',
    padding: '40px 24px',
  },
  header: {
    textAlign: 'center',
    marginBottom: 40,
  },
  title: {
    fontSize: '2rem',
    fontWeight: 800,
    color: '#1a2e1a',
    margin: 0,
  },
  subtitle: {
    color: '#5a7a5a',
    fontSize: '0.95rem',
    marginTop: 8,
  },
  card: {
    background: '#fff',
    borderRadius: 16,
    padding: '36px 32px',
    boxShadow: '0 4px 24px rgba(0,0,0,0.06)',
    border: '1px solid rgba(74,222,128,0.12)',
  },
  formGroup: {
    marginBottom: 20,
  },
  label: {
    display: 'block',
    fontSize: '0.85rem',
    fontWeight: 600,
    color: '#2d4a2d',
    marginBottom: 6,
  },
  input: {
    width: '100%',
    padding: '12px 16px',
    borderRadius: 10,
    border: '1px solid #d4e5d4',
    fontSize: '0.9rem',
    fontFamily: 'inherit',
    transition: 'border-color 0.2s, box-shadow 0.2s',
    outline: 'none',
    boxSizing: 'border-box',
  },
  textarea: {
    width: '100%',
    padding: '12px 16px',
    borderRadius: 10,
    border: '1px solid #d4e5d4',
    fontSize: '0.9rem',
    fontFamily: 'inherit',
    transition: 'border-color 0.2s, box-shadow 0.2s',
    outline: 'none',
    minHeight: 140,
    resize: 'vertical',
    boxSizing: 'border-box',
  },
  submitBtn: {
    width: '100%',
    padding: '14px 24px',
    borderRadius: 12,
    border: 'none',
    background: 'linear-gradient(135deg, #1a5c2e, #2d8a4e)',
    color: '#fff',
    fontSize: '1rem',
    fontWeight: 700,
    cursor: 'pointer',
    transition: 'all 0.3s',
    fontFamily: 'inherit',
    marginTop: 10,
    boxShadow: '0 4px 16px rgba(45,138,78,0.3)',
  },
  submitBtnDisabled: {
    opacity: 0.6,
    cursor: 'not-allowed',
  },
  successMsg: {
    textAlign: 'center',
    padding: '20px',
    background: 'rgba(74,222,128,0.08)',
    borderRadius: 12,
    border: '1px solid rgba(74,222,128,0.2)',
    marginTop: 20,
  },
  successIcon: {
    fontSize: '2.5rem',
    color: '#4ade80',
    marginBottom: 10,
  },
  successText: {
    color: '#1a5c2e',
    fontWeight: 600,
    fontSize: '1rem',
    margin: 0,
  },
  successSub: {
    color: '#5a8a5a',
    fontSize: '0.85rem',
    marginTop: 6,
  },
  errorMsg: {
    textAlign: 'center',
    padding: '12px 16px',
    background: 'rgba(248,113,113,0.08)',
    borderRadius: 10,
    border: '1px solid rgba(248,113,113,0.2)',
    color: '#dc2626',
    fontSize: '0.85rem',
    marginTop: 16,
  },
  infoBox: {
    display: 'flex',
    gap: 16,
    marginTop: 30,
    padding: '20px',
    background: 'rgba(74,222,128,0.04)',
    borderRadius: 12,
    border: '1px solid rgba(74,222,128,0.1)',
  },
  infoItem: {
    flex: 1,
    textAlign: 'center',
  },
  infoIcon: {
    fontSize: '1.3rem',
    color: '#4ade80',
    marginBottom: 6,
  },
  infoLabel: {
    fontSize: '0.75rem',
    color: '#5a8a5a',
    margin: 0,
  },
  infoValue: {
    fontSize: '0.85rem',
    color: '#1a5c2e',
    fontWeight: 600,
    margin: '4px 0 0',
  },
}

function ContactUsPage() {
  const [formData, setFormData] = useState({
    name: '',
    email: '',
    subject: '',
    message: '',
  })
  const [sending, setSending] = useState(false)
  const [success, setSuccess] = useState(false)
  const [error, setError] = useState('')

  const handleChange = (e) => {
    setFormData(prev => ({ ...prev, [e.target.name]: e.target.value }))
    setError('')
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!formData.name || !formData.email || !formData.subject || !formData.message) {
      setError('Please fill in all fields.')
      return
    }

    setSending(true)
    setError('')

    try {
      await emailjs.send(
        EMAILJS_SERVICE_ID,
        EMAILJS_TEMPLATE_ID,
        {
          from_name: formData.name,
          from_email: formData.email,
          subject: formData.subject,
          message: formData.message,
        },
        EMAILJS_PUBLIC_KEY
      )
      setSuccess(true)
      setFormData({ name: '', email: '', subject: '', message: '' })
    } catch (err) {
      console.error('EmailJS error:', err)
      setError('Failed to send message. Please try again.')
    } finally {
      setSending(false)
    }
  }

  if (success) {
    return (
      <div style={styles.container}>
        <div style={styles.card}>
          <div style={styles.successMsg}>
            <div style={styles.successIcon}>
              <i className="fa-solid fa-circle-check"></i>
            </div>
            <p style={styles.successText}>Message Sent Successfully!</p>
            <p style={styles.successSub}>
              Thank you for reaching out. We'll get back to you within 24 hours.
            </p>
          </div>
          <button
            style={{ ...styles.submitBtn, marginTop: 24 }}
            onClick={() => setSuccess(false)}
            onMouseEnter={(e) => { e.currentTarget.style.transform = 'translateY(-2px)'; e.currentTarget.style.boxShadow = '0 6px 20px rgba(45,138,78,0.4)' }}
            onMouseLeave={(e) => { e.currentTarget.style.transform = 'translateY(0)'; e.currentTarget.style.boxShadow = '0 4px 16px rgba(45,138,78,0.3)' }}
          >
            Send Another Message
          </button>
        </div>
      </div>
    )
  }

  return (
    <div style={styles.container}>
      <div style={styles.header}>
        <h1 style={styles.title}>Contact Us</h1>
        <p style={styles.subtitle}>
          Have questions or feedback? We'd love to hear from you.
        </p>
      </div>

      <div style={styles.card}>
        <form onSubmit={handleSubmit}>
          <div style={styles.formGroup}>
            <label style={styles.label}>Your Name</label>
            <input
              style={styles.input}
              type="text"
              name="name"
              placeholder="Enter your full name"
              value={formData.name}
              onChange={handleChange}
              onFocus={(e) => { e.target.style.borderColor = '#4ade80'; e.target.style.boxShadow = '0 0 0 3px rgba(74,222,128,0.1)' }}
              onBlur={(e) => { e.target.style.borderColor = '#d4e5d4'; e.target.style.boxShadow = 'none' }}
            />
          </div>

          <div style={styles.formGroup}>
            <label style={styles.label}>Email Address</label>
            <input
              style={styles.input}
              type="email"
              name="email"
              placeholder="your.email@example.com"
              value={formData.email}
              onChange={handleChange}
              onFocus={(e) => { e.target.style.borderColor = '#4ade80'; e.target.style.boxShadow = '0 0 0 3px rgba(74,222,128,0.1)' }}
              onBlur={(e) => { e.target.style.borderColor = '#d4e5d4'; e.target.style.boxShadow = 'none' }}
            />
          </div>

          <div style={styles.formGroup}>
            <label style={styles.label}>Subject</label>
            <input
              style={styles.input}
              type="text"
              name="subject"
              placeholder="What is this about?"
              value={formData.subject}
              onChange={handleChange}
              onFocus={(e) => { e.target.style.borderColor = '#4ade80'; e.target.style.boxShadow = '0 0 0 3px rgba(74,222,128,0.1)' }}
              onBlur={(e) => { e.target.style.borderColor = '#d4e5d4'; e.target.style.boxShadow = 'none' }}
            />
          </div>

          <div style={styles.formGroup}>
            <label style={styles.label}>Message</label>
            <textarea
              style={styles.textarea}
              name="message"
              placeholder="Write your message here..."
              value={formData.message}
              onChange={handleChange}
              onFocus={(e) => { e.target.style.borderColor = '#4ade80'; e.target.style.boxShadow = '0 0 0 3px rgba(74,222,128,0.1)' }}
              onBlur={(e) => { e.target.style.borderColor = '#d4e5d4'; e.target.style.boxShadow = 'none' }}
            />
          </div>

          {error && <div style={styles.errorMsg}>{error}</div>}

          <button
            type="submit"
            style={{ ...styles.submitBtn, ...(sending ? styles.submitBtnDisabled : {}) }}
            disabled={sending}
            onMouseEnter={(e) => { if (!sending) { e.currentTarget.style.transform = 'translateY(-2px)'; e.currentTarget.style.boxShadow = '0 6px 20px rgba(45,138,78,0.4)' } }}
            onMouseLeave={(e) => { e.currentTarget.style.transform = 'translateY(0)'; e.currentTarget.style.boxShadow = '0 4px 16px rgba(45,138,78,0.3)' }}
          >
            {sending ? (
              <><i className="fa-solid fa-spinner fa-spin" style={{ marginRight: 8 }}></i>Sending...</>
            ) : (
              <><i className="fa-solid fa-paper-plane" style={{ marginRight: 8 }}></i>Send Message</>
            )}
          </button>
        </form>

        <div style={styles.infoBox}>
          <div style={styles.infoItem}>
            <div style={styles.infoIcon}><i className="fa-solid fa-envelope"></i></div>
            <p style={styles.infoLabel}>Email</p>
            <p style={styles.infoValue}>nipunaabeysekara2001@gmail.com</p>
          </div>
          <div style={styles.infoItem}>
            <div style={styles.infoIcon}><i className="fa-solid fa-clock"></i></div>
            <p style={styles.infoLabel}>Response Time</p>
            <p style={styles.infoValue}>Within 24 hours</p>
          </div>
          <div style={styles.infoItem}>
            <div style={styles.infoIcon}><i className="fa-solid fa-graduation-cap"></i></div>
            <p style={styles.infoLabel}>Project</p>
            <p style={styles.infoValue}>SLIIT 25-26J-133</p>
          </div>
        </div>
      </div>
    </div>
  )
}

export default ContactUsPage
