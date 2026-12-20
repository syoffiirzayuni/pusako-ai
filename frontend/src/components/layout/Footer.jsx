import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import BrandLogo from './BrandLogo'
import MinangkabauOrnament from './MinangkabauOrnament'
import { navigation } from '../../data/homeContent'
import { TranslatedUi } from '../../i18n/LanguageContext'

const footerLinks = navigation.map((item) => ({
  ...item,
  label: item.to === '/ranji' ? 'Susun Ranji' : item.label,
}))

function Footer() {
  const footerRef = useRef(null)
  const [isVisible, setIsVisible] = useState(false)

  useEffect(() => {
    const footer = footerRef.current
    if (!footer) return

    const prefersReducedMotion = window.matchMedia(
      '(prefers-reduced-motion: reduce)',
    ).matches

    if (prefersReducedMotion || typeof IntersectionObserver === 'undefined') {
      setIsVisible(true)
      return
    }

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setIsVisible(true)
          observer.disconnect()
        }
      },
      { threshold: 0.12 },
    )

    observer.observe(footer)
    return () => observer.disconnect()
  }, [])

  return (
    <TranslatedUi>
    <footer
      className={`site-footer home-site-footer${isVisible ? ' is-visible' : ''}`}
      ref={footerRef}
    >
      <div className="home-container home-footer-inner">
        <section className="home-footer-section home-footer-identity">
          <Link aria-label="Pusako.AI, Beranda" className="home-footer-brand" to="/">
            <BrandLogo className="home-footer-logo" markOnly />
            <span className="brand-name">Pusako.AI</span>
          </Link>
          <p className="home-footer-description">
            Platform digital untuk merawat silsilah keluarga, memahami harta pusaka, dan menjaga warisan adat Minangkabau.
          </p>
        </section>

        <nav
          aria-label="Navigasi footer"
          className="home-footer-section home-footer-navigation"
        >
          <h2 className="home-footer-heading">Informasi</h2>
          <ul className="home-footer-links">
            {footerLinks.map((item) => (
              <li key={item.to}>
                <Link to={item.to}>{item.label}</Link>
              </li>
            ))}
          </ul>
        </nav>

        <section className="home-footer-section home-footer-culture">
          <p className="home-footer-heading">Pesan budaya</p>
          <h2>Merawat cerita, menjaga warisan.</h2>
          <p>
            Informasi umum, adat salingka nagari. Konsultasikan ke ninik mamak/KAN setempat.
          </p>
          <div className="home-footer-music-credit">
            <p className="home-footer-heading">Kredit musik</p>
            <p>Musik Instrumental Minang – Taragak Pulang · Muzyka</p>
            <p>Sumber: YouTube</p>
            <a
              href="https://youtu.be/xfRcCMHIqYg"
              rel="noopener noreferrer"
              target="_blank"
            >
              Lihat sumber musik
            </a>
          </div>
        </section>

        <div className="home-footer-copyright">
          © 2026 Pusako.AI. Merawat warisan budaya Minangkabau.
        </div>
      </div>
      <MinangkabauOrnament placement="bottom" />
    </footer>
    </TranslatedUi>
  )
}

export default Footer
