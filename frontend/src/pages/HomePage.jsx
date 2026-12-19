
import { useEffect, useRef, useState } from 'react'
import { ArrowRight, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import FeatureCard from '../components/ui/FeatureCard'
import { homeFeatures, inheritanceTypes } from '../data/homeContent'
import { TranslatedUi } from '../i18n/LanguageContext'

const bundoGreetings = [
  'Salamaik Datang Dunsanak Pusako.Ai!',
  'Mari kito rawat pusako jo adat basandi syarak.',
  'Alah siap menyusun ranji keluarga?',
]

function HomePage() {
  const [greetingIndex, setGreetingIndex] = useState(0)
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(
    () => window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  )
  const featureGridRef = useRef(null)
  const bundoVideoRef = useRef(null)

  useEffect(() => {
    const motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)')
    const handleMotionPreferenceChange = (event) => {
      setPrefersReducedMotion(event.matches)

      const video = bundoVideoRef.current
      if (event.matches) {
        video?.pause()
      } else if (video?.paused) {
        video.play().catch((error) => {
          console.error('Unable to resume the Bundo Kanduang video.', error)
        })
      }
    }

    motionPreference.addEventListener('change', handleMotionPreferenceChange)
    return () => motionPreference.removeEventListener('change', handleMotionPreferenceChange)
  }, [])

  useEffect(() => {
    const featureGrid = featureGridRef.current
    if (!featureGrid) return

    const cards = featureGrid.querySelectorAll('.home-feature-card')
    const prefersReducedMotion = window.matchMedia(
      '(prefers-reduced-motion: reduce)',
    ).matches

    if (prefersReducedMotion || typeof IntersectionObserver === 'undefined') {
      cards.forEach((card) => card.classList.add('is-visible'))
      return
    }

    const observer = new IntersectionObserver(
      (entries, currentObserver) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-visible')
            currentObserver.unobserve(entry.target)
          }
        })
      },
      { threshold: 0.15 },
    )

    cards.forEach((card) => observer.observe(card))
    return () => observer.disconnect()
  }, [])

  const showNextGreeting = () => {
    setGreetingIndex((currentIndex) => (currentIndex + 1) % bundoGreetings.length)
  }

  const handleBundoKeyDown = (event) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      showNextGreeting()
    }
  }

  return (
    <TranslatedUi>
    <main className="home-page">
      <section className="home-hero">
        <div className="home-container home-hero-layout">

          <div className="home-hero-copy">
            <p className="home-eyebrow">
              <Sparkles aria-hidden="true" size={13} />
              Adat Minangkabau / Catatan kaum
            </p>

            <h1>
              Rawat adat.
              <br />
              Jaga harta pusaka.
            </h1>

            <p className="home-lead">
              Banyak sengketa pusako berawal dari kurangnya pemahaman dan dokumentasi.
            </p>

            <p className="home-description">
              Pusako.AI membantu keluarga Minangkabau mencatat silsilah,
              memahami asal-usul harato, dan menyiapkan musyawarah kaum.
            </p>

            <Link className="home-hero-button" to="/ranji">
              Mulai Susun Ranji
              <ArrowRight aria-hidden="true" size={16} />
            </Link>
          </div>

          <aside
            aria-label="Klik untuk sapaan berikutnya dari Bundo Kanduang"
            className="home-sapa-card"
            onClick={showNextGreeting}
            onKeyDown={handleBundoKeyDown}
            role="button"
            tabIndex={0}
          >
            <div className="home-sapa-heading">
              <span>Pusako.AI / Sapa Bundo</span>
              <span>01 <i aria-hidden="true">✦</i></span>
            </div>

            <video
              className="home-bundo-video"
              autoPlay={!prefersReducedMotion}
              loop
              muted
              playsInline
              ref={bundoVideoRef}
              aria-label="Bundo Kanduang melambaikan tangan"
            >
              <source
                src="/assets/bundo-kanduang.mp4"
                type="video/mp4"
              />
            </video>

            <div className="home-sapa-caption">
              <p>Bundo Kanduang</p>
              <blockquote
                aria-atomic="true"
                aria-live="polite"
                key={greetingIndex}
              >
                {bundoGreetings[greetingIndex]}
              </blockquote>
            </div>
          </aside>

        </div>
      </section>

      <section className="home-container home-steps">
        <p className="home-eyebrow">01 / Langkah awal</p>

        <h2 className="home-section-title">
          Dari cerita, jadi catatan kaum
        </h2>

        <div className="home-feature-grid" ref={featureGridRef}>
          {homeFeatures.map((feature) => (
            <FeatureCard
              key={feature.number}
              {...feature}
            />
          ))}
        </div>
      </section>

      <section className="home-container home-heritage">
        <p className="home-eyebrow">02 / Kenali adat</p>

        <h2 className="home-section-title">
          Pusako Tinggi vs Pusako Rendah
        </h2>

        <div className="home-heritage-grid">
          {inheritanceTypes.map((item, index) => (
            <article
              className={`home-heritage-card${
                index === 0 ? ' home-heritage-card-highlight' : ''
              }`}
              key={item.title}
            >
              <h3>
                <span aria-hidden="true">◆</span>
                {item.title}
              </h3>

              <p>{item.description}</p>

              <p className="home-heritage-example">
                {item.example}
              </p>
            </article>
          ))}
        </div>

        <aside className="home-adat-note">
          <h3>Adat Salingka Nagari</h3>
          <p>
            Praktik dan ketentuan adat dapat berbeda antar nagari.
          </p>
        </aside>
      </section>
    </main>
    </TranslatedUi>
  )
}

export default HomePage
