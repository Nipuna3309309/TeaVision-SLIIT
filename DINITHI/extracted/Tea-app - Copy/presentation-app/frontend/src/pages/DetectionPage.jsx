import { useState, useRef, useEffect } from 'react'
import ModelSelector from '../components/ModelSelector'
import './DetectionPage.css'

const API_BASE = window.location.hostname === 'localhost'
  ? 'http://localhost:8000'
  : `http://${window.location.hostname}:8000`

const CLASS_COLORS = {
  'Coarse_pluck': '#FFA500',
  'Damage_Spot': '#FF0000',
  'Damaged_Leaf': '#C80000',
  'Fresh_Bud_1': '#00FF00',
  'Fresh_Bud_2': '#00C800',
  'Old_Leaf': '#FFFF00',
  'stems': '#FF00FF'
}

const QUALITY_LABELS = {
  good: { label: 'Good (Fresh Buds)', color: '#4CAF50' },
  moderate: { label: 'Moderate', color: '#FF9800' },
  poor: { label: 'Poor (Damaged)', color: '#F44336' }
}

const LIGHT_LEVELS = {
  too_dark: { icon: '🌑', bg: '#ffebee' },
  poor: { icon: '🌙', bg: '#fff3e0' },
  good: { icon: '☀️', bg: '#e8f5e9' },
  bright: { icon: '🌤️', bg: '#f1f8e9' },
  too_bright: { icon: '🔆', bg: '#ffebee' },
}

