import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, ArrowRight, BookOpenText, Check, House, LoaderCircle, Map, RefreshCw, Sparkles, Waves, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { apiRequest } from '../services/apiClient'
import { TranslatedUi } from '../i18n/LanguageContext'

const references = [
  { id: '[1]', title: 'Pusako tinggi dan gadai', source: 'Khairuddin dkk. · El-Usrah: Jurnal Hukum Keluarga · hlm. 564' },
  { id: '[2]', title: 'Asal-usul pusako randah', source: "Halimatussa'diyah dkk. · HTS Teologiese Studies · 80(1), 2024" },
]

const gadaiConditions = [
  ['Maik tabuju di ateh rumah', 'Biaya penyelenggaraan pemakaman anggota kaum.'],
  ['Rumah gadang katirisan', 'Perbaikan rumah gadang yang rusak atau bocor.'],
  ['Gadih gadang indak balaki', 'Biaya pernikahan perempuan dewasa dalam kaum.'],
  ['Mananggakan gala pusako', 'Biaya pengangkatan gelar pusaka kaum.'],
]

function mapAsset(asset) {
  if (
    !asset
    || asset.id == null
    || typeof asset.nama_aset !== 'string'
    || !asset.nama_aset.trim()
    || typeof asset.jenis_aset !== 'string'
    || !asset.jenis_aset.trim()
  ) {
    throw new Error('Backend mengembalikan data aset dengan ID, nama, atau jenis yang tidak valid.')
  }

  return {
    ...asset,
    id: String(asset.id),
    name: asset.nama_aset,
    type: asset.jenis_aset,
  }
}

function mapPeople(people) {
  if (!Array.isArray(people)) {
    throw new Error('Backend tidak mengembalikan daftar Person yang valid.')
  }

  return Object.fromEntries(people.map((person) => {
    if (person?.id == null || typeof person.nama !== 'string' || !person.nama.trim()) {
      throw new Error('Data Person dari backend tidak memiliki ID atau nama yang valid.')
    }
    return [String(person.id), person.nama]
  }))
}

function getPersonLabel(personId, peopleById) {
  if (personId == null) return 'Belum tercatat'
  return peopleById[String(personId)] || `ID ${personId}`
}

function formatAssetValue(value) {
  if (value == null || value === '') return 'Belum tersedia'
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  return JSON.stringify(value)
}

function getAssetIcon(type) {
  const normalizedType = type.toLocaleLowerCase('id')
  if (normalizedType.includes('sawah') || normalizedType.includes('air')) return Waves
  if (normalizedType.includes('bangunan') || normalizedType.includes('rumah')) return House
  return Map
}

function getCategoryTone(category) {
  const normalizedCategory = category?.toLocaleLowerCase('id')
  if (normalizedCategory === 'pusako tinggi') return 'high'
  if (normalizedCategory === 'pusako rendah') return 'low'
  return 'ask'
}

