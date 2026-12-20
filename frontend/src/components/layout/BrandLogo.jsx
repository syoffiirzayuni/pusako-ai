function BrandLogo({ className = '', markOnly = false }) {
  const image = (
    <img
      alt=""
      aria-hidden="true"
      className={`brand-logo${markOnly ? ' brand-logo-mark' : ''}`}
      height="50"
      src="/assets/pusako-logo.webp"
      width="76"
    />
  )

  if (!markOnly) return image

  return (
    <span aria-hidden="true" className={`brand-logo-frame ${className}`.trim()}>
      {image}
    </span>
  )
}

export default BrandLogo
