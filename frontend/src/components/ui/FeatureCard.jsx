import { ArrowUpRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { TranslatedUi } from '../../i18n/LanguageContext'

function FeatureCard({ description, icon: Icon, number, title, to }) {
  return (
    <TranslatedUi>
    <Link className="home-feature-card group" to={to}>
      <div className="home-feature-card-head">
        <Icon aria-hidden="true" className="home-feature-icon" size={14} strokeWidth={1.6} />
        <span className="home-feature-number">
          {number}
          <ArrowUpRight aria-hidden="true" size={10} />
        </span>
      </div>
      <h3 className="home-feature-title">{title}</h3>
      <p className="home-feature-description">{description}</p>
    </Link>
    </TranslatedUi>
  )
}

export default FeatureCard
