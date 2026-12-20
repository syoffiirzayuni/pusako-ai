import { useEffect, useState } from 'react'
import { TranslatedUi } from '../../i18n/LanguageContext'

const positions = [
  { label: 'awal halaman', progress: 0 },
  { label: 'tengah halaman', progress: 0.5 },
  { label: 'akhir halaman', progress: 1 },
]

function ScrollDots() {
  const [activeIndex, setActiveIndex] = useState(0)

  useEffect(() => {
    const updateActiveIndex = () => {
      const maxScroll = document.documentElement.scrollHeight - window.innerHeight
      const progress = maxScroll > 0 ? window.scrollY / maxScroll : 0
      setActiveIndex(Math.round(progress * (positions.length - 1)))
    }

    updateActiveIndex()
    window.addEventListener('scroll', updateActiveIndex, { passive: true })
    window.addEventListener('resize', updateActiveIndex)

    return () => {
      window.removeEventListener('scroll', updateActiveIndex)
      window.removeEventListener('resize', updateActiveIndex)
    }
  }, [])

  const scrollToPosition = (progress) => {
    const maxScroll = document.documentElement.scrollHeight - window.innerHeight
    const prefersReducedMotion = window.matchMedia(
      '(prefers-reduced-motion: reduce)',
    ).matches

    window.scrollTo({
      top: maxScroll * progress,
      behavior: prefersReducedMotion ? 'auto' : 'smooth',
    })
  }

  return (
    <TranslatedUi>
    <div aria-label="Navigasi gulir halaman" className="page-scroll-dots" role="group">
      {positions.map((position, index) => (
        <button
          aria-current={activeIndex === index ? 'location' : undefined}
          aria-label={`Gulir ke ${position.label}`}
          className={`page-scroll-dot${activeIndex === index ? ' is-active' : ''}`}
          key={position.label}
          onClick={() => scrollToPosition(position.progress)}
          type="button"
        />
      ))}
    </div>
    </TranslatedUi>
  )
}

export default ScrollDots
