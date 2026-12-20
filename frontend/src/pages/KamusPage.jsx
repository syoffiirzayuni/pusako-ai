import { useEffect, useState } from 'react'
import { AlertCircle, ArrowRight, ArrowUpRight, BookOpenText, LoaderCircle, RefreshCw, Search, X } from 'lucide-react'
import { apiRequest } from '../services/apiClient'
import { TranslatedUi } from '../i18n/LanguageContext'

function mapTerm(term) {
  if (
    !term
    || !Number.isInteger(term.id)
    || typeof term.name !== 'string'
    || !term.name.trim()
    || typeof term.category !== 'string'
    || typeof term.minang_definition !== 'string'
    || typeof term.indonesia_definition !== 'string'
  ) {
    throw new Error('Backend mengembalikan data istilah adat yang tidak valid.')
  }

  const literatureReferences = term.literature_references ?? []
  if (!Array.isArray(literatureReferences)) {
    throw new Error(`Daftar rujukan untuk istilah “${term.name}” tidak valid.`)
  }

  return {
    id: term.id,
    name: term.name,
    category: term.category,
    minangDefinition: term.minang_definition,
    indonesiaDefinition: term.indonesia_definition,
    example: term.example ?? '',
    explanation: term.explanation ?? '',
    literatureReferences: literatureReferences.map(mapReference),
  }
}

function mapReference(reference) {
  if (
    !reference
    || !Number.isInteger(reference.id)
    || typeof reference.reference_code !== 'string'
    || typeof reference.title !== 'string'
  ) {
    throw new Error('Backend mengembalikan data rujukan yang tidak valid.')
  }

  return {
    id: reference.id,
    referenceCode: reference.reference_code,
    title: reference.title,
    sourceDetail: reference.source_detail ?? '',
  }
}

