import { useEffect, useRef, useState } from 'react'
import { Music2 } from 'lucide-react'
import { TranslatedUi } from '../../i18n/LanguageContext'

function BackgroundMusic() {
  const audioRef = useRef(null)
  const [isPlaying, setIsPlaying] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const audio = audioRef.current
    if (!audio) return

    audio.volume = 0.3

    const updatePlayback = () => setIsPlaying(!audio.paused)
    const reportAudioError = () => {
      setIsPlaying(false)
      setError('Musik tidak dapat dimuat. Pastikan file audio tersedia.')
    }

    audio.addEventListener('play', updatePlayback)
    audio.addEventListener('pause', updatePlayback)
    audio.addEventListener('error', reportAudioError)

    return () => {
      audio.removeEventListener('play', updatePlayback)
      audio.removeEventListener('pause', updatePlayback)
      audio.removeEventListener('error', reportAudioError)
    }
  }, [])

  const togglePlayback = async () => {
    const audio = audioRef.current
    if (!audio) return

    if (!audio.paused) {
      audio.pause()
      return
    }

    setError('')
    try {
      await audio.play()
    } catch {
      setIsPlaying(false)
      setError('Pemutaran tidak dapat dimulai. Silakan coba lagi.')
    }
  }

  return (
    <TranslatedUi>
    <aside aria-label="Pemutar musik latar" className="background-music">
      <audio
        loop
        preload="none"
        ref={audioRef}
        src="/audio/pusako-theme.mp3"
      />
      <span aria-live="polite" className="sr-only" role="status">
        {error}
      </span>
      <button
        aria-label={isPlaying ? 'Jeda musik' : 'Putar musik'}
        aria-pressed={isPlaying}
        className={`background-music-toggle${isPlaying ? ' is-playing' : ''}`}
        onClick={togglePlayback}
        type="button"
      >
        {isPlaying ? (
          <span aria-hidden="true" className="background-music-equalizer">
            <i />
            <i />
            <i />
            <i />
          </span>
        ) : (
          <Music2 aria-hidden="true" className="background-music-toggle-icon" size={22} />
        )}
      </button>
    </aside>
    </TranslatedUi>
  )
}

export default BackgroundMusic