function HaratoPage() {
  const [assets, setAssets] = useState([])
  const [peopleById, setPeopleById] = useState({})
  const [selectedId, setSelectedId] = useState(null)
  const [selectedAssetDetails, setSelectedAssetDetails] = useState(null)
  const [assetsLoading, setAssetsLoading] = useState(true)
  const [assetsError, setAssetsError] = useState('')
  const [peopleError, setPeopleError] = useState('')
  const [detailsLoading, setDetailsLoading] = useState(false)
  const [detailsError, setDetailsError] = useState('')
  const [detailReloadToken, setDetailReloadToken] = useState(0)
  const [conditionAnswers, setConditionAnswers] = useState({})
  const [showReferences, setShowReferences] = useState(false)
  const [showAssistant, setShowAssistant] = useState(false)
  const [assistantQuestion, setAssistantQuestion] = useState('')
  const [assistantAnswer, setAssistantAnswer] = useState('')
  const [notice, setNotice] = useState('')
  const selected = assets.find((asset) => asset.id === selectedId) ?? null
  const activeAsset = selectedAssetDetails?.id === selectedId ? selectedAssetDetails : selected
  const selectedConditionAnswers = conditionAnswers[selectedId] ?? []
  const fulfilledConditions = selectedConditionAnswers.filter((answer) => answer === 'Ya').length
  const assistantSuggestions = activeAsset
    ? [`Apa yang perlu ditanyakan tentang ${activeAsset.name.toLocaleLowerCase('id')}?`, 'Siapa yang perlu dilibatkan?']
    : []
  const assetFields = activeAsset
    ? [
      ['Jenis aset', activeAsset.jenis_aset],
      ['Kategori', activeAsset.kategori],
      ['Lokasi', activeAsset.lokasi],
      ['Deskripsi', activeAsset.deskripsi],
      ['Pemilik', getPersonLabel(activeAsset.pemilik_id, peopleById)],
      ['Asal-usul', activeAsset.asal_usul],
      ['Pengelola', getPersonLabel(activeAsset.pengelola_id, peopleById)],
      ['Status', activeAsset.status],
      ['Sumber informasi', activeAsset.sumber_informasi],
      ['Dibuat', activeAsset.created_at],
    ]
    : []

  const refreshAssets = useCallback(async (showSuccessNotice = false) => {
    setAssetsLoading(true)
    setAssetsError('')
    setPeopleError('')
    try {
      const [assetResult, peopleResult] = await Promise.allSettled([
        apiRequest('/assets/'),
        apiRequest('/persons/'),
      ])
      if (assetResult.status === 'rejected') throw assetResult.reason
      if (!Array.isArray(assetResult.value)) {
        throw new Error('Backend tidak mengembalikan daftar aset dalam format array.')
      }

      const loadedAssets = assetResult.value.map(mapAsset)
      setAssets(loadedAssets)
      setSelectedId((current) => (
        loadedAssets.some((asset) => asset.id === current)
          ? current
          : loadedAssets[0]?.id ?? null
      ))
      setSelectedAssetDetails(null)
      setDetailReloadToken((current) => current + 1)

      if (peopleResult.status === 'fulfilled') {
        try {
          setPeopleById(mapPeople(peopleResult.value))
        } catch (error) {
          setPeopleById({})
          setPeopleError(error instanceof Error ? error.message : 'Daftar Person tidak valid.')
        }
      } else {
        setPeopleById({})
        setPeopleError(
          peopleResult.reason instanceof Error
            ? peopleResult.reason.message
            : 'Nama pemilik dan pengelola tidak dapat dimuat.',
        )
      }

      if (showSuccessNotice) setNotice('Daftar aset berhasil dimuat ulang dari backend.')
    } catch (error) {
      setAssetsError(error instanceof Error ? error.message : 'Terjadi kesalahan saat memuat aset.')
      if (showSuccessNotice) setNotice('')
    } finally {
      setAssetsLoading(false)
    }
  }, [])

  useEffect(() => {
    refreshAssets()
  }, [refreshAssets])

  useEffect(() => {
    if (!selectedId) {
      setSelectedAssetDetails(null)
      setDetailsLoading(false)
      setDetailsError('')
      return undefined
    }

    let active = true
    setSelectedAssetDetails(null)
    setDetailsLoading(true)
    setDetailsError('')
    apiRequest(`/assets/${selectedId}`)
      .then((response) => {
        if (!active) return
        const detail = mapAsset(response)
        if (detail.id !== selectedId) {
          throw new Error('Backend mengembalikan detail aset yang tidak sesuai dengan pilihan.')
        }
        setSelectedAssetDetails(detail)
      })
      .catch((error) => {
        if (!active) return
        setDetailsError(error instanceof Error ? error.message : 'Detail aset gagal dimuat.')
      })
      .finally(() => {
        if (active) setDetailsLoading(false)
      })

    return () => {
      active = false
    }
  }, [selectedId, detailReloadToken])

  function askAssistant(event) {
    event.preventDefault()
    if (!assistantQuestion.trim() || !activeAsset) return
    setAssistantAnswer(/nilai|harga/i.test(assistantQuestion) ? 'insufficient' : 'example')
  }

  return (
    <TranslatedUi>
    <main className="harato-page">
      <div className="harato-container">
        <header className="harato-intro">
          <p className="harato-eyebrow">02 / Asal-usul aset</p>
          <h1>Harato Saya</h1>
          <p>Telusuri asal-usul harta kaum sebelum menentukan langkah selanjutnya.</p>
        </header>

        <div className="harato-kaum-banner">
          <span>Aset yang tercatat di backend</span>
          <Link className="harato-ranji-link" to="/ranji">
            Lihat Ranji <ArrowRight aria-hidden="true" size={9} />
          </Link>
        </div>

        <div className="harato-layout">
          <aside aria-label="Daftar aset" className="harato-assets">
            <div className="harato-assets-heading">
              <h2>Daftar aset</h2>
              <span>{assets.length} ASET</span>
              <button
                aria-label="Muat ulang daftar aset"
                className="harato-reload-button"
                disabled={assetsLoading}
                onClick={() => refreshAssets(true)}
                type="button"
              >
                <RefreshCw aria-hidden="true" className={assetsLoading ? 'harato-spinner' : ''} size={13} />
                Muat ulang
              </button>
            </div>
            {assetsError && (
              <p aria-live="assertive" className="harato-error">
                <AlertCircle aria-hidden="true" size={15} />
                <span>Gagal memuat daftar aset terbaru dari backend: {assetsError}</span>
              </p>
            )}
            {peopleError && assets.some((asset) => asset.pemilik_id != null || asset.pengelola_id != null) && (
              <p className="harato-data-warning">
                Nama pemilik/pengelola tidak dapat dimuat; ID relasi akan ditampilkan. {peopleError}
              </p>
            )}
            <div className="harato-assets-list">
              {assetsLoading && !assets.length
                ? <p className="harato-empty-state"><LoaderCircle aria-hidden="true" className="harato-spinner" size={16} /> Memuat data aset...</p>
                : !assets.length && !assetsError
                  ? <p className="harato-empty-state">Belum ada data aset dari backend.</p>
                  : assets.map((asset) => {
                    const active = selectedId === asset.id
                    const AssetIcon = getAssetIcon(asset.jenis_aset)
                    return (
                      <button
                        aria-pressed={active}
                        className={`harato-asset-card${active ? ' harato-asset-card-active' : ''}`}
                        key={asset.id}
                        onClick={() => {
                          setSelectedId(asset.id)
                          setNotice('')
                          setAssistantQuestion('')
                          setAssistantAnswer('')
                        }}
                        type="button"
                      >
                        <span className="harato-asset-icon"><AssetIcon aria-hidden="true" size={12} /></span>
                        <span className="harato-asset-content">
                          <span className="harato-asset-id">ID {asset.id} · {asset.jenis_aset}</span>
                          <span className="harato-asset-name">{asset.name}</span>
                          <span className="harato-asset-origin">
                            Pemilik: {getPersonLabel(asset.pemilik_id, peopleById)}
                          </span>
                          <span className="harato-asset-tags">
                            <span className={`harato-classification-tag harato-classification-${getCategoryTone(asset.kategori)}`}>
                              {formatAssetValue(asset.kategori)}
                            </span>
                          </span>
                        </span>
                        <ArrowRight aria-hidden="true" className="harato-asset-arrow" size={10} />
                      </button>
                    )
                  })}
            </div>
          </aside>

          <div className="harato-detail-column">
            <section aria-live="polite" className="harato-panel harato-origin-panel">
              {activeAsset
                ? (
                  <>
                    <div className="harato-detail-heading">
                      <div>
                        <p className="harato-eyebrow">Aset #{activeAsset.id} / {activeAsset.jenis_aset}</p>
                        <h2>{activeAsset.name}</h2>
                      </div>
                      <span className="harato-draft-tag">{formatAssetValue(activeAsset.status)}</span>
                    </div>

                    <div className="harato-supporting">
                      <h3>Informasi aset</h3>
                      {detailsLoading && (
                        <p className="harato-data-status"><LoaderCircle aria-hidden="true" className="harato-spinner" size={14} /> Memuat detail aset...</p>
                      )}
                      {detailsError && (
                        <p aria-live="assertive" className="harato-error">
                          <AlertCircle aria-hidden="true" size={15} />
                          <span>Detail aset gagal dimuat: {detailsError}</span>
                          <button aria-label="Coba muat ulang detail aset" onClick={() => setDetailReloadToken((current) => current + 1)} type="button">Coba lagi</button>
                        </p>
                      )}
                      <div className="harato-prompts">
                        {assetFields.map(([label, value]) => (
                          <div className="harato-prompt" key={label}>
                            <span>{label}</span>
                            <span className="harato-prompt-value">{formatAssetValue(value)}</span>
                          </div>
                        ))}
                      </div>
                      {peopleError && (activeAsset.pemilik_id != null || activeAsset.pengelola_id != null) && (
                        <p className="harato-data-warning">
                          Nama pemilik/pengelola tidak tersedia; yang ditampilkan adalah ID relasi.
                        </p>
                      )}
                      <button className="harato-update-button" onClick={() => {
                        setNotice('Klasifikasi AI belum terhubung. Tidak ada perubahan yang dikirim ke backend.')
                      }} type="button">
                        <Sparkles aria-hidden="true" size={9} /> Perbarui klasifikasi
                      </button>
                      {notice && <p aria-live="polite" className="harato-notice">{notice}</p>}
                    </div>
                  </>
                )
                : (
                  <p className="harato-empty-state">
                    {assetsLoading
                      ? <><LoaderCircle aria-hidden="true" className="harato-spinner" size={16} /> Memuat detail aset...</>
                      : assetsError
                        ? 'Detail aset tidak tersedia karena daftar aset gagal dimuat.'
                        : 'Pilih aset untuk melihat detailnya.'}
                  </p>
                )}
            </section>

            {activeAsset && (
              <section className="harato-classification-panel">
                <p className="harato-classification-eyebrow">Kategori aset · data backend</p>
                <h2>{formatAssetValue(activeAsset.kategori)}</h2>
                <span className="harato-backend-status">Status: {formatAssetValue(activeAsset.status)}</span>
                <p>
                  Jenis: {activeAsset.jenis_aset}. Lokasi: {formatAssetValue(activeAsset.lokasi)}.
                </p>
                <button className="harato-source-button" onClick={() => setShowReferences(true)} type="button">
                  <BookOpenText aria-hidden="true" size={9} /> Baca rujukan adat umum <ArrowRight aria-hidden="true" size={8} />
                </button>
              </section>
            )}

            {activeAsset && <section className="harato-panel harato-conditions-panel">
              <div className="harato-conditions-heading">
                <div>
                  <p className="harato-eyebrow">Catatan lokal · bukan data backend</p>
                  <h2>Cek Syarat Gadai</h2>
                </div>
                <span className="harato-condition-count">Ya: {fulfilledConditions} dari {gadaiConditions.length}</span>
              </div>
              <p className="harato-conditions-description">
                Backend belum menyediakan daftar syarat gadai atau hasil verifikasi. Checklist ini hanya catatan sesi dan tidak menentukan status adat.
              </p>
              <ul className="harato-condition-list">
                {gadaiConditions.map(([condition, explanation], index) => {
                  const answer = selectedConditionAnswers[index] ?? 'Belum diisi'
                  return (
                    <li key={condition}>
                      <button
                        aria-pressed={answer === 'Ya'}
                        className="harato-condition-toggle"
                        onClick={() => setConditionAnswers((current) => {
                          const currentAnswers = [...(current[selectedId] ?? [])]
                          currentAnswers[index] = currentAnswers[index] === 'Ya' ? 'Tidak' : 'Ya'
                          return { ...current, [selectedId]: currentAnswers }
                        })}
                        type="button"
                      >
                        <span className={`harato-condition-check${answer === 'Ya' ? ' harato-condition-yes' : ''}`}>
                          {answer === 'Ya' ? <Check aria-hidden="true" size={9} /> : answer === 'Tidak' ? '–' : '·'}
                        </span>
                        <span className="harato-condition-copy">
                          <strong>{condition}</strong>
                          <span>{explanation}</span>
                        </span>
                        <span className={`harato-condition-answer${answer === 'Ya' ? ' harato-condition-answer-yes' : ''}`}>{answer}</span>
                      </button>
                    </li>
                  )
                })}
              </ul>
              <div className="harato-adat-note">
                <strong>Adat Salingka Nagari</strong>
                <span>Catatan checklist hanya berlaku di sesi ini dan tidak disimpan ke backend. Konfirmasikan riwayat serta ketentuan setempat kepada kaum dan ninik mamak/KAN.</span>
              </div>
            </section>}

            <div className="harato-actions">
              <Link className="harato-discuss-button" to="/musyawarah">
                <ArrowRight aria-hidden="true" size={10} /> Bahas di Ruang Musyawarah
              </Link>
              <button className="harato-ask-button" disabled={!activeAsset} onClick={() => setShowAssistant(true)} type="button">
                <Sparkles aria-hidden="true" size={10} /> Tanya AI tentang aset ini
              </button>
            </div>
          </div>
        </div>
      </div>

      {showReferences && (
        <div className="modal-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setShowReferences(false)
        }}>
          <section aria-labelledby="reference-dialog-title" aria-modal="true" className="modal-panel" role="dialog">
            <p className="eyebrow">Rujukan umum</p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-ink" id="reference-dialog-title">Bahan bacaan adat</h2>
            <div className="mt-4 divide-y divide-[#e6d9c9]">
              {references.map((reference) => (
                <article className="py-3" key={reference.id}>
                  <p className="text-[10px] font-semibold text-maroon">{reference.id}</p>
                  <h3 className="mt-1 text-sm font-semibold text-ink">{reference.title}</h3>
                  <p className="mt-1 text-xs leading-5 text-stone-600">{reference.source}</p>
                </article>
              ))}
            </div>
            <p className="mt-3 text-[10px] leading-5 text-stone-500">
              Rujukan ini disertakan sebagai konteks awal. Periksa sumber dan penerapannya bersama pemangku adat.
            </p>
            <div className="mt-5 flex justify-end">
              <button className="button button-primary" onClick={() => setShowReferences(false)} type="button">Tutup</button>
            </div>
          </section>
        </div>
      )}
      {showAssistant && activeAsset && (
        <div className="modal-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setShowAssistant(false)
        }}>
          <section aria-labelledby="asset-assistant-title" aria-modal="true" className="modal-panel" role="dialog">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="eyebrow">Asisten adat / Aset #{activeAsset.id}</p>
                <h2 className="mt-2 font-display text-2xl font-semibold text-ink" id="asset-assistant-title">Tanya AI tentang aset ini</h2>
                <p className="mt-1 text-[10px] text-stone-500">{activeAsset.name}</p>
              </div>
              <button aria-label="Tutup" className="rounded-full border border-stone-300 p-2 text-stone-600" onClick={() => setShowAssistant(false)} type="button">
                <X size={17} />
              </button>
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              {assistantSuggestions.map((suggestion) => (
                <button className="segment-button text-left" key={suggestion} onClick={() => {
                  setAssistantQuestion(suggestion)
                  setAssistantAnswer('')
                }} type="button">
                  {suggestion}
                </button>
              ))}
            </div>
            <form className="mt-4" onSubmit={askAssistant}>
              <label className="field-label" htmlFor="asset-question">Pertanyaan</label>
              <textarea className="field-control min-h-24 resize-y" id="asset-question" onChange={(event) => {
                setAssistantQuestion(event.target.value)
                setAssistantAnswer('')
              }} placeholder="Tulis pertanyaan tentang aset..." value={assistantQuestion} />
              <button className="button button-primary mt-3" type="submit">Tanya</button>
            </form>
            {assistantAnswer && (
              <div className="mt-4 border border-[#e6d9c9] bg-[#f9f3e9] p-3">
                <p className="eyebrow">{assistantAnswer === 'insufficient' ? 'Rujukan tidak mencukupi' : 'Jawaban contoh'}</p>
                <p className="mt-2 text-xs leading-6 text-stone-700">
                  {assistantAnswer === 'insufficient'
                    ? 'Catatan ini tidak menyediakan dasar untuk menentukan nilai gadai. Tinjau riwayat aset dan konsultasikan ketentuan setempat dengan ninik mamak/KAN.'
                    : activeAsset.deskripsi || activeAsset.asal_usul || 'Deskripsi dan asal-usul aset belum tersedia pada data backend.'}
                </p>
                <p className="mt-2 text-[10px] text-stone-500">
                  {assistantAnswer === 'insufficient' ? 'Tidak ada angka atau saran transaksi yang dapat disimpulkan.' : 'Jawaban contoh hanya menggunakan informasi aset yang tersedia.'}
                </p>
              </div>
            )}
            <p className="mt-3 text-[10px] leading-5 text-stone-500">
              Jawaban ini hanya contoh dari prototype; tidak ada permintaan AI yang dikirim.
            </p>
          </section>
        </div>
      )}
    </main>
    </TranslatedUi>
  )
}

export default HaratoPage