function DetectionPage() {
  const [selectedFile, setSelectedFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState(null)
  const [confidence, setConfidence] = useState(0.20)
  const [useSahi, setUseSahi] = useState(false)
  const [selectedModel, setSelectedModel] = useState('teanet_pro')
  const [yoloModels, setYoloModels] = useState([])
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [teavisionMeta, setTeavisionMeta] = useState(null)
  // Environment analysis
  const [envAnalysis, setEnvAnalysis] = useState(null)
  const [envLoading, setEnvLoading] = useState(false)
  const [cameraDistance, setCameraDistance] = useState('')
  const [manualLight, setManualLight] = useState('')
  const [showManualInputs, setShowManualInputs] = useState(false)
  const fileInputRef = useRef(null)
  const cameraInputRef = useRef(null)

  // Track the last phone image timestamp to detect new uploads
  const lastPhoneTimestamp = useRef(0)

  useEffect(() => {
    fetch(`${API_BASE}/models`)
      .then(r => r.json())
      .then(data => setYoloModels(data.yolo_models || []))
      .catch(() => {})
  }, [])

  // Auto-poll for new phone images every 3 seconds
  useEffect(() => {
    const interval = setInterval(async () => {
      try {
        const res = await fetch(`${API_BASE}/mobile/latest`)
        const data = await res.json()
        if (data.available && data.timestamp > lastPhoneTimestamp.current) {
          lastPhoneTimestamp.current = data.timestamp
          const byteStr = atob(data.image)
          const bytes = new Uint8Array(byteStr.length)
          for (let i = 0; i < byteStr.length; i++) bytes[i] = byteStr.charCodeAt(i)
          const blob = new Blob([bytes], { type: 'image/jpeg' })
          const file = new File([blob], data.filename || 'phone_capture.jpg', { type: 'image/jpeg' })
          setSelectedFile(file)
          setPreviewUrl(URL.createObjectURL(blob))
          setResult(null)
          setError(null)
          setTeavisionMeta(data.metadata || null)
          analyzeEnvironment(file, cameraDistance)
        }
      } catch {
        // Ignore polling errors
      }
    }, 3000)
    return () => clearInterval(interval)
  }, [cameraDistance])

  // Auto-analyze environment when a file is selected
  const analyzeEnvironment = async (file, distance) => {
    setEnvLoading(true)
    try {
      const formData = new FormData()
      formData.append('file', file)
      if (distance && parseFloat(distance) > 0) {
        formData.append('camera_distance', parseFloat(distance))
      }
      const res = await fetch(`${API_BASE}/analyze-environment`, {
        method: 'POST',
        body: formData
      })
      const data = await res.json()
      setEnvAnalysis(data)
    } catch {
      // Don't block the user if env analysis fails
      setEnvAnalysis(null)
    }
    setEnvLoading(false)
  }

  const handleFileSelect = (e) => {
    const file = e.target.files[0]
    if (file) {
      setSelectedFile(file)
      setPreviewUrl(URL.createObjectURL(file))
      setResult(null)
      setError(null)
      setTeavisionMeta(null)
      setEnvAnalysis(null)
      analyzeEnvironment(file, cameraDistance)
    }
  }

  const handleCameraCapture = (e) => {
    const file = e.target.files[0]
    if (file) {
      setSelectedFile(file)
      setPreviewUrl(URL.createObjectURL(file))
      setResult(null)
      setError(null)
      setTeavisionMeta(null)
      setEnvAnalysis(null)
      analyzeEnvironment(file, cameraDistance)

      // Also auto-upload to backend for desktop sync
      const formData = new FormData()
      formData.append('file', file)
      fetch(`${API_BASE}/mobile/upload`, { method: 'POST', body: formData }).catch(() => {})
    }
  }

  const handleDrop = (e) => {
    e.preventDefault()
    const file = e.dataTransfer.files[0]
    if (file && file.type.startsWith('image/')) {
      setSelectedFile(file)
      setPreviewUrl(URL.createObjectURL(file))
      setResult(null)
      setError(null)
      setTeavisionMeta(null)
      setEnvAnalysis(null)
      analyzeEnvironment(file, cameraDistance)
    }
  }

  const handleDistanceChange = (val) => {
    setCameraDistance(val)
    // Re-analyze with new distance if we have a file
    if (selectedFile && val && parseFloat(val) > 0) {
      analyzeEnvironment(selectedFile, val)
    }
  }

  const handleDetect = async () => {
    if (!selectedFile) return

    setLoading(true)
    setError(null)

    const formData = new FormData()
    formData.append('file', selectedFile)
    formData.append('confidence', confidence)
    formData.append('use_sahi', useSahi)
    formData.append('model', selectedModel)

    try {
      const res = await fetch(`${API_BASE}/detect`, {
        method: 'POST',
        body: formData
      })
      const data = await res.json()
      setResult(data)
    } catch (err) {
      setError('Detection failed. Make sure the backend is running on port 8000.')
    }
    setLoading(false)
  }

  const handleReset = () => {
    setSelectedFile(null)
    setPreviewUrl(null)
    setResult(null)
    setError(null)
    setTeavisionMeta(null)
    setEnvAnalysis(null)
    if (fileInputRef.current) fileInputRef.current.value = ''
    if (cameraInputRef.current) cameraInputRef.current.value = ''
  }

  const handleLoadFromPhone = async () => {
    try {
      const res = await fetch(`${API_BASE}/mobile/latest`)
      const data = await res.json()
      if (!data.available) {
        setError('No image from phone yet. Use TeaVision app or scan the QR code first.')
        return
      }
      const byteStr = atob(data.image)
      const bytes = new Uint8Array(byteStr.length)
      for (let i = 0; i < byteStr.length; i++) bytes[i] = byteStr.charCodeAt(i)
      const blob = new Blob([bytes], { type: 'image/jpeg' })
      const file = new File([blob], data.filename || 'phone_capture.jpg', { type: 'image/jpeg' })
      setSelectedFile(file)
      setPreviewUrl(URL.createObjectURL(blob))
      setResult(null)
      setError(null)
      setTeavisionMeta(data.metadata || null)
      analyzeEnvironment(file, cameraDistance)
    } catch {
      setError('Could not load phone image. Check backend connection.')
    }
  }

  const getGradeStyle = (grade) => {
    if (!grade || grade === 'N/A') return { bg: '#9E9E9E' }
    if (grade.startsWith('A')) return { bg: '#4CAF50' }
    if (grade.startsWith('B')) return { bg: '#8BC34A' }
    if (grade.startsWith('C')) return { bg: '#FF9800' }
    return { bg: '#F44336' }
  }

  // Get effective light info (manual override or auto)
  const getLightInfo = () => {
    if (manualLight) {
      const manualMap = {
        'too_dark': { level: 'too_dark', label: 'Too Dark (Manual)', color: '#F44336', tip: 'You indicated low light conditions.' },
        'poor': { level: 'poor', label: 'Poor Lighting (Manual)', color: '#FF9800', tip: 'You indicated dim conditions.' },
        'good': { level: 'good', label: 'Good Lighting (Manual)', color: '#4CAF50', tip: 'Good conditions for analysis.' },
        'bright': { level: 'bright', label: 'Bright (Manual)', color: '#8BC34A', tip: 'Bright conditions.' },
        'too_bright': { level: 'too_bright', label: 'Too Bright (Manual)', color: '#F44336', tip: 'You indicated overexposed conditions.' },
      }
      return manualMap[manualLight] || null
    }
    return envAnalysis?.light || null
  }

  const lightInfo = getLightInfo()
  const lightMeta = lightInfo ? LIGHT_LEVELS[lightInfo.level] || LIGHT_LEVELS.good : null

  return (
    <div className="detection-page">
      <div className="dp-header">
        <h1>Tea Leaf Detection</h1>
        <p>YOLOv8 + SAHI Object Detection for Tea Quality Analysis</p>
      </div>

      <div className="dp-controls-row">
        {/* Upload Area */}
        <div className="dp-upload-section">
          <div
            className="dp-upload-area"
            onClick={() => fileInputRef.current.click()}
            onDrop={handleDrop}
            onDragOver={(e) => e.preventDefault()}
          >
            {previewUrl ? (
              <img src={previewUrl} alt="Preview" className="dp-upload-preview" />
            ) : (
              <div className="dp-upload-placeholder">
                <span className="dp-upload-icon">📷</span>
                <p className="dp-upload-text">Click or drag to upload</p>
                <p className="dp-upload-hint">JPG, JPEG, PNG supported</p>
              </div>
            )}
            <input
              ref={fileInputRef}
              type="file"
              accept=".jpg,.jpeg,.png"
              onChange={handleFileSelect}
              hidden
            />
          </div>
          {/* Camera Capture Button */}
          <div className="dp-capture-buttons">
            <button className="dp-camera-btn" onClick={() => cameraInputRef.current.click()}>
              📸 Take Photo
            </button>
            <input
              ref={cameraInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              onChange={handleCameraCapture}
              hidden
            />
            <button className="dp-phone-button" onClick={handleLoadFromPhone}>
              📱 From Phone
            </button>
          </div>
        </div>

        {/* Settings Panel */}
        <div className="dp-settings-panel">
          <h3>Detection Settings</h3>

          <ModelSelector
            models={yoloModels}
            selectedModel={selectedModel}
            onSelect={setSelectedModel}
            label="Detection Model"
          />

          <div className="dp-setting">
            <label>Confidence Threshold: <strong>{confidence.toFixed(2)}</strong></label>
            <input
              type="range"
              min="0.10"
              max="0.90"
              step="0.05"
              value={confidence}
              onChange={(e) => setConfidence(parseFloat(e.target.value))}
              className="dp-slider"
            />
            <div className="dp-slider-labels">
              <span>0.10 (Sensitive)</span>
              <span>0.90 (Strict)</span>
            </div>
          </div>

          <div className="dp-setting">
            <label className="dp-checkbox-label">
              <input
                type="checkbox"
                checked={useSahi}
                onChange={(e) => setUseSahi(e.target.checked)}
              />
              <span>Use SAHI (better for small objects)</span>
            </label>
          </div>

          <div className="dp-button-row">
            <button
              className="dp-detect-button"
              onClick={handleDetect}
              disabled={!selectedFile || loading}
            >
              {loading ? (
                <span className="dp-spinner">Detecting...</span>
              ) : (
                'Detect'
              )}
            </button>
            {selectedFile && (
              <button className="dp-reset-button" onClick={handleReset}>
                Reset
              </button>
            )}
          </div>

          {/* Manual Override Toggle */}
          <div className="dp-manual-toggle">
            <button
              className={`dp-toggle-btn ${showManualInputs ? 'active' : ''}`}
              onClick={() => setShowManualInputs(!showManualInputs)}
            >
              {showManualInputs ? 'Hide Manual Inputs' : 'Manual Light & Distance'}
            </button>
          </div>

          {showManualInputs && (
            <div className="dp-manual-inputs">
              <div className="dp-manual-field">
                <label>Camera Distance (cm)</label>
                <input
                  type="number"
                  min="1"
                  max="200"
                  placeholder="e.g. 30"
                  value={cameraDistance}
                  onChange={(e) => handleDistanceChange(e.target.value)}
                  className="dp-input"
                />
                <span className="dp-input-hint">Distance from camera to leaves</span>
              </div>
              <div className="dp-manual-field">
                <label>Light Condition (Override)</label>
                <select
                  value={manualLight}
                  onChange={(e) => setManualLight(e.target.value)}
                  className="dp-select"
                >
                  <option value="">Auto-detect</option>
                  <option value="too_dark">Too Dark</option>
                  <option value="poor">Poor / Dim</option>
                  <option value="good">Good</option>
                  <option value="bright">Bright</option>
                  <option value="too_bright">Too Bright / Overexposed</option>
                </select>
              </div>
            </div>
          )}

          {/* Class Legend */}
          <div className="dp-legend">
            <h4>Detection Classes</h4>
            <div className="dp-legend-items">
              {Object.entries(CLASS_COLORS).map(([cls, color]) => (
                <div key={cls} className="dp-legend-item">
                  <span className="dp-legend-dot" style={{ backgroundColor: color }} />
                  <span>{cls.replace(/_/g, ' ')}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {error && <div className="dp-error">{error}</div>}

      {/* Environment Analysis Card */}
      {(envAnalysis || envLoading) && (
        <div className="dp-env-card">
          <div className="dp-env-header">
            <span className="dp-env-title">Environment Analysis</span>
            {envLoading && <span className="dp-env-loading">Analyzing...</span>}
          </div>

          {envAnalysis && (
            <div className="dp-env-content">
              {/* Light Meter */}
              <div className="dp-env-section">
                <h4>Lighting Condition</h4>
                <div className="dp-light-meter" style={{ background: lightMeta?.bg || '#f5f5f5' }}>
                  <div className="dp-light-icon">{lightMeta?.icon || '💡'}</div>
                  <div className="dp-light-info">
                    <span className="dp-light-label" style={{ color: lightInfo?.color }}>
                      {lightInfo?.label || 'Unknown'}
                    </span>
                    <span className="dp-light-tip">{lightInfo?.tip}</span>
                  </div>
                  <div className="dp-light-value">
                    <span className="dp-light-pct">{envAnalysis.light.brightness_pct}%</span>
                    <span className="dp-light-sub">Brightness</span>
                  </div>
                </div>
                {/* Brightness Bar */}
                <div className="dp-brightness-bar-wrap">
                  <div className="dp-brightness-bar">
                    <div
                      className="dp-brightness-fill"
                      style={{ width: `${envAnalysis.light.brightness_pct}%` }}
                    />
                    <div
                      className="dp-brightness-marker"
                      style={{ left: `${envAnalysis.light.brightness_pct}%` }}
                    />
                  </div>
                  <div className="dp-brightness-labels">
                    <span>Dark</span>
                    <span>Ideal</span>
                    <span>Bright</span>
                  </div>
                </div>
                <div className="dp-env-extras">
                  <span>Uniformity: {envAnalysis.light.uniformity_pct}%</span>
                  <span>Contrast: {envAnalysis.light.contrast}</span>
                  <span>Color: {envAnalysis.light.color_temp_label}</span>
                  <span>Method: {envAnalysis.light.method === 'exif' ? 'Camera EXIF' : 'Image Analysis'}</span>
                  {envAnalysis.light.exif?.ev != null && <span>EV: {envAnalysis.light.exif.ev}</span>}
                  {envAnalysis.light.exif?.iso != null && <span>ISO: {envAnalysis.light.exif.iso}</span>}
                </div>
              </div>

              {/* Leaf Dimensions */}
              <div className="dp-env-section">
                <h4>Leaf Dimensions (Auto-detected)</h4>
                {envAnalysis.dimensions.detected ? (
                  <div className="dp-dim-content">
                    <div className="dp-dim-metrics">
                      <div className="dp-dim-metric">
                        <span className="dp-dim-val">{envAnalysis.dimensions.leaf_count}</span>
                        <span className="dp-dim-lbl">Leaves Found</span>
                      </div>
                      <div className="dp-dim-metric">
                        <span className="dp-dim-val">{envAnalysis.dimensions.total_coverage_pct}%</span>
                        <span className="dp-dim-lbl">Coverage</span>
                      </div>
                      {envAnalysis.dimensions.primary_leaf && (
                        <>
                          <div className="dp-dim-metric">
                            <span className="dp-dim-val">
                              {envAnalysis.dimensions.primary_leaf.width_cm
                                ? `${envAnalysis.dimensions.primary_leaf.width_cm} cm`
                                : `~${envAnalysis.dimensions.primary_leaf.width_cm_est} cm`}
                            </span>
                            <span className="dp-dim-lbl">Width</span>
                          </div>
                          <div className="dp-dim-metric">
                            <span className="dp-dim-val">
                              {envAnalysis.dimensions.primary_leaf.height_cm
                                ? `${envAnalysis.dimensions.primary_leaf.height_cm} cm`
                                : `~${envAnalysis.dimensions.primary_leaf.height_cm_est} cm`}
                            </span>
                            <span className="dp-dim-lbl">Height</span>
                          </div>
                          <div className="dp-dim-metric">
                            <span className="dp-dim-val">
                              {envAnalysis.dimensions.primary_leaf.area_cm2
                                ? `${envAnalysis.dimensions.primary_leaf.area_cm2} cm²`
                                : `~${envAnalysis.dimensions.primary_leaf.area_cm2_est} cm²`}
                            </span>
                            <span className="dp-dim-lbl">Area</span>
                          </div>
                        </>
                      )}
                    </div>
                    {envAnalysis.dimensions.primary_leaf?.estimate_note && !cameraDistance && (
                      <div className="dp-dim-note">
                        {envAnalysis.dimensions.primary_leaf.estimate_note}
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="dp-dim-empty">No leaf contours detected in image.</div>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* TeaVision Metadata Card */}
      {teavisionMeta && (teavisionMeta.measurement || teavisionMeta.light_analysis) && (
        <div className="dp-teavision-card">
          <div className="dp-tv-header">
            <span className="dp-tv-badge">📱 TeaVision Capture</span>
            {teavisionMeta.device?.model && (
              <span className="dp-tv-device">{teavisionMeta.device.manufacturer} {teavisionMeta.device.model}</span>
            )}
          </div>

          {/* TeaVision Light Analysis */}
          {teavisionMeta.light_analysis?.score != null && (
            <div className="dp-tv-light-row">
              <span className="dp-tv-light-icon">
                {teavisionMeta.light_analysis.level === 'good' ? '☀️' :
                 teavisionMeta.light_analysis.level === 'bright' ? '🌤️' :
                 teavisionMeta.light_analysis.level === 'poor' ? '🌙' :
                 teavisionMeta.light_analysis.level === 'too_dark' ? '🌑' : '🔆'}
              </span>
              <span className="dp-tv-light-label" style={{
                color: teavisionMeta.light_analysis.level === 'good' ? '#4CAF50' :
                       teavisionMeta.light_analysis.level === 'bright' ? '#8BC34A' :
                       teavisionMeta.light_analysis.level === 'poor' ? '#FF9800' : '#F44336'
              }}>
                {teavisionMeta.light_analysis.label} ({teavisionMeta.light_analysis.score}/100)
              </span>
              <span className="dp-tv-light-method">Device Sensor</span>
            </div>
          )}

          <div className="dp-tv-metrics">
            {teavisionMeta.light_analysis?.score != null && (
              <>
                <div className="dp-tv-metric">
                  <span className="dp-tv-val">{teavisionMeta.light_analysis.score}</span>
                  <span className="dp-tv-lbl">Light Score</span>
                </div>
                <div className="dp-tv-metric">
                  <span className="dp-tv-val">{teavisionMeta.light_analysis.bg_brightness?.toFixed(0)}</span>
                  <span className="dp-tv-lbl">BG Bright</span>
                </div>
              </>
            )}
            {teavisionMeta.measurement?.calibrated && (
              <>
                {teavisionMeta.measurement.leaf_width_cm && (
                  <div className="dp-tv-metric">
                    <span className="dp-tv-val">{teavisionMeta.measurement.leaf_width_cm.toFixed(1)} cm</span>
                    <span className="dp-tv-lbl">Width</span>
                  </div>
                )}
                {teavisionMeta.measurement.leaf_height_cm && (
                  <div className="dp-tv-metric">
                    <span className="dp-tv-val">{teavisionMeta.measurement.leaf_height_cm.toFixed(1)} cm</span>
                    <span className="dp-tv-lbl">Height</span>
                  </div>
                )}
                {teavisionMeta.measurement.leaf_area_cm2 && (
                  <div className="dp-tv-metric">
                    <span className="dp-tv-val">{teavisionMeta.measurement.leaf_area_cm2.toFixed(1)} cm²</span>
                    <span className="dp-tv-lbl">Area</span>
                  </div>
                )}
              </>
            )}
            {teavisionMeta.color_analysis?.greenness != null && (
              <div className="dp-tv-metric">
                <span className="dp-tv-val">{(teavisionMeta.color_analysis.greenness * 100).toFixed(0)}%</span>
                <span className="dp-tv-lbl">Greenness</span>
              </div>
            )}
            {teavisionMeta.color_analysis?.uniformity != null && (
              <div className="dp-tv-metric">
                <span className="dp-tv-val">{(teavisionMeta.color_analysis.uniformity * 100).toFixed(0)}%</span>
                <span className="dp-tv-lbl">Uniformity</span>
              </div>
            )}
            {teavisionMeta.quality?.blur_score != null && (
              <div className="dp-tv-metric">
                <span className="dp-tv-val">{teavisionMeta.quality.blur_score.toFixed(0)}</span>
                <span className="dp-tv-lbl">Sharpness</span>
              </div>
            )}
            {teavisionMeta.measurement?.segmentation_confidence != null && (
              <div className="dp-tv-metric">
                <span className="dp-tv-val">{(teavisionMeta.measurement.segmentation_confidence * 100).toFixed(0)}%</span>
                <span className="dp-tv-lbl">Seg. Conf.</span>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Results */}
      {result && (
        <div className="dp-results">
          {/* Metrics Row */}
          <div className="dp-metrics-row">
            <div className="dp-metric-card">
              <span className="dp-metric-value">{result.total_detections}</span>
              <span className="dp-metric-label">Total Detections</span>
            </div>
            <div
              className="dp-metric-card dp-grade-card"
              style={{ borderTopColor: getGradeStyle(result.quality_grade).bg }}
            >
              <span
                className="dp-metric-value"
                style={{ color: getGradeStyle(result.quality_grade).bg }}
              >
                {result.quality_grade.split(' - ')[0]}
              </span>
              <span className="dp-metric-label">
                {result.quality_grade.split(' - ')[1] || 'Quality Grade'}
              </span>
            </div>
            <div className="dp-metric-card">
              <span className="dp-metric-value">
                {result.sahi_used ? 'SAHI' : 'Standard'}
              </span>
              <span className="dp-metric-label">Detection Mode</span>
            </div>
          </div>

          {/* Images Side by Side */}
          <div className="dp-images-row">
            <div className="dp-image-panel">
              <h3>Original Image</h3>
              <img src={previewUrl} alt="Original" />
            </div>
            <div className="dp-image-panel">
              <h3>Detection Result</h3>
              <img
                src={`data:image/jpeg;base64,${result.annotated_image}`}
                alt="Detection Result"
              />
            </div>
          </div>

          {/* Details Row */}
          <div className="dp-details-row">
            {/* Class Counts */}
            <div className="dp-detail-card">
              <h3>Detection Breakdown</h3>
              <div className="dp-class-counts">
                {Object.entries(result.class_counts)
                  .filter(([, count]) => count > 0)
                  .sort(([, a], [, b]) => b - a)
                  .map(([cls, count]) => (
                    <div key={cls} className="dp-class-row">
                      <span
                        className="dp-class-dot"
                        style={{ backgroundColor: CLASS_COLORS[cls] }}
                      />
                      <span className="dp-class-name">{cls.replace(/_/g, ' ')}</span>
                      <span className="dp-class-count">{count}</span>
                    </div>
                  ))}
                {Object.values(result.class_counts).every(c => c === 0) && (
                  <p className="dp-no-detections">No objects detected. Try lowering the confidence threshold.</p>
                )}
              </div>
            </div>

            {/* Quality Breakdown */}
            {result.total_detections > 0 && (
              <div className="dp-detail-card">
                <h3>Quality Breakdown</h3>
                <div className="dp-quality-bars">
                  {['good', 'moderate', 'poor'].map(quality => (
                    <div key={quality} className="dp-quality-row">
                      <span
                        className="dp-quality-label"
                        style={{ color: QUALITY_LABELS[quality].color }}
                      >
                        {QUALITY_LABELS[quality].label}
                      </span>
                      <div className="dp-bar-container">
                        <div
                          className="dp-bar-fill"
                          style={{
                            width: `${result.quality_breakdown[quality + '_pct']}%`,
                            backgroundColor: QUALITY_LABELS[quality].color
                          }}
                        />
                      </div>
                      <span className="dp-quality-value">
                        {result.quality_breakdown[quality]} ({result.quality_breakdown[quality + '_pct'].toFixed(1)}%)
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

export default DetectionPage
