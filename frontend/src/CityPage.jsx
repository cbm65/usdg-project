import { useState, useEffect } from 'react'

function CityPage({ city, courses, date, apiUrl, onSelectCourse }) {
  const [teeCounts, setTeeCounts] = useState({})

  const cityCourses = courses
    .filter(c => c.city === city.city && c.state === city.state)
    .sort((a, b) => a.name.localeCompare(b.name))

  const restOfState = courses
    .filter(c => c.state === city.state && c.city !== city.city)
    .sort((a, b) => a.name.localeCompare(b.name))

  useEffect(() => {
    setTeeCounts({})
    const allCourses = [...cityCourses, ...restOfState]
    let cancelled = false

    const fetchBatch = async (batch) => {
      const results = await Promise.all(
        batch.map(async (c) => {
          try {
            const res = await fetch(`${apiUrl}/api/tee-times/${encodeURIComponent(c.id)}/${date}`)
            const times = await res.json()
            return [c.id, times.length]
          } catch {
            return [c.id, 0]
          }
        })
      )
      if (!cancelled) {
        setTeeCounts(prev => {
          const next = { ...prev }
          results.forEach(([id, count]) => { next[id] = count })
          return next
        })
      }
    }

    const run = async () => {
      // City courses first
      for (let i = 0; i < cityCourses.length; i += 10) {
        if (cancelled) return
        await fetchBatch(cityCourses.slice(i, i + 10))
      }
      // Then rest of state
      for (let i = 0; i < restOfState.length; i += 10) {
        if (cancelled) return
        await fetchBatch(restOfState.slice(i, i + 10))
      }
    }
    run()
    return () => { cancelled = true }
  }, [city.city, city.state, date, courses])

  const CourseCard = ({ course, showCity }) => {
    const count = teeCounts[course.id]
    return (
      <div className="course-list-item" onClick={() => onSelectCourse(course)}>
        <div className="cl-info">
          <div className="cl-name">{course.name}</div>
          {showCity && course.city && <div className="cl-city">{course.city}</div>}
        </div>
        <div className={`cl-count ${count === 0 ? 'none' : ''}`}>
          {count !== undefined
            ? count > 0 ? `${count} time${count !== 1 ? 's' : ''}` : 'No times'
            : '...'
          }
        </div>
        <div className="cl-arrow">›</div>
      </div>
    )
  }

  return (
    <>
      <div className="city-header">
        <h2>{city.city}, {city.state}</h2>
        <span className="city-count">{cityCourses.length} course{cityCourses.length !== 1 ? 's' : ''}</span>
      </div>
      <div className="course-list">
        {cityCourses.map(c => <CourseCard key={c.id} course={c} />)}
      </div>

      {restOfState.length > 0 && (
        <>
          <div className="city-header state-section">
            <h2>More in {city.state}</h2>
            <span className="city-count">{restOfState.length} course{restOfState.length !== 1 ? 's' : ''}</span>
          </div>
          <div className="course-list">
            {restOfState.map(c => <CourseCard key={c.id} course={c} showCity />)}
          </div>
        </>
      )}
    </>
  )
}

export default CityPage
