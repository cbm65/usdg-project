import { useState, useEffect } from 'react'
import './App.css'

const API_URL = import.meta.env.PROD
  ? 'https://api.denvertts303.com'
  : 'http://localhost:8000'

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

function App() {
  const [courses, setCourses] = useState([])
  const [teeTimes, setTeeTimes] = useState([])
  const [loading, setLoading] = useState(false)
  const [selectedState, setSelectedState] = useState('')
  const [selectedCourse, setSelectedCourse] = useState(null)
  const [date, setDate] = useState(new Date().toISOString().split('T')[0])

  const [showAlertForm, setShowAlertForm] = useState(false)
  const [alertPhone, setAlertPhone] = useState('')
  const [alertTimeStart, setAlertTimeStart] = useState(420)
  const [alertTimeEnd, setAlertTimeEnd] = useState(600)
  const [alertMinSpots, setAlertMinSpots] = useState(1)
  const [alertStatus, setAlertStatus] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  const states = [...new Set(courses.map(c => c.state))].sort()
  const filteredCourses = courses.filter(c => c.state === selectedState)

  const createAlert = async () => {
    const digits = alertPhone.replace(/\D/g, '')
    if (digits.length !== 10 && digits.length !== 11) {
      setAlertStatus('Please enter a valid 10-digit phone number')
      return
    }
    if (alertTimeStart >= alertTimeEnd) {
      setAlertStatus('Start time must be before end time')
      return
    }
    try {
      const res = await fetch(`${API_URL}/api/alerts`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          phone: alertPhone.startsWith('+') ? alertPhone : `+1${alertPhone.replace(/\D/g, '')}`,
          course_id: selectedCourse.id,
          date: date,
          time_start: alertTimeStart,
          time_end: alertTimeEnd,
          min_spots: alertMinSpots
        })
      })
      const data = await res.json()
      if (res.ok) {
        setAlertStatus('✓ Alert created! You\'ll get a text when times open up.')
        setTimeout(() => {
          setShowAlertForm(false)
          setAlertStatus('')
        }, 3000)
      } else {
        setAlertStatus(data.detail || 'Error creating alert')
      }
    } catch (e) {
      console.error(e)
      setAlertStatus('Error creating alert')
    }
  }

  const openBooking = () => {
    if (selectedCourse.provider === 'membersports') {
      window.open(
        `https://app.membersports.com/tee-times/${selectedCourse.club_id}/${selectedCourse.course_id}/${selectedCourse.config_type}/${selectedCourse.group_id}/0`,
        '_blank'
      )
    } else if (selectedCourse.provider === 'golfnow') {
      const slug = selectedCourse.name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/-+$/, '')
      window.open(
        `https://www.golfnow.com/tee-times/facility/${selectedCourse.facility_id}-${slug}/search#date=${date}`,
        '_blank'
      )
    } else {
      window.open(
        `https://www.chronogolf.com/club/${selectedCourse.booking_slug}?date=${date}`,
        '_blank'
      )
    }
  }

  useEffect(() => {
    fetch(`${API_URL}/api/courses`).then(r => r.json()).then(data => {
      setCourses(data)
      const stateList = [...new Set(data.map(c => c.state))].sort()
      if (stateList.length > 0) setSelectedState(stateList[0])
    })
  }, [])

  useEffect(() => {
    if (filteredCourses.length > 0 && (!selectedCourse || !filteredCourses.includes(selectedCourse))) {
      setSelectedCourse(filteredCourses[0])
    }
  }, [filteredCourses, selectedCourse])

  useEffect(() => {
    if (!selectedCourse) return
    const fetchTimes = async () => {
      setLoading(true)
      try {
        const res = await fetch(`${API_URL}/api/tee-times/${encodeURIComponent(selectedCourse.id)}/${date}`)
        setTeeTimes(await res.json())
      } catch (e) {
        console.error(e)
      } finally {
        setLoading(false)
      }
    }
    fetchTimes()
  }, [selectedCourse, date, refreshKey])

  return (
    <div className="app">
      <h1>⛳ Denver Golf Tee Times</h1>

      <div className="controls">
        <select
          value={selectedState}
          onChange={(e) => setSelectedState(e.target.value)}
        >
          {states.map(s => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>

        <select
          value={selectedCourse?.name || ''}
          onChange={(e) => setSelectedCourse(filteredCourses.find(c => c.name === e.target.value))}
        >
          {filteredCourses.map(c => (
            <option key={c.name} value={c.name}>{c.name}</option>
          ))}
        </select>

        <input
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
        />

        <button onClick={() => setRefreshKey(k => k + 1)}>Refresh</button>
      </div>

      <button
        className="alert-toggle"
        onClick={() => setShowAlertForm(!showAlertForm)}
      >
        🔔 {showAlertForm ? 'Hide Alerts' : 'Set Up Alert'}
      </button>

      {showAlertForm && (
        <div className="alert-form">
          <p>Get a text when tee times at <strong>{selectedCourse?.name}</strong> on <strong>{date}</strong> become available:</p>
          <div className="alert-fields">
            <input
              type="tel"
              placeholder="Phone number"
              value={alertPhone}
              onChange={(e) => setAlertPhone(e.target.value)}
            />
            <select value={alertTimeStart} onChange={(e) => setAlertTimeStart(+e.target.value)}>
              {TIMES.map(t => (
                <option key={t.minutes} value={t.minutes}>{t.label}</option>
              ))}
            </select>
            <span className="to-label">to</span>
            <select value={alertTimeEnd} onChange={(e) => setAlertTimeEnd(+e.target.value)}>
              {TIMES.map(t => (
                <option key={t.minutes} value={t.minutes}>{t.label}</option>
              ))}
            </select>
            <select value={alertMinSpots} onChange={(e) => setAlertMinSpots(+e.target.value)}>
              {[1, 2, 3, 4].map(n => (
                <option key={n} value={n}>{n === 4 ? '4 spots' : `${n}+ spots`}</option>
              ))}
            </select>
            <button onClick={createAlert}>Create Alert</button>
          </div>
          {alertStatus && <p className="alert-status">{alertStatus}</p>}
        </div>
      )}

      {loading ? (
        <p className="loading">Loading...</p>
      ) : teeTimes.length === 0 ? (
        <p className="no-times">No available tee times</p>
      ) : (
        <>
          <div className="tee-times">
            {teeTimes.map((t, i) => (
              <div key={i} className="tee-time" onClick={openBooking}>
                <div className="time">{t.time_display}</div>
                <div className="details">
                  <span className="course-type">{t.holes} holes</span>
                  <span className="spots">{t.spots_available} spots</span>
                </div>
              </div>
            ))}
          </div>
          <p className="booking-hint">Tap a time to book</p>
        </>
      )}
    </div>
  )
}

export default App
