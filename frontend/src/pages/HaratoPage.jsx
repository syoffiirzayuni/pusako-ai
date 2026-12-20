import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertCircle, ArrowRight, BookOpenText, Check, House, LoaderCircle, Map, Pencil, RefreshCw, Sparkles, Trash2, Waves, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { apiRequest } from '../services/apiClient'
import { extractOriginPlainText, extractOriginText } from '../utils/assetFormat'
import { getActiveStoryId, subscribeActiveStoryId } from '../utils/storySession'
import { TranslatedUi } from '../i18n/LanguageContext'

const assetCategoryOptions = [
  'Belum Diklasifikasikan',
  'Pusako Tinggi',
  'Pusako Rendah',
]

const assetStatusOptions = [
  { value: 'belum diverifikasi', label: 'Belum diverifikasi' },
  { value: 'terverifikasi', label: 'Terverifikasi' },
  { value: 'ditolak', label: 'Ditolak' },
]

const classificationToDbCategory = {
  pusako_tinggi: 'Pusako Tinggi',
  pusako_randah: 'Pusako Rendah',
  belum_dapat_ditentukan: 'Belum Diklasifikasikan',
}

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

const classificationLabels = {
  pusako_tinggi: 'Pusako Tinggi',
  pusako_randah: 'Pusako Rendah',
  belum_dapat_ditentukan: 'Belum Dapat Ditentukan',
}

function buildClassificationStory(asset, peopleById) {
  if (!asset) return ''
  const parts = [`Aset bernama ${asset.name} berjenis ${asset.jenis_aset}.`]
  if (asset.lokasi) parts.push(`Lokasinya di ${asset.lokasi}.`)
  if (asset.deskripsi) parts.push(`Deskripsi: ${asset.deskripsi}.`)
  const originText = extractOriginPlainText(asset.asal_usul)
  if (originText) parts.push(`Asal-usul dan bukti yang tercatat: ${originText}.`)
  if (asset.pemilik_id != null && peopleById[String(asset.pemilik_id)]) {
    parts.push(`Pemilik yang tercatat adalah ${peopleById[String(asset.pemilik_id)]}.`)
  }
  if (asset.pengelola_id != null && peopleById[String(asset.pengelola_id)]) {
    parts.push(`Pengelola yang tercatat adalah ${peopleById[String(asset.pengelola_id)]}.`)
  }
  return parts.join(' ').slice(0, 20000)
}

function buildAssistantQuestion(question, asset) {
  const trimmed = question.trim()
  if (!asset) return trimmed.slice(0, 4000)
  const combined = `Terkait ${asset.jenis_aset}: ${trimmed}`
  return combined.length <= 4000 ? combined : trimmed.slice(0, 4000)
}

function validateClassificationResponse(payload) {
  if (
    !payload
    || typeof payload !== 'object'
    || !(payload.classification in classificationLabels)
    || typeof payload.summary !== 'string'
    || typeof payload.reasoning !== 'string'
    || typeof payload.insufficient_evidence !== 'boolean'
    || !Array.isArray(payload.asset_facts)
    || !Array.isArray(payload.fulfilled_conditions)
    || !Array.isArray(payload.unfulfilled_conditions)
    || !Array.isArray(payload.unknown_conditions)
    || !Array.isArray(payload.sources)
    || !Array.isArray(payload.clarification_questions)
  ) {
    throw new Error('Backend mengembalikan hasil klasifikasi AI yang tidak valid.')
  }
  return payload
}

function validateAssistantResponse(payload) {
  if (
    !payload
    || typeof payload !== 'object'
    || typeof payload.answer !== 'string'
    || !Array.isArray(payload.sources)
    || typeof payload.needs_clarification !== 'boolean'
    || !Array.isArray(payload.clarifying_questions)
    || typeof payload.insufficient_context !== 'boolean'
  ) {
    throw new Error('Backend mengembalikan hasil asisten AI yang tidak valid.')
  }
  return payload
}

