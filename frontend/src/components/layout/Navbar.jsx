import { useState } from 'react'
import { ChevronDown, Menu, X } from 'lucide-react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import BrandLogo from './BrandLogo'
import { navigation } from '../../data/homeContent'
import { TranslatedUi, useLanguage } from '../../i18n/LanguageContext'

function Navbar() {
  const { language, setLanguage, translate } = useLanguage()
  const { pathname } = useLocation()
  const isHome = pathname === '/'
  const isRanji = pathname === '/ranji'
  const isHarato = pathname === '/harato'
  const isMusyawarah = pathname === '/musyawarah'
  const isKamus = pathname === '/kamus'
  const isArsip = pathname === '/arsip'
  const isCompact = isHome || isRanji || isHarato || isMusyawarah || isKamus || isArsip
  const [menuOpen, setMenuOpen] = useState(false)

  return (
    <TranslatedUi>
    <header className={`site-header${isCompact ? ' home-site-header' : ''}${isKamus ? ' kamus-site-header' : ''}`}>
      <div className={`site-header-inner${isCompact ? ' home-site-header-inner' : ''}`}>
        <Link aria-label="Pusako.AI, Beranda" className={`brand-lockup${isCompact ? ' home-brand-lockup' : ''}`} to="/">
          <BrandLogo className={isCompact ? 'home-brand-logo' : ''} markOnly />
          <span className="brand-name">Pusako.AI</span>
        </Link>

        <nav aria-label="Navigasi utama" className={isCompact ? 'home-header-nav' : 'hidden items-center gap-5 xl:flex'}>
          {navigation.map((item) => (
            <NavLink
              className={({ isActive }) => `nav-link${isActive ? ' nav-link-active' : ''}`}
              end={item.to === '/'}
              key={item.to}
              to={item.to}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className={`flex items-center gap-4${isCompact ? ' home-header-actions' : ''}`}>
          <label className={`language-switch${isCompact ? ' home-language-switch' : ''}`}>
            {isCompact ? (
              <>
                <span className="home-language-label">
                  {language === 'id' ? translate('Bahasa Indonesia') : translate('Bahasa Minangkabau')}
                </span>
                <span aria-hidden="true" className="home-language-short">{language.toUpperCase()}</span>
                <ChevronDown aria-hidden="true" size={14} />
              </>
            ) : (
              <>
                <span className={language === 'id' ? 'language-active' : ''}>ID</span>
                <span className="language-divider">/</span>
                <span className={language === 'mi' ? 'language-active' : ''}>MI</span>
              </>
            )}
            <select
              aria-label={translate('Pilih bahasa')}
              className="language-select"
              onChange={(event) => setLanguage(event.target.value)}
              value={language}
            >
              <option value="id">Bahasa Indonesia</option>
              <option value="mi">Bahasa Minangkabau</option>
            </select>
          </label>
          {!isCompact && (
            <Link className="button button-small button-outline hidden sm:inline-flex" to="/ranji">
              Mulai Susun Ranji
            </Link>
          )}
          {isCompact && (
            <button
              aria-expanded={menuOpen}
              aria-label={menuOpen ? 'Tutup menu' : 'Buka menu'}
              className="home-menu-toggle"
              onClick={() => setMenuOpen((open) => !open)}
              type="button"
            >
              {menuOpen ? <X size={17} /> : <Menu size={17} />}
            </button>
          )}
        </div>
      </div>
      {isCompact ? (
        menuOpen && (
          <nav aria-label={`Navigasi ${isHome ? 'Beranda' : isRanji ? 'Ranji' : isHarato ? 'Harato Saya' : isMusyawarah ? 'Ruang Musyawarah' : isKamus ? 'Kamus Adat' : 'Arsip Kaum'} seluler`} className="home-mobile-menu">
            {navigation.map((item) => (
              <NavLink
                className={({ isActive }) => `home-mobile-link${isActive ? ' home-mobile-link-active' : ''}`}
                end={item.to === '/'}
                key={item.to}
                onClick={() => setMenuOpen(false)}
                to={item.to}
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        )
      ) : (
        <nav aria-label="Navigasi seluler" className="mobile-nav xl:hidden">
          {navigation.map((item) => (
            <NavLink
              className={({ isActive }) => `mobile-nav-link${isActive ? ' mobile-nav-active' : ''}`}
              end={item.to === '/'}
              key={item.to}
              to={item.to}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      )}
    </header>
    </TranslatedUi>
  )
}

export default Navbar
