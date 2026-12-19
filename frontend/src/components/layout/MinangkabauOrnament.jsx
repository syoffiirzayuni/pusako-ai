function MinangkabauOrnament({ placement }) {
  const patternId = `minangkabau-ornament-${placement}`
  const isFooter = placement === 'bottom'
  const motifColor = isFooter ? '#dcb465' : '#722c40'
  const borderColor = isFooter ? '#f9f3e9' : '#722c40'

  return (
    <div
      aria-hidden="true"
      className={`minangkabau-ornament minangkabau-ornament-${placement}`}
    >
      <svg focusable="false" height="100%" width="100%">
        <defs>
          <pattern
            height="18"
            id={patternId}
            patternUnits="userSpaceOnUse"
            width="72"
          >
            {!isFooter && <rect fill="#f9f3e9" height="18" width="72" />}
            <path d="M0 2H72" stroke="#dcb465" strokeWidth="1.25" />
            <path d="M0 15.5H72" stroke={borderColor} strokeWidth="1.5" />
            <g
              fill="none"
              stroke={motifColor}
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="1.25"
            >
              <path d="m4 14 8-10 8 10m-12 0 4-5 4 5" />
              <path d="M20 14c5 0 6-6 10-8 4 2 5 8 10 8m-8-1c-3-1-3-4 0-5 2 0 3 2 1 3" />
              <path d="m43 14 7-8 7 8m-10 0 3-4 4 4" />
              <path d="M56 14c4 0 5-6 9-8 2 1 3 3 4 5" />
            </g>
            <path
              d="M31 5c1.2 1.7 1.2 2.2 3 2.2-1.5 1.1-1.7 1.6-.8 3.4-1.7-.9-2.1-.9-3.8 0 .9-1.8.7-2.3-.8-3.4 1.8 0 1.8-.5 2.4-2.2Z"
              fill="#dcb465"
            />
            <circle cx="31.2" cy="8.3" fill={motifColor} r=".8" />
          </pattern>
        </defs>
        <rect fill={`url(#${patternId})`} height="100%" width="100%" />
      </svg>
    </div>
  )
}

export default MinangkabauOrnament
