import { useState, useEffect } from 'react'
import CityPage from './CityPage'
import CoursePage from './CoursePage'
import LandingPage from './LandingPage'
import './App.css'

const API_URL = import.meta.env.PROD
  ? 'https://api.denvertts303.com'
  : 'http://localhost:8000'

function App() {
  const [courses, setCourses] = useState([])
  const [query, setQuery] = useState('')
  const [showDropdown, setShowDropdown] = useState(false)
  const [selectedCourse, setSelectedCourse] = useState(null)
  const [selectedCity, setSelectedCity] = useState(null)
  const [date, setDate] = useState(new Date().toISOString().split('T')[0])

  useEffect(() => {
    fetch(`${API_URL}/api/courses`).then(r => r.json()).then(setCourses)
  }, [])

  const results = (() => {
    if (query.length < 2) return []
    const q = query.toLowerCase()
    const matched = courses.filter(c =>
      c.name.toLowerCase().includes(q) ||
      (c.city && c.city.toLowerCase().includes(q)) ||
      (c.state && c.state.toLowerCase() === q)
    )
    const cityMap = {}
    matched.forEach(c => {
      if (c.city) {
        const key = `${c.city}, ${c.state}`
        if (!cityMap[key]) cityMap[key] = { city: c.city, state: c.state, count: 0 }
        cityMap[key].count++
      }
    })
    const cities = Object.values(cityMap)
      .filter(c => c.count > 1)
      .sort((a, b) => b.count - a.count)
      .slice(0, 5)
      .map(c => ({ type: 'city', ...c, id: `city-${c.city}-${c.state}` }))
    const courseResults = matched
      .sort((a, b) => a.name.localeCompare(b.name))
      .slice(0, 8)
      .map(c => ({ type: 'course', ...c }))
    return [...cities, ...courseResults]
  })()

  const handleSelectCity = (city) => {
    setSelectedCity(city)
    setSelectedCourse(null)
    setQuery(`${city.city}, ${city.state}`)
    setShowDropdown(false)
  }

  const handleSelectCourse = (course) => {
    setSelectedCourse(course)
    if (course.city) setSelectedCity({ city: course.city, state: course.state })
    setShowDropdown(false)
  }

  const handleBack = () => {
    setSelectedCourse(null)
    if (selectedCity) {
      setQuery(`${selectedCity.city}, ${selectedCity.state}`)
    } else {
      setQuery('')
    }
  }

  // --- Course Page (own header) ---
  if (selectedCourse) {
    return (
      <CoursePage
        course={selectedCourse}
        date={date}
        setDate={setDate}
        onBack={handleBack}
        apiUrl={API_URL}
      />
    )
  }

  // --- Landing Page ---
  if (!selectedCity) {
    return (
      <LandingPage
        query={query}
        setQuery={setQuery}
        showDropdown={showDropdown}
        setShowDropdown={setShowDropdown}
        results={results}
        date={date}
        setDate={setDate}
        onSelectCity={handleSelectCity}
        onSelectCourse={handleSelectCourse}
        setSelectedCity={setSelectedCity}
      />
    )
  }

  // --- City Page ---
  return (
    <>
      <header className="header">
        <div className="header-inner">
          <div className="brand">
            <span className="brand-icon">⛳</span>
            <h1>Free <span>Tee Time Alerts</span></h1>
          </div>
          <div className="search-bar">
            <div className="field course">
              <label>Search</label>
              <input
                type="text"
                placeholder="Search by city or course..."
                value={query}
                onChange={(e) => {
                  const val = e.target.value
                  setQuery(val)
                  setSelectedCourse(null)
                  if (!val) setSelectedCity(null)
                  setShowDropdown(true)
                }}
                onFocus={(e) => {
                  e.target.select()
                  if (query.length >= 2) setShowDropdown(true)
                }}
                onBlur={() => setTimeout(() => setShowDropdown(false), 150)}
              />
              {showDropdown && results.length > 0 && (
                <div className="autocomplete-list">
                  {results.map(r => r.type === 'city' ? (
                    <div key={r.id} className="autocomplete-item" onMouseDown={() => handleSelectCity({ city: r.city, state: r.state })}>
                      <span className="ac-name">📍 {r.city}, {r.state}</span>
                      <span className="ac-meta">{r.count} courses</span>
                    </div>
                  ) : (
                    <div key={r.id} className="autocomplete-item" onMouseDown={() => handleSelectCourse(r)}>
                      <span className="ac-name">{r.name}</span>
                      <span className="ac-meta">{r.city ? `${r.city}, ` : ''}{r.state}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div className="field date">
              <label>Date</label>
              <input type="date" value={date} onChange={(e) => setDate(e.target.value)} />
            </div>
          </div>
        </div>
      </header>

      <main className="main">
        <CityPage
          city={selectedCity}
          courses={courses}
          date={date}
          apiUrl={API_URL}
          onSelectCourse={handleSelectCourse}
        />
      </main>

      <footer className="footer">Tap a tee time to book on the course website</footer>
    </>
  )
}

export default App