function formatSourceLocation(source) {
  const parts = [source.source_code, source.source_filename].filter(Boolean)
  if (source.page_number != null) parts.push(`hlm. ${source.page_number}`)
  return parts.join(' · ')
}

function AssetFormDialog({ asset, peopleOptions, onClose, onSave }) {
  const [namaAset, setNamaAset] = useState(asset?.nama_aset ?? '')
  const [jenisAset, setJenisAset] = useState(asset?.jenis_aset ?? '')
  const [kategori, setKategori] = useState(asset?.kategori ?? 'Belum Diklasifikasikan')
  const [lokasi, setLokasi] = useState(asset?.lokasi ?? '')
  const [deskripsi, setDeskripsi] = useState(asset?.deskripsi ?? '')
  const [asalUsul, setAsalUsul] = useState(extractOriginPlainText(asset?.asal_usul ?? ''))
  const [pemilikId, setPemilikId] = useState(asset?.pemilik_id != null ? String(asset.pemilik_id) : '')
  const [pengelolaId, setPengelolaId] = useState(asset?.pengelola_id != null ? String(asset.pengelola_id) : '')
  const [sumberInformasi, setSumberInformasi] = useState(asset?.sumber_informasi ?? '')
  const [status, setStatus] = useState(asset?.status?.toLowerCase() ?? 'belum diverifikasi')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()
    if (!namaAset.trim() || !jenisAset.trim()) {
      setError('Nama aset dan jenis aset wajib diisi.')
      return
    }
    setSaving(true)
    setError('')
    try {
      const payload = {
        nama_aset: namaAset.trim(),
        jenis_aset: jenisAset.trim(),
        kategori: kategori || null,
        lokasi: lokasi.trim() || null,
        deskripsi: deskripsi.trim() || null,
        asal_usul: asalUsul.trim() || null,
        pemilik_id: pemilikId ? Number(pemilikId) : null,
        pengelola_id: pengelolaId ? Number(pengelolaId) : null,
        sumber_informasi: sumberInformasi.trim() || null,
        ...(asset ? { status } : {}),
      }
      await onSave(asset ? asset.id : null, payload)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menyimpan data aset.')
      setSaving(false)
    }
  }

  return (
    <TranslatedUi>
      <div
        className="modal-backdrop"
        onMouseDown={(event) => {
          if (event.target === event.currentTarget && !saving) onClose()
        }}
      >
        <section aria-labelledby="asset-form-title" aria-modal="true" className="modal-panel" role="dialog">
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="eyebrow">{asset ? `Edit aset · #${asset.id}` : 'Catat aset baru'}</p>
              <h2 className="mt-2 font-display text-2xl font-semibold text-ink" id="asset-form-title">
                {asset ? 'Perbarui data aset' : 'Tambah aset'}
              </h2>
            </div>
            <button aria-label="Tutup" className="rounded-full border border-stone-300 p-2 text-stone-600" disabled={saving} onClick={onClose} type="button">
              <X size={17} />
            </button>
          </div>
          <form className="mt-4 space-y-3" onSubmit={handleSubmit}>
            <label className="block">
              <span className="field-label">Nama aset</span>
              <input className="field-control" disabled={saving} onChange={(event) => setNamaAset(event.target.value)} required value={namaAset} />
            </label>
            <label className="block">
              <span className="field-label">Jenis aset</span>
              <input className="field-control" disabled={saving} onChange={(event) => setJenisAset(event.target.value)} placeholder="Contoh: Sawah, Tanah, Rumah Gadang" required value={jenisAset} />
            </label>
            <label className="block">
              <span className="field-label">Kategori</span>
              <select className="field-control" disabled={saving} onChange={(event) => setKategori(event.target.value)} value={kategori}>
                {assetCategoryOptions.map((option) => (
                  <option key={option} value={option}>{option}</option>
                ))}
              </select>
            </label>
            {asset && (
              <label className="block">
                <span className="field-label">Status verifikasi</span>
                <select className="field-control" disabled={saving} onChange={(event) => setStatus(event.target.value)} value={status}>
                  {assetStatusOptions.map((option) => (
                    <option key={option.value} value={option.value}>{option.label}</option>
                  ))}
                </select>
              </label>
            )}
            <label className="block">
              <span className="field-label">Lokasi</span>
              <input className="field-control" disabled={saving} onChange={(event) => setLokasi(event.target.value)} value={lokasi} />
            </label>
            <label className="block">
              <span className="field-label">Deskripsi</span>
              <textarea className="field-control min-h-16 resize-y" disabled={saving} onChange={(event) => setDeskripsi(event.target.value)} value={deskripsi} />
            </label>
            <label className="block">
              <span className="field-label">Asal-usul</span>
              <textarea className="field-control min-h-16 resize-y" disabled={saving} onChange={(event) => setAsalUsul(event.target.value)} value={asalUsul} />
            </label>
            <label className="block">
              <span className="field-label">Pemilik (opsional)</span>
              <select className="field-control" disabled={saving} onChange={(event) => setPemilikId(event.target.value)} value={pemilikId}>
                <option value="">Belum tercatat</option>
                {peopleOptions.map(([id, name]) => (
                  <option key={id} value={id}>{name} · ID {id}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="field-label">Pengelola (opsional)</span>
              <select className="field-control" disabled={saving} onChange={(event) => setPengelolaId(event.target.value)} value={pengelolaId}>
                <option value="">Belum tercatat</option>
                {peopleOptions.map(([id, name]) => (
                  <option key={id} value={id}>{name} · ID {id}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="field-label">Sumber informasi</span>
              <input className="field-control" disabled={saving} onChange={(event) => setSumberInformasi(event.target.value)} value={sumberInformasi} />
            </label>
            {error && (
              <p aria-live="assertive" className="harato-error">
                <AlertCircle aria-hidden="true" size={15} />
                <span>{error}</span>
              </p>
            )}
            <div className="flex justify-end gap-2 pt-2">
              <button className="button button-outline" disabled={saving} onClick={onClose} type="button">Batal</button>
              <button className="button button-primary" disabled={saving} type="submit">
                {saving ? 'Menyimpan...' : asset ? 'Simpan perubahan' : 'Simpan aset'}
              </button>
            </div>
          </form>
        </section>
      </div>
    </TranslatedUi>
  )
}

function HaratoPage() {
  const [activeStoryId, setActiveStoryId] = useState(() => getActiveStoryId())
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
  const [showReferences, setShowReferences] = useState(false)
  const [references, setReferences] = useState([])
  const [referencesLoading, setReferencesLoading] = useState(false)
  const [referencesError, setReferencesError] = useState('')
  const [assetDialog, setAssetDialog] = useState(null)
  const [deletingAsset, setDeletingAsset] = useState(false)
  const [applyingCategory, setApplyingCategory] = useState(false)
  const [showAssistant, setShowAssistant] = useState(false)
  const [assistantQuestion, setAssistantQuestion] = useState('')
  const [assistantResult, setAssistantResult] = useState(null)
  const [assistantLoading, setAssistantLoading] = useState(false)
  const [assistantError, setAssistantError] = useState('')
  const assistantRequestIdRef = useRef(0)
  const [classificationStories, setClassificationStories] = useState({})
  const [classificationResults, setClassificationResults] = useState({})
  const [classificationErrors, setClassificationErrors] = useState({})
  const [classificationLoadingId, setClassificationLoadingId] = useState(null)
  const [notice, setNotice] = useState('')
  const selected = assets.find((asset) => asset.id === selectedId) ?? null
  const activeAsset = selectedAssetDetails?.id === selectedId ? selectedAssetDetails : selected
  const activeClassification = selectedId ? classificationResults[selectedId] ?? null : null
  const activeClassificationError = selectedId ? classificationErrors[selectedId] ?? '' : ''
  const defaultClassificationStory = buildClassificationStory(activeAsset, peopleById)
  const activeClassificationStory = selectedId && selectedId in classificationStories
    ? classificationStories[selectedId]
    : defaultClassificationStory
  const isClassifying = selectedId != null && classificationLoadingId === selectedId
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
      ['Asal-usul', extractOriginText(activeAsset.asal_usul)],
      ['Pengelola', getPersonLabel(activeAsset.pengelola_id, peopleById)],
      ['Status', activeAsset.status],
      ['Sumber informasi', activeAsset.sumber_informasi],
      ['Dibuat', activeAsset.created_at],
    ]
    : []

  useEffect(() => subscribeActiveStoryId(setActiveStoryId), [])

  const refreshAssets = useCallback(async (showSuccessNotice = false) => {
    if (!activeStoryId) {
      setAssets([])
      setPeopleById({})
      setSelectedId(null)
      setSelectedAssetDetails(null)
      setAssetsError('')
      setPeopleError('')
      setAssetsLoading(false)
      return
    }
    setAssetsLoading(true)
    setAssetsError('')
    setPeopleError('')
    try {
      const [assetResult, peopleResult] = await Promise.allSettled([
        apiRequest(`/assets/?story_id=${activeStoryId}`),
        apiRequest(`/persons/?story_id=${activeStoryId}`),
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
  }, [activeStoryId])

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

  async function runClassification() {
    if (!activeAsset || classificationLoadingId != null) return
    const assetId = activeAsset.id
    const story = activeClassificationStory.trim()

    if (story.length < 10) {
      setClassificationErrors((current) => ({
        ...current,
        [assetId]: 'Cerita atau informasi aset minimal 10 karakter sebelum dapat diklasifikasikan.',
      }))
      return
    }

    setClassificationLoadingId(assetId)
    setNotice('')
    setClassificationErrors((current) => ({ ...current, [assetId]: '' }))

    try {
      const response = await apiRequest('/ai/classification', {
        method: 'POST',
        body: JSON.stringify({ story }),
      })
      const validated = validateClassificationResponse(response)
      setClassificationResults((current) => ({ ...current, [assetId]: validated }))
      setNotice('Hasil klasifikasi AI berhasil diterima. Tinjau bukti dan rujukan bersama keluarga.')
    } catch (error) {
      setClassificationErrors((current) => ({
        ...current,
        [assetId]: error instanceof Error ? error.message : 'Klasifikasi AI gagal diproses.',
      }))
    } finally {
      setClassificationLoadingId((current) => (current === assetId ? null : current))
    }
  }

  async function askAssistant(event) {
    event.preventDefault()
    if (!activeAsset || assistantLoading) return
    const trimmedQuestion = assistantQuestion.trim()

    if (trimmedQuestion.length < 3) {
      setAssistantError('Pertanyaan minimal 3 karakter.')
      return
    }

    const nextRequestId = assistantRequestIdRef.current + 1
    assistantRequestIdRef.current = nextRequestId
    setAssistantLoading(true)
    setAssistantError('')
    setAssistantResult(null)

    try {
      const response = await apiRequest('/ai/assistant', {
        method: 'POST',
        body: JSON.stringify({
          question: buildAssistantQuestion(trimmedQuestion, activeAsset),
        }),
      })
      const validated = validateAssistantResponse(response)
      if (assistantRequestIdRef.current === nextRequestId) {
        setAssistantResult(validated)
      }
    } catch (error) {
      if (assistantRequestIdRef.current === nextRequestId) {
        setAssistantError(
          error instanceof Error ? error.message : 'Asisten AI gagal memproses pertanyaan.',
        )
      }
    } finally {
      if (assistantRequestIdRef.current === nextRequestId) {
        setAssistantLoading(false)
      }
    }
  }

  async function openReferences() {
    setShowReferences(true)
    setReferencesLoading(true)
    setReferencesError('')
    try {
      const response = await apiRequest('/references')
      if (!Array.isArray(response)) {
        throw new Error('Backend tidak mengembalikan daftar rujukan dalam format array.')
      }
      setReferences(response)
    } catch (error) {
      setReferencesError(error instanceof Error ? error.message : 'Daftar rujukan gagal dimuat.')
    } finally {
      setReferencesLoading(false)
    }
  }

  async function saveAsset(assetId, payload) {
    if (assetId != null) {
      const updated = mapAsset(await apiRequest(`/assets/${assetId}`, {
        method: 'PUT',
        body: JSON.stringify(payload),
      }))
      setSelectedAssetDetails(updated)
      setNotice(`Data aset “${updated.name}” berhasil diperbarui.`)
    } else {
      const created = mapAsset(await apiRequest('/assets/', {
        method: 'POST',
        body: JSON.stringify(payload),
      }))
      setSelectedId(created.id)
      setNotice(`Aset baru “${created.name}” berhasil ditambahkan ke backend.`)
    }
    setAssetDialog(null)
    await refreshAssets()
  }

  async function deleteSelectedAsset() {
    if (!activeAsset || deletingAsset) return
    if (!window.confirm(`Hapus aset “${activeAsset.name}” dari database?`)) return
    setDeletingAsset(true)
    setNotice('')
    try {
      await apiRequest(`/assets/${activeAsset.id}`, { method: 'DELETE' })
      setSelectedAssetDetails(null)
      setSelectedId(null)
      setNotice(`Aset “${activeAsset.name}” berhasil dihapus.`)
      await refreshAssets()
    } catch (error) {
      setAssetsError(error instanceof Error ? error.message : 'Gagal menghapus aset.')
    } finally {
      setDeletingAsset(false)
    }
  }

  async function applyClassificationCategory() {
    if (!activeAsset || !activeClassification || applyingCategory) return
    const nextCategory = classificationToDbCategory[activeClassification.classification]
    if (!nextCategory) return
    setApplyingCategory(true)
    setNotice('')
    try {
      const updated = mapAsset(await apiRequest(`/assets/${activeAsset.id}`, {
        method: 'PUT',
        body: JSON.stringify({ kategori: nextCategory }),
      }))
      setSelectedAssetDetails(updated)
      setAssets((current) => current.map((item) => (item.id === updated.id ? updated : item)))
      setNotice(`Kategori aset diperbarui menjadi “${nextCategory}” (status verifikasi tetap tidak berubah).`)
    } catch (error) {
      setClassificationErrors((current) => ({
        ...current,
        [activeAsset.id]: error instanceof Error ? error.message : 'Gagal menerapkan kategori ke backend.',
      }))
    } finally {
      setApplyingCategory(false)
    }
  }

  function closeAssistant() {
    assistantRequestIdRef.current += 1
    setShowAssistant(false)
    setAssistantLoading(false)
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
          <span>
            {activeStoryId
              ? `Aset dari sesi cerita Ranji #${activeStoryId}`
              : 'Belum ada sesi cerita Ranji aktif'}
          </span>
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
                  ? (
                    <div className="harato-empty-state">
                      <p>Belum ada aset yang disebutkan dalam cerita Ranji Anda.</p>
                      <Link className="harato-ranji-link mt-2 inline-flex" to="/ranji">
                        Ceritakan di halaman Ranji <ArrowRight aria-hidden="true" size={9} />
                      </Link>
                    </div>
                  )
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
                          setAssistantResult(null)
                          setAssistantError('')
                          assistantRequestIdRef.current += 1
                          setAssistantLoading(false)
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
                              {asset.kategori === 'Belum Diklasifikasikan' || !asset.kategori
                                ? 'Perlu verifikasi'
                                : asset.kategori}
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
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="harato-draft-tag">{formatAssetValue(activeAsset.status)}</span>
                        <button
                          aria-label={`Edit aset ${activeAsset.name}`}
                          className="harato-reload-button"
                          onClick={() => setAssetDialog({ mode: 'edit', asset: activeAsset })}
                          type="button"
                        >
                          <Pencil aria-hidden="true" size={12} /> Edit
                        </button>
                        <button
                          aria-label={`Hapus aset ${activeAsset.name}`}
                          className="harato-reload-button"
                          disabled={deletingAsset}
                          onClick={deleteSelectedAsset}
                          type="button"
                        >
                          <Trash2 aria-hidden="true" size={12} /> Hapus
                        </button>
                      </div>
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
                      <div className="harato-ai-story">
                        <label className="field-label" htmlFor="classification-story">
                          Cerita / asal-usul untuk klasifikasi AI
                        </label>
                        <textarea
                          className="field-control min-h-20 resize-y"
                          disabled={isClassifying}
                          id="classification-story"
                          onChange={(event) => {
                            const value = event.target.value
                            setClassificationStories((current) => ({ ...current, [activeAsset.id]: value }))
                          }}
                          placeholder="Tuliskan asal-usul, riwayat pewarisan, atau bukti terkait aset ini..."
                          value={activeClassificationStory}
                        />
                      </div>
                      <button
                        aria-busy={isClassifying}
                        className="harato-update-button"
                        disabled={classificationLoadingId != null}
                        onClick={runClassification}
                        type="button"
                      >
                        {isClassifying
                          ? <><LoaderCircle aria-hidden="true" className="harato-spinner" size={12} /> Menganalisis klasifikasi...</>
                          : <><Sparkles aria-hidden="true" size={9} /> Perbarui klasifikasi</>}
                      </button>
                      {activeClassificationError && (
                        <p aria-live="assertive" className="harato-error">
                          <AlertCircle aria-hidden="true" size={15} />
                          <span>Klasifikasi AI gagal: {activeClassificationError}</span>
                        </p>
                      )}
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
                        : assets.length === 0
                          ? 'Belum ada aset dari cerita Ranji. Jika cerita keluarga menyebutkan sawah, tanah, atau rumah gadang, aset tersebut akan tampil otomatis di sini.'
                          : 'Pilih aset untuk melihat detailnya.'}
                  </p>
                )}
            </section>

            {activeAsset && (
              <section className="harato-classification-panel">
                {activeClassification
                  ? (
                    <>
                      <p className="harato-classification-eyebrow">Hasil klasifikasi AI · draf tinjauan</p>
                      <h2>{classificationLabels[activeClassification.classification]}</h2>
                      <span className="harato-backend-status">
                        {activeClassification.insufficient_evidence ? 'Bukti belum mencukupi' : 'Berdasarkan referensi'}
                      </span>
                      <p>{activeClassification.summary}</p>
                      <p className="harato-ai-reasoning">{activeClassification.reasoning}</p>
                      <p className="harato-ai-db-ref">
                        Tercatat di database: {formatAssetValue(activeAsset.kategori)} · Status: {formatAssetValue(activeAsset.status)}
                      </p>
                      <button
                        className="harato-source-button"
                        disabled={applyingCategory}
                        onClick={applyClassificationCategory}
                        type="button"
                      >
                        <Check aria-hidden="true" size={12} />
                        {applyingCategory ? 'Menyimpan kategori...' : 'Terapkan kategori ke data aset'}
                      </button>

                      {activeClassification.asset_facts.length > 0 && (
                        <div className="harato-ai-section">
                          <h3>Fakta dari cerita</h3>
                          <ul>
                            {activeClassification.asset_facts.map((item, index) => (
                              <li key={`${item.fact}-${index}`}>
                                <strong>{item.fact}</strong>
                                <span>Bukti: “{item.user_evidence}”</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {activeClassification.fulfilled_conditions.length > 0 && (
                        <div className="harato-ai-section">
                          <h3>Kondisi terpenuhi</h3>
                          <ul>
                            {activeClassification.fulfilled_conditions.map((item, index) => (
                              <li key={`${item.condition}-${index}`}>
                                <strong>{item.condition}</strong>
                                <span>{item.explanation}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {activeClassification.unfulfilled_conditions.length > 0 && (
                        <div className="harato-ai-section">
                          <h3>Kondisi belum terpenuhi</h3>
                          <ul>
                            {activeClassification.unfulfilled_conditions.map((item, index) => (
                              <li key={`${item.condition}-${index}`}>
                                <strong>{item.condition}</strong>
                                <span>{item.explanation}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {activeClassification.unknown_conditions.length > 0 && (
                        <div className="harato-ai-section">
                          <h3>Kondisi belum dapat dipastikan</h3>
                          <ul>
                            {activeClassification.unknown_conditions.map((item, index) => (
                              <li key={`${item.condition}-${index}`}>
                                <strong>{item.condition}</strong>
                                <span>{item.explanation}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {activeClassification.clarification_questions.length > 0 && (
                        <div className="harato-ai-section">
                          <h3>Pertanyaan klarifikasi</h3>
                          <ul>
                            {activeClassification.clarification_questions.map((item, index) => (
                              <li key={`${item.question}-${index}`}>
                                <strong>{item.question}</strong>
                                {item.reason && <span>{item.reason}</span>}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {activeClassification.sources.length > 0 && (
                        <div className="harato-ai-section">
                          <h3>Sumber referensi Knowledge Base</h3>
                          <ul>
                            {activeClassification.sources.map((source) => (
                              <li key={source.chunk_id}>
                                <strong>{formatSourceLocation(source)}</strong>
                                <span>“{source.supporting_quote}”</span>
                                {source.scope_limitation && (
                                  <span className="harato-ai-scope">{source.scope_limitation}</span>
                                )}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </>
                  )
                  : (
                    <>
                      <p className="harato-classification-eyebrow">Kategori aset · data backend</p>
                      <h2>{activeAsset.kategori === 'Belum Diklasifikasikan' || !activeAsset.kategori
                        ? 'Perlu verifikasi'
                        : activeAsset.kategori}</h2>
                      <span className="harato-backend-status">Status: {formatAssetValue(activeAsset.status)}</span>
                      <p>
                        Jenis: {activeAsset.jenis_aset}. Lokasi: {formatAssetValue(activeAsset.lokasi)}.
                      </p>
                    </>
                  )}
                <button className="harato-source-button" onClick={openReferences} type="button">
                  <BookOpenText aria-hidden="true" size={9} /> Baca rujukan adat umum <ArrowRight aria-hidden="true" size={8} />
                </button>
              </section>
            )}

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
            <p className="eyebrow">Rujukan umum · data backend</p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-ink" id="reference-dialog-title">Bahan bacaan adat</h2>
            {referencesLoading && (
              <p className="harato-empty-state mt-4">
                <LoaderCircle aria-hidden="true" className="harato-spinner" size={16} /> Memuat daftar rujukan...
              </p>
            )}
            {referencesError && (
              <p aria-live="assertive" className="harato-error mt-4">
                <AlertCircle aria-hidden="true" size={15} />
                <span>{referencesError}</span>
              </p>
            )}
            {!referencesLoading && !referencesError && references.length === 0 && (
              <p className="mt-4 text-xs text-stone-600">Belum ada data rujukan pada backend.</p>
            )}
            {!referencesLoading && !referencesError && references.length > 0 && (
              <div className="mt-4 divide-y divide-[#e6d9c9]">
                {references.map((reference) => (
                  <article className="py-3" key={reference.id}>
                    <p className="text-[10px] font-semibold text-maroon">{reference.reference_code}</p>
                    <h3 className="mt-1 text-sm font-semibold text-ink">{reference.title}</h3>
                    {reference.source_detail && (
                      <p className="mt-1 text-xs leading-5 text-stone-600">{reference.source_detail}</p>
                    )}
                  </article>
                ))}
              </div>
            )}
            <p className="mt-3 text-[10px] leading-5 text-stone-500">
              Rujukan ini dimuat langsung dari database sebagai konteks awal. Periksa penerapannya bersama pemangku adat.
            </p>
            <div className="mt-5 flex justify-end">
              <button className="button button-primary" onClick={() => setShowReferences(false)} type="button">Tutup</button>
            </div>
          </section>
        </div>
      )}
      {assetDialog && (
        <AssetFormDialog
          asset={assetDialog.mode === 'edit' ? assetDialog.asset : null}
          onClose={() => setAssetDialog(null)}
          onSave={saveAsset}
          peopleOptions={Object.entries(peopleById)}
        />
      )}
      {showAssistant && activeAsset && (
        <div className="modal-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) closeAssistant()
        }}>
          <section aria-labelledby="asset-assistant-title" aria-modal="true" className="modal-panel" role="dialog">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="eyebrow">Asisten adat / Aset #{activeAsset.id}</p>
                <h2 className="mt-2 font-display text-2xl font-semibold text-ink" id="asset-assistant-title">Tanya AI tentang aset ini</h2>
                <p className="mt-1 text-[10px] text-stone-500">{activeAsset.name}</p>
              </div>
              <button aria-label="Tutup" className="rounded-full border border-stone-300 p-2 text-stone-600" onClick={closeAssistant} type="button">
                <X size={17} />
              </button>
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              {assistantSuggestions.map((suggestion) => (
                <button className="segment-button text-left" disabled={assistantLoading} key={suggestion} onClick={() => {
                  setAssistantQuestion(suggestion)
                  setAssistantResult(null)
                  setAssistantError('')
                }} type="button">
                  {suggestion}
                </button>
              ))}
            </div>
            <form className="mt-4" onSubmit={askAssistant}>
              <label className="field-label" htmlFor="asset-question">Pertanyaan</label>
              <textarea className="field-control min-h-24 resize-y" disabled={assistantLoading} id="asset-question" onChange={(event) => {
                setAssistantQuestion(event.target.value)
                setAssistantResult(null)
                setAssistantError('')
              }} placeholder="Tulis pertanyaan tentang aset..." value={assistantQuestion} />
              <button aria-busy={assistantLoading} className="button button-primary mt-3" disabled={assistantLoading} type="submit">
                {assistantLoading
                  ? <><LoaderCircle aria-hidden="true" className="harato-spinner" size={14} /> Memproses pertanyaan...</>
                  : 'Tanya'}
              </button>
            </form>
            {assistantError && (
              <p aria-live="assertive" className="harato-error mt-4">
                <AlertCircle aria-hidden="true" size={15} />
                <span>{assistantError}</span>
              </p>
            )}
            {assistantResult && (
              <div aria-live="polite" className="mt-4 border border-[#e6d9c9] bg-[#f9f3e9] p-3">
                <p className="eyebrow">
                  {assistantResult.needs_clarification
                    ? 'Perlu klarifikasi'
                    : assistantResult.insufficient_context
                      ? 'Referensi belum mencukupi'
                      : 'Jawaban berbasis referensi AI'}
                </p>
                <p className="mt-2 whitespace-pre-line text-xs leading-6 text-stone-700">
                  {assistantResult.answer}
                </p>
                {assistantResult.clarifying_questions.length > 0 && (
                  <div className="mt-3">
                    <p className="text-[10px] font-semibold uppercase tracking-wide text-stone-600">
                      Pertanyaan lanjutan
                    </p>
                    <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-stone-700">
                      {assistantResult.clarifying_questions.map((item, index) => (
                        <li key={`${item}-${index}`}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {assistantResult.sources.length > 0 && (
                  <div className="mt-3 border-t border-[#e6d9c9] pt-2">
                    <p className="text-[10px] font-semibold uppercase tracking-wide text-stone-600">
                      Sumber referensi
                    </p>
                    <ul className="mt-1 space-y-2 text-[11px] leading-5 text-stone-600">
                      {assistantResult.sources.map((source) => (
                        <li key={source.chunk_id}>
                          <strong className="text-ink">{formatSourceLocation(source)}</strong>
                          <p>“{source.supporting_quote}”</p>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
            <p className="mt-3 text-[10px] leading-5 text-stone-500">
              Jawaban dihasilkan melalui AI Service berdasarkan referensi Knowledge Base dan bukan keputusan adat.
            </p>
          </section>
        </div>
      )}
    </main>
    </TranslatedUi>
  )
}

export default HaratoPage