function KamusPage() {
  const [terms, setTerms] = useState([])
  const [categories, setCategories] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [selectedTerm, setSelectedTerm] = useState(null)
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState('')
  const [listLoading, setListLoading] = useState(true)
  const [listError, setListError] = useState('')
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState('')
  const [references, setReferences] = useState([])
  const [referencesLoading, setReferencesLoading] = useState(false)
  const [referencesError, setReferencesError] = useState('')
  const [dialog, setDialog] = useState('')
  const [listReloadToken, setListReloadToken] = useState(0)
  const [detailReloadToken, setDetailReloadToken] = useState(0)

  useEffect(() => {
    let active = true
    const timer = window.setTimeout(async () => {
      setListLoading(true)
      setListError('')

      try {
        const params = new URLSearchParams()
        if (query.trim()) params.set('search', query.trim())
        if (category) params.set('category', category)
        const queryString = params.toString()
        const response = await apiRequest(`/kamus${queryString ? `?${queryString}` : ''}`)
        if (!Array.isArray(response)) {
          throw new Error('Backend tidak mengembalikan daftar istilah dalam format array.')
        }

        const loadedTerms = response.map(mapTerm)
        if (!active) return

        setTerms(loadedTerms)
        if (!query.trim() && !category) {
          setCategories([...new Set(loadedTerms.map((term) => term.category))].sort((a, b) => a.localeCompare(b, 'id')))
        }
        setSelectedId((currentId) => (
          loadedTerms.some((term) => term.id === currentId)
            ? currentId
            : loadedTerms[0]?.id ?? null
        ))
      } catch (error) {
        if (!active) return
        setListError(error instanceof Error ? error.message : 'Daftar istilah gagal dimuat.')
      } finally {
        if (active) setListLoading(false)
      }
    }, query ? 250 : 0)

    return () => {
      active = false
      window.clearTimeout(timer)
    }
  }, [query, category, listReloadToken])

  useEffect(() => {
    if (selectedId == null) {
      setSelectedTerm(null)
      setDetailLoading(false)
      setDetailError('')
      return undefined
    }

    let active = true
    setSelectedTerm(null)
    setDetailLoading(true)
    setDetailError('')

    apiRequest(`/kamus/${selectedId}`)
      .then((response) => {
        if (!active) return
        const detail = mapTerm(response)
        if (detail.id !== selectedId) {
          throw new Error('Backend mengembalikan detail istilah yang tidak sesuai.')
        }
        setSelectedTerm(detail)
      })
      .catch((error) => {
        if (!active) return
        setDetailError(error instanceof Error ? error.message : 'Detail istilah gagal dimuat.')
      })
      .finally(() => {
        if (active) setDetailLoading(false)
      })

    return () => {
      active = false
    }
  }, [selectedId, detailReloadToken])

  async function loadReferences() {
    setDialog('reference')
    setReferences([])
    setReferencesError('')
    setReferencesLoading(true)

    try {
      const response = await apiRequest('/references')
      if (!Array.isArray(response)) {
        throw new Error('Backend tidak mengembalikan daftar rujukan dalam format array.')
      }
      setReferences(response.map(mapReference))
    } catch (error) {
      setReferencesError(error instanceof Error ? error.message : 'Daftar rujukan gagal dimuat.')
    } finally {
      setReferencesLoading(false)
    }
  }

  const visibleReferences = selectedTerm
    ? references.filter((reference) => selectedTerm.literatureReferences.some(
      (termReference) => termReference.referenceCode === reference.referenceCode,
    ))
    : []

  return (
    <TranslatedUi>
    <main className="kamus-page">
      <div className="kamus-container">
        <header className="kamus-intro">
          <p className="kamus-eyebrow">04 / Rujukan adat</p>
          <h1>Kamus Adat</h1>
          <p>Kenali istilah Minangkabau dalam dua bahasa, dengan contoh dan rujukan yang bisa ditelusuri.</p>
        </header>

        <div className="kamus-layout">
          <section aria-label="Pencarian dan daftar istilah adat" className="kamus-list-panel">
            <div className="kamus-list-heading">
              <div>
                <h2>Daftar istilah</h2>
                <p>{terms.length} istilah dari backend</p>
              </div>
              <button
                aria-label="Muat ulang daftar istilah"
                className="kamus-reload-button"
                disabled={listLoading}
                onClick={() => setListReloadToken((current) => current + 1)}
                type="button"
              >
                <RefreshCw aria-hidden="true" className={listLoading ? 'kamus-spinner' : ''} size={13} />
                Muat ulang
              </button>
            </div>

            <label className="kamus-search">
              <span className="sr-only">Cari istilah adat</span>
              <Search aria-hidden="true" size={14} />
              <input
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Cari istilah atau definisi..."
                value={query}
              />
            </label>

            <div aria-label="Filter kategori istilah" className="kamus-categories">
              <button aria-pressed={!category} onClick={() => setCategory('')} type="button">Semua</button>
              {categories.map((item) => (
                <button
                  aria-pressed={category === item}
                  key={item}
                  onClick={() => setCategory(item)}
                  type="button"
                >
                  {item}
                </button>
              ))}
            </div>

            {listError && (
              <p aria-live="assertive" className="kamus-error">
                <AlertCircle aria-hidden="true" size={15} />
                <span>Daftar istilah gagal dimuat: {listError}</span>
                <button onClick={() => setListReloadToken((current) => current + 1)} type="button">Coba lagi</button>
              </p>
            )}

            <div aria-busy={listLoading} aria-label="Daftar istilah" className="kamus-term-list">
              {listLoading && terms.length === 0 && (
                <p className="kamus-state">
                  <LoaderCircle aria-hidden="true" className="kamus-spinner" size={16} />
                  Memuat istilah adat...
                </p>
              )}
              {!listLoading && !listError && terms.length === 0 && (
                <p className="kamus-empty">
                  {query.trim() || category
                    ? 'Tidak ada istilah dari backend yang cocok dengan pencarian atau kategori ini.'
                    : 'Belum ada istilah adat pada backend.'}
                </p>
              )}
              {terms.map((term) => (
                <button
                  aria-pressed={selectedId === term.id}
                  className={`kamus-term${selectedId === term.id ? ' kamus-term-active' : ''}`}
                  key={term.id}
                  onClick={() => setSelectedId(term.id)}
                  type="button"
                >
                  <span>
                    <span className="kamus-term-name">{term.name}</span>
                    <span className="kamus-term-category">{term.category}</span>
                  </span>
                  {selectedId === term.id
                    ? <span aria-hidden="true" className="kamus-term-current" />
                    : <ArrowRight aria-hidden="true" size={14} />}
                </button>
              ))}
            </div>
          </section>

          <article aria-live="polite" className="kamus-detail">
            {detailLoading && (
              <p className="kamus-state">
                <LoaderCircle aria-hidden="true" className="kamus-spinner" size={16} />
                Memuat detail istilah...
              </p>
            )}
            {detailError && (
              <p aria-live="assertive" className="kamus-error">
                <AlertCircle aria-hidden="true" size={15} />
                <span>Detail istilah gagal dimuat: {detailError}</span>
                <button onClick={() => setDetailReloadToken((current) => current + 1)} type="button">Coba lagi</button>
              </p>
            )}
            {!detailLoading && !detailError && !selectedTerm && (
              <p className="kamus-state">
                {listLoading ? 'Pilih istilah setelah daftar selesai dimuat.' : 'Pilih istilah dari daftar untuk melihat detailnya.'}
              </p>
            )}
            {selectedTerm && !detailError && !detailLoading && (
              <>
                <div className="kamus-detail-heading">
                  <p>{selectedTerm.category} / ID {selectedTerm.id}</p>
                  <h2>{selectedTerm.name}</h2>
                </div>
                <dl className="kamus-translations">
                  <div>
                    <dt>Bahasa Minang</dt>
                    <dd>{selectedTerm.minangDefinition}</dd>
                  </div>
                  <div>
                    <dt>Bahasa Indonesia</dt>
                    <dd>{selectedTerm.indonesiaDefinition}</dd>
                  </div>
                  {selectedTerm.example && (
                    <div className="kamus-example">
                      <dt>Contoh penggunaan</dt>
                      <dd>{selectedTerm.example}</dd>
                    </div>
                  )}
                  {selectedTerm.explanation && (
                    <div className="kamus-explanation">
                      <dt>Penjelasan tambahan</dt>
                      <dd>{selectedTerm.explanation}</dd>
                    </div>
                  )}
                </dl>
                <div className="kamus-references">
                  <p>Referensi sumber</p>
                  {selectedTerm.literatureReferences.length
                    ? (
                      <button className="kamus-reference-button" onClick={loadReferences} type="button">
                        <BookOpenText aria-hidden="true" size={14} />
                        {selectedTerm.literatureReferences.length} rujukan
                        <ArrowUpRight aria-hidden="true" size={13} />
                      </button>
                    )
                    : <p className="kamus-reference-empty">Belum ada rujukan yang ditautkan pada istilah ini.</p>}
                </div>
              </>
            )}
          </article>
        </div>

        <aside className="kamus-adat-note">
          <strong>Adat Salingka Nagari</strong>
          <span>Makna dan praktik dapat berbeda menurut nagari. Gunakan rujukan sebagai titik awal, bukan keputusan adat.</span>
        </aside>
      </div>

      {dialog === 'reference' && (
        <div
          className="modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setDialog('')
          }}
        >
          <section aria-labelledby="dictionary-dialog-title" aria-modal="true" className="modal-panel" role="dialog">
            <div className="kamus-dialog-heading">
              <div>
                <p className="eyebrow">Catatan sumber</p>
                <h2 id="dictionary-dialog-title">Rujukan adat</h2>
              </div>
              <button
                aria-label="Tutup"
                className="kamus-dialog-close"
                onClick={() => setDialog('')}
                type="button"
              >
                <X aria-hidden="true" size={17} />
              </button>
            </div>
            <p className="kamus-reference-intro">
              Rujukan yang ditautkan pada entri <strong>{selectedTerm?.name}</strong>:
            </p>
            {referencesLoading && (
              <p className="kamus-state">
                <LoaderCircle aria-hidden="true" className="kamus-spinner" size={16} />
                Memuat daftar rujukan...
              </p>
            )}
            {referencesError && (
              <p aria-live="assertive" className="kamus-error">
                <AlertCircle aria-hidden="true" size={15} />
                <span>Daftar rujukan gagal dimuat: {referencesError}</span>
                <button onClick={loadReferences} type="button">Coba lagi</button>
              </p>
            )}
            {!referencesLoading && !referencesError && visibleReferences.length === 0 && (
              <p className="kamus-empty">Tidak ada rujukan untuk istilah ini pada data backend.</p>
            )}
            {!referencesLoading && !referencesError && visibleReferences.length > 0 && (
              <div className="kamus-reference-list">
                {visibleReferences.map((reference) => (
                  <article key={reference.id}>
                    <p className="kamus-reference-title">{reference.referenceCode} · {reference.title}</p>
                    {reference.sourceDetail && <p>{reference.sourceDetail}</p>}
                  </article>
                ))}
              </div>
            )}
            <div className="kamus-dialog-actions">
              <button className="button button-outline" onClick={() => setDialog('')} type="button">Tutup</button>
            </div>
          </section>
        </div>
      )}
    </main>
    </TranslatedUi>
  )
}

export default KamusPage
