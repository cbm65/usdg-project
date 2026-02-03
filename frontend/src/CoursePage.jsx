import { useState, useEffect, useTransition } from 'react'

const TIMES = [
  { label: "6:00 AM", minutes: 360 },
  { label: "7:00 AM", minutes: 420 },
  { label: "8:00 AM", minutes: 480 },
  { label: "9:00 AM", minutes: 540 },
  { label: "10:00 AM", minutes: 600 },
  { label: "11:00 AM", minutes: 660 },
  { label: "12:00 PM", minutes: 720 },
  { label: "1:00 PM", minutes: 780 },
  { label: "2:00 PM", minutes: 840 },
  { label: "3:00 PM", minutes: 900 },
  { label: "4:00 PM", minutes: 960 },
  { label: "5:00 PM", minutes: 1020 },
]

function CoursePage({ course, date, setDate, onBack, apiUrl }) {
  const [teeTimes, setTeeTimes] = useState([])
  const [isPending, startTransition] = useTransition()
  const [showAlertForm, setShowAlertForm] = useState(false)
  const [alertPhone, setAlertPhone] = useState('')
  const [alertTimeStart, setAlertTimeStart] = useState(420)
  const [alertTimeEnd, setAlertTimeEnd] = useState(600)
  const [alertMinSpots, setAlertMinSpots] = useState(1)
  const [alertStatus, setAlertStatus] = useState('')

  const formatDate = (d) => {
    const dt = new Date(d + 'T12:00:00')
    return dt.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })
  }

  useEffect(() => {
    let active = true
    startTransition(async () => {
      try {
        const r = await fetch(`${apiUrl}/api/tee-times/${encodeURIComponent(course.id)}/${date}`)
        const data = await r.json()
        if (active) setTeeTimes(data)
      } catch (e) {
        console.error(e)
      }
    })
    return () => { active = false }
  }, [course.id, date, apiUrl])

  const createAlert = async () => {
    const digits = alertPhone.replace(/\D/g, '')
    if (digits.length !== 10 && digits.length !== 11) {
      setAlertStatus({ type: 'error', text: 'Please enter a valid 10-digit phone number' })
      return
    }
    if (alertTimeStart >= alertTimeEnd) {
      setAlertStatus({ type: 'error', text: 'Start time must be before end time' })
      return
    }
    try {
      const res = await fetch(`${apiUrl}/api/alerts`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          phone: alertPhone.startsWith('+') ? alertPhone : `+1${alertPhone.replace(/\D/g, '')}`,
          course_id: course.id,
          date,
          time_start: alertTimeStart,
          time_end: alertTimeEnd,
          min_spots: alertMinSpots
        })
      })
      const data = await res.json()
      if (res.ok) {
        setAlertStatus({ type: 'success', text: "Alert created! You'll get a text when times open up." })
        setTimeout(() => { setShowAlertForm(false); setAlertStatus('') }, 3000)
      } else {
        setAlertStatus({ type: 'error', text: data.detail || 'Error creating alert' })
      }
    } catch {
      setAlertStatus({ type: 'error', text: 'Error creating alert' })
    }
  }

  const openBooking = () => {
    if (course.booking_url) {
      window.open(course.booking_url, '_blank')
    } else if (course.provider === 'membersports') {
      window.open(`https://app.membersports.com/tee-times/${course.club_id}/${course.course_id}/${course.config_type}/${course.group_id}/0`, '_blank')
    } else if (course.provider === 'golfnow') {
      const slug = course.name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/-+$/, '')
      window.open(`https://www.golfnow.com/tee-times/facility/${course.facility_id}-${slug}/search#date=${date}`, '_blank')
    } else if (course.provider === 'foreup') {
      window.open(`https://foreupsoftware.com/index.php/booking/${course.course_id}#/teetimes`, '_blank')
    } else if (course.provider === 'teesnap') {
      window.open(`https://${course.subdomain}.teesnap.net/?date=${date}`, '_blank')
    } else if (course.provider === 'ezlinks') {
      window.open(`https://${course.subdomain}.ezlinksgolf.com/index.html#/search`, '_blank')
    } else {
      window.open(`https://www.chronogolf.com/club/${course.booking_slug}?date=${date}`, '_blank')
    }
  }

  return (
    <>
      <header className="header header-course">
        <div className="header-inner">
          <button className="btn-back" onClick={onBack}>← Back</button>
          <h1 className="course-title">{course.name}</h1>
        </div>
      </header>

      <main className="main">
        <div className="course-top">
          <div className="course-meta-bar">
            <input
              className="course-date-input"
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
            />
            <span className="course-location">
              {formatDate(date)} · {course.city ? `${course.city}, ` : ''}{course.state}
            </span>
          </div>
          <div className="course-actions">
            <button
              className={`btn-alert ${showAlertForm ? 'active' : ''}`}
              onClick={() => setShowAlertForm(!showAlertForm)}
            >
              🔔 {showAlertForm ? 'Hide' : 'Set Alert'}
            </button>
            <button className="btn-book" onClick={openBooking}>
              Book on site ↗
            </button>
          </div>
        </div>

        {showAlertForm && (
          <div className="alert-panel">
            <h3>Tee Time Alert</h3>
            <p className="alert-desc">
              Get a text when times at <strong>{course.name}</strong> on <strong>{formatDate(date)}</strong> become available.
            </p>
            <div className="alert-row">
              <div className="field phone">
                <label>Phone</label>
                <input type="tel" placeholder="(303) 555-1234" value={alertPhone} onChange={(e) => setAlertPhone(e.target.value)} />
              </div>
              <div className="field">
                <label>From</label>
                <select value={alertTimeStart} onChange={(e) => setAlertTimeStart(+e.target.value)}>
                  {TIMES.map(t => <option key={t.minutes} value={t.minutes}>{t.label}</option>)}
                </select>
              </div>
              <div className="field">
                <label>To</label>
                <select value={alertTimeEnd} onChange={(e) => setAlertTimeEnd(+e.target.value)}>
                  {TIMES.map(t => <option key={t.minutes} value={t.minutes}>{t.label}</option>)}
                </select>
              </div>
              <div className="field">
                <label>Spots</label>
                <select value={alertMinSpots} onChange={(e) => setAlertMinSpots(+e.target.value)}>
                  {[1, 2, 3, 4].map(n => <option key={n} value={n}>{n === 4 ? '4' : `${n}+`}</option>)}
                </select>
              </div>
              <button className="btn-create-alert" onClick={createAlert}>Create Alert</button>
            </div>
            {alertStatus && (
              <div className={`alert-status ${alertStatus.type}`}>
                {alertStatus.type === 'success' ? '✓ ' : ''}{alertStatus.text}
              </div>
            )}
          </div>
        )}

        {isPending ? (
          <div className="loading-state">
            <div className="spinner" />
            <p>Finding tee times...</p>
          </div>
        ) : teeTimes.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">🏌️</div>
            <h3>No available tee times</h3>
            <p>Try a different date or set an alert to get notified.</p>
          </div>
        ) : (
          <>
            <div className="tee-times-header">
              <h3>Available Tee Times</h3>
              <span className="tee-count">{teeTimes.length} time{teeTimes.length !== 1 ? 's' : ''}</span>
            </div>
            <div className="tee-times-list">
              {teeTimes.map((t, i) => (
                <div key={i} className="tee-time-card" onClick={openBooking}>
                  <div className="tt-left">
                    <div className="tt-time">{t.time_display}</div>
                    <span className="tt-holes">{t.holes} holes</span>
                  </div>
                  <div className="tt-right">
                    <div className={`tt-price ${t.price ? '' : 'no-price'}`}>
                      {t.price ? `$${t.price}` : '—'}
                    </div>
                    <span className={`tt-spots ${t.spots_available <= 1 ? 'low' : ''}`}>
                      {t.spots_available} spot{t.spots_available !== 1 ? 's' : ''}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </>
        )}
      </main>

      <footer className="footer">Tap a tee time to book on the course website</footer>
    </>
  )
}

export default CoursePage
