import { useEffect, useState } from 'react'
import { AlertCircle, ArrowRight, BookOpenText, FileText, LoaderCircle, Printer, RefreshCw, Search, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import BrandLogo from '../components/layout/BrandLogo'
import { apiRequest } from '../services/apiClient'
import { extractOriginText } from '../utils/assetFormat'
import { getActiveStoryId, subscribeActiveStoryId } from '../utils/storySession'
import { TranslatedUi } from '../i18n/LanguageContext'

function mapRanjiNode(node) {
  if (
    !node
    || !Number.isInteger(node.id)
    || typeof node.nama !== 'string'
    || !node.nama.trim()
  ) {
    throw new Error('Backend mengembalikan anggota Ranji yang tidak valid.')
  }

  const children = node.anak ?? []
  if (!Array.isArray(children)) {
    throw new Error('Backend mengembalikan struktur pohon Ranji yang tidak valid.')
  }

  return { ...node, anak: children.map(mapRanjiNode) }
}

function countMembers(nodes) {
  return nodes.reduce(
    (total, node) => total + 1 + countMembers(node.anak),
    0,
  )
}

function flattenRanji(nodes, level = 0) {
  return nodes.flatMap((node) => [
    { id: node.id, nama: node.nama, jenis_kelamin: node.jenis_kelamin, level },
    ...flattenRanji(node.anak, level + 1),
  ])
}

function mapAssetRecord(asset) {
  if (
    !asset
    || !Number.isInteger(asset.id)
    || typeof asset.nama_aset !== 'string'
    || !asset.nama_aset.trim()
    || typeof asset.jenis_aset !== 'string'
  ) {
    throw new Error('Backend mengembalikan data aset yang tidak valid.')
  }

  return asset
}

function mapMeetingRecord(meeting) {
  if (
    !meeting
    || !Number.isInteger(meeting.id)
    || typeof meeting.judul !== 'string'
    || !meeting.judul.trim()
    || !['draft', 'berlangsung', 'selesai'].includes(meeting.status)
  ) {
    throw new Error('Backend mengembalikan data musyawarah yang tidak valid.')
  }

  return meeting
}

function getMeetingStatusLabel(status) {
  return {
    draft: 'Draf',
    berlangsung: 'Berlangsung',
    selesai: 'Selesai',
  }[status] ?? status
}

function getStageLabel(stage) {
  return {
    pembukaan: 'Pembukaan',
    pendapat: 'Penyampaian Pendapat',
    pembahasan: 'Pembahasan',
    kesimpulan: 'Kesimpulan',
  }[stage] ?? stage
}

function parseMeetingDescription(rawDescription) {
  if (typeof rawDescription !== 'string' || !rawDescription.trim()) {
    return null
  }
  const trimmed = rawDescription.trim()
  if (trimmed.startsWith('{') && trimmed.endsWith('}')) {
    try {
      const parsed = JSON.parse(trimmed)
      if (parsed && typeof parsed === 'object' && parsed.type === 'simulasi_musyawarah') {
        return {
          summary: typeof parsed.summary === 'string' ? parsed.summary : '',
          stage: typeof parsed.stage === 'string' ? parsed.stage : 'pembukaan',
          selectedPersonIds: Array.isArray(parsed.selectedPersonIds) ? parsed.selectedPersonIds : [],
          selectedAssetIds: Array.isArray(parsed.selectedAssetIds) ? parsed.selectedAssetIds : [],
          messages: Array.isArray(parsed.messages) ? parsed.messages : [],
          aiSummary: parsed.aiSummary && typeof parsed.aiSummary === 'object' ? parsed.aiSummary : null,
        }
      }
    } catch {
      return null
    }
  }
  return null
}

function getDraftStatusLabel(status) {
  return {
    menunggu_review: 'Menunggu tinjauan',
    disetujui: 'Tersimpan',
    ditolak: 'Ditolak',
  }[status] ?? status
}

function getAssetCategoryDisplay(kategori) {
  if (!kategori || kategori === 'Belum Diklasifikasikan') {
    return 'Perlu verifikasi'
  }
  return kategori
}

function getDraftDocument(draft) {
  const familyCount = Array.isArray(draft.hasil_ekstraksi?.keluarga)
    ? draft.hasil_ekstraksi.keluarga.length
    : 0
  const assetCount = Array.isArray(draft.hasil_ekstraksi?.harta)
    ? draft.hasil_ekstraksi.harta.length
    : 0
  const snippet = (draft.cerita || '').trim()
  return {
    id: `story-${draft.id}`,
    sourceId: draft.id,
    kind: 'story',
    type: 'Cerita Ranji',
    title: `Cerita Ranji #${draft.id}`,
    subtitle: [
      getDraftStatusLabel(draft.status),
      familyCount > 0 ? `${familyCount} anggota` : null,
      assetCount > 0 ? `${assetCount} aset` : null,
    ].filter(Boolean).join(' · '),
    summary: snippet.slice(0, 140) + (snippet.length > 140 ? '…' : ''),
    route: '/ranji',
    draft,
  }
}

function getAssetDocument(asset) {
  return {
    id: `asset-${asset.id}`,
    sourceId: asset.id,
    kind: 'asset',
    type: 'Harato',
    title: asset.nama_aset,
    subtitle: [
      `ID ${asset.id}`,
      asset.jenis_aset,
      getAssetCategoryDisplay(asset.kategori),
      asset.status,
    ].filter(Boolean).join(' · '),
    summary: asset.deskripsi ?? '',
    route: '/harato',
  }
}

function getMeetingDocument(meeting) {
  const parsed = parseMeetingDescription(meeting.deskripsi)
  const summaryText = parsed
    ? (parsed.summary || `${parsed.messages.length} pendapat tercatat`)
    : (meeting.deskripsi ?? '')
  return {
    id: `meeting-${meeting.id}`,
    sourceId: meeting.id,
    kind: 'meeting',
    type: 'Musyawarah',
    title: meeting.judul,
    subtitle: [
      `ID ${meeting.id}`,
      getMeetingStatusLabel(meeting.status),
      parsed ? `${parsed.messages.length} pendapat` : null,
    ].filter(Boolean).join(' · '),
    summary: summaryText,
    route: '/musyawarah',
  }
}

function ArchivePreview({ documents, compact = false }) {
  const sections = [
    { title: 'Cerita Ranji', items: documents.filter((document) => document.type === 'Cerita Ranji') },
    { title: 'Ranji & Hubungan Keluarga', items: documents.filter((document) => document.type === 'Ranji') },
    { title: 'Harato & Klasifikasi Aset', items: documents.filter((document) => document.type === 'Harato') },
    { title: 'Hasil Musyawarah', items: documents.filter((document) => document.type === 'Musyawarah') },
  ]

  return (
    <TranslatedUi>
      <article className={`archive-sheet${compact ? ' archive-sheet-compact' : ''}`}>
        <header className="archive-sheet-header">
          <p className="archive-sheet-brand">
            <BrandLogo className="archive-sheet-logo" />
            <span>ARSIP KAUM</span>
          </p>
          <h2>Arsip Kaum</h2>
          <p>{documents.length} catatan · Data dari backend Pusako.AI</p>
        </header>
        <ol className="archive-sheet-outline">
          {sections.map((section, index) => (
            <li key={section.title}>
              <span className="archive-sheet-number">{String(index + 1).padStart(2, '0')}</span>
              <div>
                <p className="archive-sheet-section-title">{section.title}</p>
                {compact
                  ? <p className="archive-sheet-count">{section.items.length} catatan</p>
                  : (
                    <ul>
                      {section.items.length ? section.items.map((document) => (
                        <li key={document.id}>{document.title} <span>— {document.subtitle}</span></li>
                      )) : <li>Belum ada data pada bagian ini.</li>}
                    </ul>
                  )}
              </div>
            </li>
          ))}
        </ol>
        <footer className="archive-sheet-draft">SALINAN DIGITAL · BUKAN PENGESAHAN ADAT</footer>
      </article>
    </TranslatedUi>
  )
}

function collectTreeIds(nodes, ids = new Set()) {
  for (const node of nodes) {
    ids.add(node.id)
    if (node.anak?.length) collectTreeIds(node.anak, ids)
  }
  return ids
}

function getPersonLabel(personId, peopleById) {
  if (personId == null) return 'Belum tercatat'
  return peopleById[personId] || `ID ${personId}`
}

function getAssetDetailRows(asset, peopleById = {}) {
  return [
    ['Jenis aset', asset.jenis_aset],
    ['Klasifikasi', getAssetCategoryDisplay(asset.kategori)],
    ['Lokasi', asset.lokasi],
    ['Status verifikasi', asset.status],
    ['Deskripsi', asset.deskripsi],
    ['Asal-usul & bukti', extractOriginText(asset.asal_usul)],
    ['Pemilik', getPersonLabel(asset.pemilik_id, peopleById)],
    ['Pengelola', getPersonLabel(asset.pengelola_id, peopleById)],
    ['Sumber informasi', asset.sumber_informasi],
    ['Dibuat', asset.created_at],
  ]
}

function getMeetingDetailRows(meeting, peopleById = {}, assetsById = {}) {
  const parsed = parseMeetingDescription(meeting.deskripsi)
  if (!parsed) {
    return [
      ['Status', getMeetingStatusLabel(meeting.status)],
      ['Deskripsi', meeting.deskripsi],
      ['Hasil musyawarah', meeting.hasil],
    ]
  }

  const relatedPeople = parsed.selectedPersonIds
    .map((id) => peopleById[id] || `ID ${id}`)
    .join(', ')
  const relatedAssets = parsed.selectedAssetIds
    .map((id) => assetsById[id]?.nama_aset || `ID ${id}`)
    .join(', ')
  const opinionsText = parsed.messages.length
    ? parsed.messages
      .map((msg) => {
        const prefix = msg.replyToRole ? `${msg.role} (menanggapi ${msg.replyToRole})` : msg.role
        return `${prefix}: ${msg.text}`
      })
      .join('\n')
    : ''

  return [
    ['Status', getMeetingStatusLabel(meeting.status)],
    ['Tahap', getStageLabel(parsed.stage)],
    ['Konteks persoalan', parsed.summary],
    ['Anggota Ranji terkait', relatedPeople || 'Belum dipilih'],
    ['Aset Harato terkait', relatedAssets || 'Belum dipilih'],
    ['Pendapat & tanggapan', opinionsText || 'Belum ada pendapat tercatat'],
    ['Rangkuman fasilitator AI', parsed.aiSummary?.answer || 'Belum dibuat'],
    ['Hasil musyawarah', meeting.hasil],
  ]
}

function formatDetailValue(value) {
  if (value == null || value === '') return 'Belum tersedia pada data backend.'
  return String(value)
}

function ArsipPage() {
  const [activeStoryId, setActiveStoryId] = useState(() => getActiveStoryId())
  const [documents, setDocuments] = useState([])
  const [peopleById, setPeopleById] = useState({})
  const [assetsById, setAssetsById] = useState({})
  const [standalonePersons, setStandalonePersons] = useState([])
  const [familyRelationships, setFamilyRelationships] = useState([])
  const [search, setSearch] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [selectedId, setSelectedId] = useState(null)
  const [selectedDetail, setSelectedDetail] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState('')
  const [sourceErrors, setSourceErrors] = useState([])
  const [loading, setLoading] = useState(true)
  const [reloadToken, setReloadToken] = useState(0)
  const [dialog, setDialog] = useState('')

  useEffect(() => subscribeActiveStoryId(setActiveStoryId), [])

  useEffect(() => {
    let active = true
    if (!activeStoryId) {
      setDocuments([])
      setPeopleById({})
      setAssetsById({})
      setStandalonePersons([])
      setFamilyRelationships([])
      setSelectedId(null)
      setSelectedDetail(null)
      setSourceErrors([])
      setLoading(false)
      return () => {
        active = false
      }
    }

    setLoading(true)
    setSourceErrors([])

    async function loadArchive() {
      const results = await Promise.allSettled([
        apiRequest(`/ranji/tree?story_id=${activeStoryId}`),
        apiRequest(`/assets/?story_id=${activeStoryId}`),
        apiRequest(`/musyawarah/?story_id=${activeStoryId}`),
        apiRequest(`/persons/?story_id=${activeStoryId}`),
        apiRequest(`/family-relationships/?story_id=${activeStoryId}`),
        apiRequest(`/extraction-drafts/${activeStoryId}`),
      ])
      if (!active) return

      const loadedDocuments = []
      const errors = []

      const [
        ranjiResult,
        assetsResult,
        meetingsResult,
        personsResult,
        relationshipsResult,
        draftsResult,
      ] = results

      const loadedPersons = personsResult.status === 'fulfilled' && Array.isArray(personsResult.value)
        ? personsResult.value
        : []
      const nextPeopleById = Object.fromEntries(
        loadedPersons
          .filter((person) => person && Number.isInteger(person.id) && typeof person.nama === 'string')
          .map((person) => [person.id, person.nama]),
      )
      setPeopleById(nextPeopleById)

      const loadedRelationships = relationshipsResult.status === 'fulfilled' && Array.isArray(relationshipsResult.value)
        ? relationshipsResult.value
        : []
      setFamilyRelationships(loadedRelationships)

      if (draftsResult.status === 'fulfilled' && draftsResult.value && Number.isInteger(draftsResult.value.id)) {
        if (draftsResult.value.status !== 'ditolak') {
          loadedDocuments.push(getDraftDocument(draftsResult.value))
        }
      }

      let treeIds = new Set()
      if (ranjiResult.status === 'fulfilled') {
        try {
          if (ranjiResult.value?.success !== true || !Array.isArray(ranjiResult.value.data)) {
            throw new Error('Backend tidak mengembalikan pohon Ranji yang valid.')
          }
          const tree = ranjiResult.value.data.map(mapRanjiNode)
          treeIds = collectTreeIds(tree)
          const memberCount = countMembers(tree)
          if (memberCount || loadedPersons.length || loadedRelationships.length) {
            const extraCount = loadedPersons.filter((person) => !treeIds.has(person.id)).length
            const parts = [
              `${memberCount} anggota di pohon`,
              extraCount > 0 ? `${extraCount} anggota lain` : null,
              loadedRelationships.length > 0 ? `${loadedRelationships.length} hubungan` : null,
            ].filter(Boolean)
            loadedDocuments.push({
              id: 'ranji-tree',
              kind: 'ranji',
              type: 'Ranji',
              title: 'Pohon Ranji & Hubungan Keluarga',
              subtitle: parts.join(' · '),
              summary: '',
              route: '/ranji',
              tree,
            })
          }
        } catch (error) {
          errors.push({
            source: 'Ranji',
            message: error instanceof Error ? error.message : 'Data Ranji tidak valid.',
          })
        }
      } else {
        errors.push({
          source: 'Ranji',
          message: ranjiResult.reason instanceof Error
            ? ranjiResult.reason.message
            : 'Pohon Ranji gagal dimuat.',
        })
      }
      setStandalonePersons(loadedPersons.filter((person) => !treeIds.has(person.id)))

      const nextAssetsById = {}
      if (assetsResult.status === 'fulfilled') {
        try {
          if (!Array.isArray(assetsResult.value)) {
            throw new Error('Backend tidak mengembalikan daftar aset dalam format array.')
          }
          const mappedAssets = assetsResult.value.map(mapAssetRecord)
          mappedAssets.forEach((asset) => {
            nextAssetsById[asset.id] = asset
          })
          loadedDocuments.push(...mappedAssets.map(getAssetDocument))
        } catch (error) {
          errors.push({
            source: 'Harato',
            message: error instanceof Error ? error.message : 'Data Harato tidak valid.',
          })
        }
      } else {
        errors.push({
          source: 'Harato',
          message: assetsResult.reason instanceof Error
            ? assetsResult.reason.message
            : 'Daftar aset gagal dimuat.',
        })
      }
      setAssetsById(nextAssetsById)

      if (meetingsResult.status === 'fulfilled') {
        try {
          if (!Array.isArray(meetingsResult.value)) {
            throw new Error('Backend tidak mengembalikan daftar musyawarah dalam format array.')
          }
          loadedDocuments.push(...meetingsResult.value.map(mapMeetingRecord).map(getMeetingDocument))
        } catch (error) {
          errors.push({
            source: 'Musyawarah',
            message: error instanceof Error ? error.message : 'Data musyawarah tidak valid.',
          })
        }
      } else {
        errors.push({
          source: 'Musyawarah',
          message: meetingsResult.reason instanceof Error
            ? meetingsResult.reason.message
            : 'Daftar musyawarah gagal dimuat.',
        })
      }

      if (!active) return
      setDocuments(loadedDocuments)
      setSourceErrors(errors)
      setSelectedId((currentId) => (
        loadedDocuments.some((document) => document.id === currentId)
          ? currentId
          : loadedDocuments[0]?.id ?? null
      ))
      setLoading(false)
    }

    loadArchive()
    return () => {
      active = false
    }
  }, [activeStoryId, reloadToken])

  const visibleDocuments = documents.filter((document) => {
    const matchesType = !typeFilter || document.type === typeFilter
    const searchText = `${document.type} ${document.title} ${document.subtitle} ${document.summary}`
      .toLocaleLowerCase('id')
    return matchesType && searchText.includes(search.trim().toLocaleLowerCase('id'))
  })
  const selectedDocument = documents.find((document) => document.id === selectedId) ?? null
  const documentTypes = [...new Set(documents.map((document) => document.type))]

  async function showDocument(document) {
    setSelectedId(document.id)
    setSelectedDetail(null)
    setDetailError('')
    setDialog('detail')

    if (document.kind === 'ranji') {
      setSelectedDetail(document.tree)
      setDetailLoading(false)
      return
    }
    if (document.kind === 'story') {
      setSelectedDetail(document.draft)
      setDetailLoading(false)
      return
    }

    setDetailLoading(true)
    try {
      const path = document.kind === 'asset'
        ? `/assets/${document.sourceId}`
        : `/musyawarah/${document.sourceId}`
      const response = await apiRequest(path)
      const detail = document.kind === 'asset'
        ? mapAssetRecord(response)
        : mapMeetingRecord(response)
      setSelectedDetail(detail)
    } catch (error) {
      setDetailError(error instanceof Error ? error.message : 'Detail arsip gagal dimuat.')
    } finally {
      setDetailLoading(false)
    }
  }

  async function reloadDetail() {
    if (!selectedDocument) return
    await showDocument(selectedDocument)
  }

  function retrySources() {
    setReloadToken((current) => current + 1)
  }

  const detailRows = selectedDocument?.kind === 'asset' && selectedDetail
    ? getAssetDetailRows(selectedDetail, peopleById)
    : selectedDocument?.kind === 'meeting' && selectedDetail
      ? getMeetingDetailRows(selectedDetail, peopleById, assetsById)
      : selectedDocument?.kind === 'story' && selectedDetail
        ? [
          ['Status', getDraftStatusLabel(selectedDetail.status)],
          ['Cerita pengguna', selectedDetail.cerita],
          ['Ringkasan AI', selectedDetail.hasil_ekstraksi?.summary || 'Belum tersedia'],
          [
            'Anggota terdeteksi',
            Array.isArray(selectedDetail.hasil_ekstraksi?.keluarga) && selectedDetail.hasil_ekstraksi.keluarga.length
              ? selectedDetail.hasil_ekstraksi.keluarga.map((p) => `${p.nama}${p.hubungan ? ` (${p.hubungan})` : ''}`).join(', ')
              : 'Tidak ada',
          ],
          [
            'Aset terdeteksi',
            Array.isArray(selectedDetail.hasil_ekstraksi?.harta) && selectedDetail.hasil_ekstraksi.harta.length
              ? selectedDetail.hasil_ekstraksi.harta.map((a) => `${a.nama_aset}${a.kategori ? ` (${a.kategori})` : ''}`).join(', ')
              : 'Tidak ada aset disebutkan',
          ],
        ]
        : []

  return (
    <TranslatedUi>
      <main className="archive-page">
        <div className="archive-container">
          <header className="archive-intro no-print">
            <p className="archive-eyebrow">05 / Dokumentasi otomatis</p>
            <h1>Arsip Kaum</h1>
            <p className="archive-description">
              Menampilkan cerita Ranji, anggota keluarga, hubungan, aset &amp; klasifikasi Harato Saya, serta hasil musyawarah dari database yang sama.
            </p>
            <div className="archive-tags" aria-label="Sumber arsip">
              <span>{activeStoryId ? `Sesi cerita #${activeStoryId}` : 'Belum ada sesi aktif'}</span>
              <span>{documents.length} catatan</span>
              {documentTypes.map((type) => <span key={type}>{type}</span>)}
            </div>
          </header>

          <div className="archive-grid">
            <section aria-label="Daftar arsip" className="archive-documents no-print">
              <header className="archive-section-heading">
                <div>
                  <h2>Dokumen arsip</h2>
                  <p>Terhubung otomatis ke Ranji, Harato Saya, dan Ruang Musyawarah</p>
                </div>
                <button
                  aria-label="Muat ulang daftar arsip"
                  className="archive-reload-button"
                  disabled={loading}
                  onClick={retrySources}
                  type="button"
                >
                  <RefreshCw aria-hidden="true" className={loading ? 'archive-spinner' : ''} size={13} />
                  Muat ulang
                </button>
              </header>

              <div className="archive-controls">
                <label className="archive-search">
                  <span className="sr-only">Cari arsip</span>
                  <Search aria-hidden="true" size={14} />
                  <input
                    onChange={(event) => setSearch(event.target.value)}
                    placeholder="Cari cerita, anggota, aset, atau musyawarah..."
                    value={search}
                  />
                </label>
                <label className="archive-filter">
                  <span>Filter tipe</span>
                  <select onChange={(event) => setTypeFilter(event.target.value)} value={typeFilter}>
                    <option value="">Semua tipe</option>
                    {documentTypes.map((type) => <option key={type} value={type}>{type}</option>)}
                  </select>
                </label>
              </div>

              {sourceErrors.length > 0 && (
                <div aria-live="assertive" className="archive-errors" role="alert">
                  <AlertCircle aria-hidden="true" size={15} />
                  <div>
                    <strong>Sebagian sumber arsip gagal dimuat.</strong>
                    <ul>
                      {sourceErrors.map((error) => (
                        <li key={error.source}>{error.source}: {error.message}</li>
                      ))}
                    </ul>
                    <button onClick={retrySources} type="button">Coba muat ulang</button>
                  </div>
                </div>
              )}

              <div aria-busy={loading} className="archive-document-list">
                {loading && documents.length === 0 && (
                  <p className="archive-state">
                    <LoaderCircle aria-hidden="true" className="archive-spinner" size={16} />
                    Memuat arsip dari backend...
                  </p>
                )}
                {!loading && documents.length === 0 && sourceErrors.length === 0 && (
                  <p className="archive-empty">
                    {!activeStoryId
                      ? 'Belum ada sesi cerita Ranji aktif. Mulai di halaman Ranji untuk menyusun dan mengarsipkan cerita keluarga.'
                      : `Belum ada data arsip untuk sesi cerita #${activeStoryId}.`}
                  </p>
                )}
                {!loading && documents.length > 0 && visibleDocuments.length === 0 && (
                  <p className="archive-empty">Tidak ada arsip yang cocok dengan pencarian atau filter ini.</p>
                )}
                {visibleDocuments.map((document) => (
                  <article className="archive-document" key={document.id}>
                    <div className="archive-document-copy">
                      <span className="archive-document-type">{document.type}</span>
                      <h3>{document.title}</h3>
                      <p>{document.subtitle}</p>
                    </div>
                    <button
                      aria-label={`Lihat detail: ${document.title}`}
                      className="archive-detail-button"
                      onClick={() => showDocument(document)}
                      type="button"
                    >
                      Lihat detail <ArrowRight aria-hidden="true" size={12} />
                    </button>
                  </article>
                ))}
              </div>
            </section>

            <section aria-label="Pratinjau arsip" className="archive-preview-panel">
              <header className="archive-preview-heading">
                <div>
                  <h2>Pratinjau paket PDF</h2>
                  <p>{documents.length} catatan · Disusun dari data backend</p>
                </div>
                <FileText aria-hidden="true" size={17} />
              </header>
              {loading && documents.length === 0
                ? <p className="archive-state"><LoaderCircle aria-hidden="true" className="archive-spinner" size={16} /> Menunggu data arsip...</p>
                : documents.length
                  ? <ArchivePreview documents={documents} compact />
                  : <p className="archive-empty">Pratinjau tersedia setelah arsip berhasil dimuat.</p>}
              <div className="archive-preview-actions no-print">
                <button
                  className="archive-open-preview"
                  disabled={!documents.length}
                  onClick={() => setDialog('preview')}
                  type="button"
                >
                  <BookOpenText aria-hidden="true" size={13} /> Buka pratinjau
                </button>
                <button
                  className="archive-download-button"
                  disabled={!documents.length}
                  onClick={() => window.print()}
                  type="button"
                >
                  <Printer aria-hidden="true" size={13} /> Cetak / Simpan PDF
                </button>
              </div>
              <p className="archive-download-note">PDF dibuat lewat dialog cetak browser menggunakan data terkini dari backend.</p>
            </section>
          </div>

          <aside className="archive-disclaimer no-print">
            Arsip ini merangkum data pengguna dari database Ranji, Harato Saya, dan Ruang Musyawarah.
            <span>Dokumentasi digital bukan pengesahan kepemilikan atau pengganti keputusan adat.</span>
          </aside>

          <div className="archive-print-only">
            <ArchivePreview documents={documents} />
          </div>
        </div>

        {dialog && (
          <div className="modal-backdrop" onMouseDown={(event) => {
            if (event.target === event.currentTarget) setDialog('')
          }}>
            <section aria-labelledby="archive-dialog-title" aria-modal="true" className="modal-panel" role="dialog">
              <div className="archive-modal-heading">
                <div>
                  <p className="eyebrow">{dialog === 'detail' ? `${selectedDocument?.type ?? 'Dokumen'} / Detail` : 'Pratinjau A4'}</p>
                  <h2 id="archive-dialog-title">
                    {dialog === 'detail' ? selectedDocument?.title : 'Paket PDF'}
                  </h2>
                </div>
                <button aria-label="Tutup" className="archive-close-button" onClick={() => setDialog('')} type="button">
                  <X aria-hidden="true" size={17} />
                </button>
              </div>

              {dialog === 'detail' ? (
                <>
                  {detailLoading && (
                    <p className="archive-state">
                      <LoaderCircle aria-hidden="true" className="archive-spinner" size={16} />
                      Memuat detail dari backend...
                    </p>
                  )}
                  {detailError && (
                    <div aria-live="assertive" className="archive-errors" role="alert">
                      <AlertCircle aria-hidden="true" size={15} />
                      <span>{detailError}</span>
                      <button onClick={reloadDetail} type="button">Coba lagi</button>
                    </div>
                  )}
                  {!detailLoading && !detailError && selectedDocument?.kind === 'ranji' && Array.isArray(selectedDetail) && (
                    <div className="archive-ranji-detail">
                      <p>{countMembers(selectedDetail)} anggota diambil dari pohon Ranji.</p>
                      <ul>
                        {flattenRanji(selectedDetail).map((person) => (
                          <li key={person.id} style={{ paddingLeft: `${person.level * 16}px` }}>
                            <strong>{person.nama}</strong>
                            <span>ID {person.id}{person.jenis_kelamin ? ` · ${person.jenis_kelamin}` : ''}</span>
                          </li>
                        ))}
                      </ul>
                      {standalonePersons.length > 0 && (
                        <>
                          <p className="mt-4">{standalonePersons.length} anggota lain tercatat di database (belum terhubung ke akar matrilineal):</p>
                          <ul>
                            {standalonePersons.map((person) => (
                              <li key={`extra-${person.id}`}>
                                <strong>{person.nama}</strong>
                                <span>ID {person.id}{person.jenis_kelamin ? ` · ${person.jenis_kelamin}` : ''}</span>
                              </li>
                            ))}
                          </ul>
                        </>
                      )}
                      {familyRelationships.length > 0 && (
                        <>
                          <p className="mt-4">{familyRelationships.length} hubungan keluarga tercatat:</p>
                          <ul>
                            {familyRelationships.map((rel) => (
                              <li key={`rel-${rel.id}`}>
                                <strong>{getPersonLabel(rel.person_1_id, peopleById)}</strong>
                                <span> · {rel.jenis_hubungan} · </span>
                                <strong>{getPersonLabel(rel.person_2_id, peopleById)}</strong>
                                <span> ({rel.status_verifikasi})</span>
                              </li>
                            ))}
                          </ul>
                        </>
                      )}
                    </div>
                  )}
                  {!detailLoading && !detailError && selectedDocument?.kind !== 'ranji' && selectedDetail && (
                    <dl className="archive-detail-fields">
                      {detailRows.map(([label, value]) => (
                        <div key={label}>
                          <dt>{label}</dt>
                          <dd className="whitespace-pre-line">{formatDetailValue(value)}</dd>
                        </div>
                      ))}
                    </dl>
                  )}
                  <div className="archive-modal-actions">
                    <button className="button button-outline" onClick={() => setDialog('')} type="button">Tutup</button>
                    {selectedDocument?.route && (
                      <Link className="button button-primary" onClick={() => setDialog('')} to={selectedDocument.route}>
                        Lihat halaman <ArrowRight aria-hidden="true" size={13} />
                      </Link>
                    )}
                  </div>
                </>
              ) : (
                <>
                  <p className="archive-preview-description">Salinan ini memuat seluruh catatan terkini dari database.</p>
                  <div className="mt-4 max-h-[58vh] overflow-auto bg-[#f9f3e9] p-3 sm:p-5">
                    <ArchivePreview documents={documents} />
                  </div>
                  <div className="archive-modal-actions">
                    <button className="button button-outline" onClick={() => setDialog('')} type="button">Tutup</button>
                    <button className="button button-primary" onClick={() => window.print()} type="button">
                      <Printer aria-hidden="true" size={14} /> Cetak / Simpan PDF
                    </button>
                  </div>
                </>
              )}
            </section>
          </div>
        )}
      </main>
    </TranslatedUi>
  )
}

export default ArsipPage
