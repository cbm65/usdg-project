import { useState } from 'react'

function LandingPage({ query, setQuery, showDropdown, setShowDropdown, results, date, setDate, onSelectCity, onSelectCourse, setSelectedCity }) {
  return (
    <div className="landing">
      <div className="landing-overlay" />
      <div className="landing-content">
        <div className="landing-brand">
          <span className="landing-icon">⛳</span>
          <h1>Free <span>Tee Time Alerts</span></h1>
        </div>

        <p className="landing-tagline">
          Search thousands of courses. Get texted when tee times open up. Book instantly.
        </p>

        <h2 className="landing-section-title">How It Works</h2>

        <div className="landing-steps">
          <div className="landing-step">
            <div className="ls-num">1</div>
            <strong>Search</strong>
            <p>Find courses by city or name</p>
          </div>
          <div className="landing-step">
            <div className="ls-num">2</div>
            <strong>Alert</strong>
            <p>Get texted when times open</p>
          </div>
          <div className="landing-step">
            <div className="ls-num">3</div>
            <strong>Book</strong>
            <p>Go straight to booking</p>
          </div>
        </div>

        <div className="landing-details">
          <p>Browse tee times at thousands of courses across the US. Set a free alert with your phone number — we'll text you when a time opens up. One active alert at a time; it resets when triggered or the date passes. Click any tee time to go straight to the course booking page.</p>
        </div>

        <div className="landing-search">
          <div className="landing-search-field">
            <input
              type="text"
              placeholder="Search by city or course..."
              value={query}
              onChange={(e) => {
                setQuery(e.target.value)
                setSelectedCity(null)
                setShowDropdown(true)
              }}
              onFocus={(e) => {
                e.target.select()
                if (query.length >= 2) setShowDropdown(true)
              }}
              onBlur={() => setTimeout(() => setShowDropdown(false), 150)}
            />
            {showDropdown && results.length > 0 && (
              <div className="landing-dropdown">
                {results.map(r => r.type === 'city' ? (
                  <div key={r.id} className="landing-dd-item" onMouseDown={() => onSelectCity({ city: r.city, state: r.state })}>
                    <span className="ldd-name">📍 {r.city}, {r.state}</span>
                    <span className="ldd-meta">{r.count} courses</span>
                  </div>
                ) : (
                  <div key={r.id} className="landing-dd-item" onMouseDown={() => onSelectCourse(r)}>
                    <span className="ldd-name">{r.name}</span>
                    <span className="ldd-meta">{r.city ? `${r.city}, ` : ''}{r.state}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
          <input
            className="landing-date"
            type="date"
            value={date}
            onChange={(e) => setDate(e.target.value)}
          />
        </div>

        <div className="landing-trust">
          <strong>No account. No data collection. No fees.</strong> Just enter your phone number when you want an alert — we don't store it after the alert is done.
        </div>
      </div>
    </div>
  )
}

export default LandingPage
