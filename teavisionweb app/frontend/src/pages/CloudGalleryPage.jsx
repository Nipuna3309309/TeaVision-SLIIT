import { useState, useEffect } from 'react'
import { getLogbookEntries, getTeaLeafEntries } from '../services/api'
import './CloudGalleryPage.css'

function CloudGalleryPage() {
  const [activeTab, setActiveTab] = useState('logbook')
  const [logbookEntries, setLogbookEntries] = useState([])
  const [teaLeafEntries, setTeaLeafEntries] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selectedImage, setSelectedImage] = useState(null)

  useEffect(() => {
    fetchData()
  }, [])

  async function fetchData() {
    setLoading(true)
    setError('')
    try {
      const [logbooks, leaves] = await Promise.all([
        getLogbookEntries(),
        getTeaLeafEntries(),
      ])
      setLogbookEntries(logbooks)
      setTeaLeafEntries(leaves)
    } catch (err) {
      setError('Failed to fetch cloud data. Check API credentials.')
    }
    setLoading(false)
  }

  function formatDate(timestamp) {
    if (!timestamp) return '—'
    return new Date(timestamp).toLocaleDateString('en-GB', {
      day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit'
    })
  }

  return (
    <div className="cloud-gallery">
      <div className="cloud-gallery-header">
        <h1><i className="fa-solid fa-cloud"></i> Cloud Gallery</h1>
        <p>View uploaded logbook scans and tea leaf images from the mobile app</p>
      </div>

      <div className="cloud-tabs">
        <button
          className={`cloud-tab ${activeTab === 'logbook' ? 'active' : ''}`}
          onClick={() => setActiveTab('logbook')}
        >
          <i className="fa-solid fa-book"></i> Logbook Scans ({logbookEntries.length})
        </button>
        <button
          className={`cloud-tab ${activeTab === 'leaves' ? 'active' : ''}`}
          onClick={() => setActiveTab('leaves')}
        >
          <i className="fa-solid fa-leaf"></i> Tea Leaves ({teaLeafEntries.length})
        </button>
        <button className="cloud-refresh" onClick={fetchData} disabled={loading}>
          <i className={`fa-solid fa-arrows-rotate ${loading ? 'spinning' : ''}`}></i> Refresh
        </button>
      </div>

      {error && <div className="cloud-error">{error}</div>}

      {loading ? (
        <div className="cloud-loading">
          <div className="cloud-spinner"></div>
          <p>Loading cloud data...</p>
        </div>
      ) : activeTab === 'logbook' ? (
        <div className="cloud-grid">
          {logbookEntries.length === 0 ? (
            <div className="cloud-empty">
              <i className="fa-solid fa-cloud-arrow-up"></i>
              <p>No logbook uploads yet. Use the mobile app to scan and upload.</p>
            </div>
          ) : logbookEntries.map((entry, idx) => (
            <div key={idx} className="cloud-card">
              <div className="cloud-card-image" onClick={() => setSelectedImage(entry.imageUrls?.[0])}>
                {entry.imageUrls?.[0] ? (
                  <img src={entry.imageUrls[0]} alt="Logbook scan" />
                ) : (
                  <div className="cloud-card-placeholder"><i className="fa-solid fa-image"></i></div>
                )}
              </div>
              <div className="cloud-card-info">
                <div className="cloud-card-meta">
                  <span className="cloud-badge">{entry.division || '—'}</span>
                  <span className="cloud-badge secondary">{entry.estate || '—'}</span>
                </div>
                <div className="cloud-card-dates">
                  <span><strong>Period:</strong> {entry.dateFrom} — {entry.dateTo}</span>
                </div>
                {entry.notes && <p className="cloud-card-notes">{entry.notes}</p>}
                <span className="cloud-card-time">{formatDate(entry.uploadedAt)}</span>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="cloud-grid">
          {teaLeafEntries.length === 0 ? (
            <div className="cloud-empty">
              <i className="fa-solid fa-cloud-arrow-up"></i>
              <p>No tea leaf uploads yet. Use the mobile app to capture and upload.</p>
            </div>
          ) : teaLeafEntries.map((entry, idx) => (
            <div key={idx} className="cloud-card leaf-card">
              <div className="cloud-card-images">
                {(entry.imageUrls || []).map((url, i) => (
                  <img
                    key={i}
                    src={url}
                    alt={`Tea leaf ${i + 1}`}
                    className="leaf-thumb"
                    onClick={() => setSelectedImage(url)}
                  />
                ))}
              </div>
              <div className="cloud-card-info">
                <div className="cloud-card-meta">
                  <span className="cloud-badge">{entry.division || '—'}</span>
                  <span className="cloud-badge secondary">{entry.estate || '—'}</span>
                  <span className="cloud-badge grade">{entry.grade || '—'}</span>
                </div>
                <div className="cloud-card-details">
                  <span><strong>Field:</strong> {entry.fieldId || '—'}</span>
                  <span><strong>Date:</strong> {entry.capturedDate || '—'}</span>
                </div>
                {entry.notes && <p className="cloud-card-notes">{entry.notes}</p>}
                <span className="cloud-card-time">{formatDate(entry.uploadedAt)}</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Lightbox */}
      {selectedImage && (
        <div className="cloud-lightbox" onClick={() => setSelectedImage(null)}>
          <img src={selectedImage} alt="Full view" />
          <button className="lightbox-close" onClick={() => setSelectedImage(null)}>
            <i className="fa-solid fa-xmark"></i>
          </button>
        </div>
      )}
    </div>
  )
}

export default CloudGalleryPage
