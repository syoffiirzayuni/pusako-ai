import { useCallback, useEffect, useState } from 'react'
import {
  AlertCircle,
  ArrowRight,
  Check,
  Crown,
  LoaderCircle,
  MessageCircle,
  Plus,
  RefreshCw,
  Reply,
  Save,
  Shield,
  Sparkles,
  Trash2,
  User,
  Users,
  X,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { apiRequest } from '../services/apiClient'
import { getActiveStoryId, subscribeActiveStoryId } from '../utils/storySession'
import { TranslatedUi } from '../i18n/LanguageContext'

const meetingStatuses = [
  { value: 'draft', label: 'Draf' },
  { value: 'berlangsung', label: 'Berlangsung' },
  { value: 'selesai', label: 'Selesai' },
]

const simulationStages = [
  { id: 'pembukaan', label: '1. Pembukaan', desc: 'Tetapkan persoalan & pilih data Ranji/Harato.' },
  { id: 'pendapat', label: '2. Penyampaian Pendapat', desc: 'Tiap peran menyampaikan pandangan awal.' },
  { id: 'pembahasan', label: '3. Pembahasan', desc: 'Saling menanggapi & mendalami alasan.' },
  { id: 'kesimpulan', label: '4. Kesimpulan', desc: 'Rangkuman fasilitator AI & simpan hasil.' },
]

const musyawarahRoles = [
  {
    id: 'Mamak',
    slug: 'mamak',
    icon: Shield,
    description: 'Penjaga harta pusaka tinggi, pengayom, dan penengah kaum.',
  },
  {
    id: 'Kemenakan',
    slug: 'kemenakan',
    icon: User,
    description: 'Penerus kaum yang menyampaikan kebutuhan generasi dan kondisi terkini.',
  },
  {
    id: 'Bundo Kanduang',
    slug: 'bundo-kanduang',
    icon: Crown,
    description: 'Pemegang kendali rumah gadang, penjaga marwah dan kesepakatan kaum.',
  },
]

const emptySimulationData = () => ({
  summary: '',
  stage: 'pembukaan',
  activeRole: 'Mamak',
  selectedPersonIds: [],
  selectedAssetIds: [],
  messages: [],
  aiSummary: null,
})

function parseSimulationDescription(rawDescription) {
  if (typeof rawDescription !== 'string' || !rawDescription.trim()) {
    return emptySimulationData()
  }

  const trimmed = rawDescription.trim()
  if (trimmed.startsWith('{') && trimmed.endsWith('}')) {
    try {
      const parsed = JSON.parse(trimmed)
      if (parsed && typeof parsed === 'object' && parsed.type === 'simulasi_musyawarah') {
        return {
          summary: typeof parsed.summary === 'string' ? parsed.summary : '',
          stage: simulationStages.some((item) => item.id === parsed.stage)
            ? parsed.stage
            : 'pembukaan',
          activeRole: musyawarahRoles.some((item) => item.id === parsed.activeRole)
            ? parsed.activeRole
            : 'Mamak',
          selectedPersonIds: Array.isArray(parsed.selectedPersonIds)
            ? parsed.selectedPersonIds.filter((id) => Number.isInteger(id))
            : [],
          selectedAssetIds: Array.isArray(parsed.selectedAssetIds)
            ? parsed.selectedAssetIds.filter((id) => Number.isInteger(id))
            : [],
          messages: Array.isArray(parsed.messages)
            ? parsed.messages.filter(
              (item) => item && typeof item.id === 'string' && typeof item.role === 'string' && typeof item.text === 'string',
            )
            : [],
          aiSummary: parsed.aiSummary && typeof parsed.aiSummary === 'object'
            ? parsed.aiSummary
            : null,
        }
      }
    } catch {
      // Treat as legacy plain-text description below.
    }
  }

  return {
    ...emptySimulationData(),
    summary: trimmed,
  }
}

function serializeSimulationDescription(simData, storyId = null) {
  return JSON.stringify({
    version: 1,
    type: 'simulasi_musyawarah',
    storyId,
    summary: simData.summary.trim(),
    stage: simData.stage,
    activeRole: simData.activeRole,
    selectedPersonIds: simData.selectedPersonIds,
    selectedAssetIds: simData.selectedAssetIds,
    messages: simData.messages,
    aiSummary: simData.aiSummary,
  })
}

function mapMeeting(meeting) {
  if (
    !meeting
    || !Number.isInteger(meeting.id)
    || typeof meeting.judul !== 'string'
    || !meeting.judul.trim()
    || !meetingStatuses.some((status) => status.value === meeting.status)
  ) {
    throw new Error('Backend mengembalikan data musyawarah yang tidak valid.')
  }

  const simulation = parseSimulationDescription(meeting.deskripsi)
  return {
    id: meeting.id,
    judul: meeting.judul,
    deskripsi: meeting.deskripsi ?? '',
    status: meeting.status,
    hasil: meeting.hasil ?? '',
    simulation,
  }
}

function getStatusLabel(status) {
  return meetingStatuses.find((item) => item.value === status)?.label ?? status
}

function getRoleMeta(roleName) {
  return musyawarahRoles.find((role) => role.id === roleName) ?? musyawarahRoles[0]
}

function stageToBackendStatus(stage, hasil) {
  if (stage === 'kesimpulan' && hasil.trim()) return 'selesai'
  if (stage === 'pendapat' || stage === 'pembahasan' || stage === 'kesimpulan') return 'berlangsung'
  return 'draft'
}

function buildFacilitatorQuestion(title, simData, selectedPersons, selectedAssets) {
  const sections = [
    'Bertindaklah HANYA sebagai fasilitator musyawarah adat Minangkabau (BUKAN pemutus hukum adat).',
    'Rangkum pendapat setiap peran, tunjukkan titik temu serta hal yang masih perlu klarifikasi, lalu berikan rekomendasi langkah musyawarah yang bersifat saran non-mengikat.',
    `Topik musyawarah: ${title}.`,
  ]

  if (simData.summary.trim()) {
    sections.push(`Konteks persoalan: ${simData.summary.trim()}.`)
  }
  if (selectedPersons.length) {
    sections.push(
      `Anggota Ranji terkait: ${selectedPersons.map((p) => `${p.nama} (${p.hubungan || p.jenis_kelamin})`).join(', ')}.`,
    )
  }
  if (selectedAssets.length) {
    sections.push(
      `Aset Harato Saya terkait: ${selectedAssets.map((a) => `${a.nama_aset} [${a.jenis_aset}; ${a.kategori || 'Belum Diklasifikasikan'}; status: ${a.status}]`).join(', ')}.`,
    )
  }

  if (simData.messages.length) {
    const transcript = simData.messages.map((msg) => {
      const prefix = msg.replyToRole ? `${msg.role} (menanggapi ${msg.replyToRole})` : msg.role
      return `- ${prefix}: ${msg.text}`
    }).join('\n')
    sections.push(`Transkrip pendapat:\n${transcript}`)
  }

  sections.push(
    'Susun respons singkat dalam Bahasa Indonesia yang mencakup: (1) Ringkasan pendapat per peran, (2) Titik temu dan perbedaan, (3) Rekomendasi non-mengikat untuk dipertimbangkan kaum.',
  )

  return sections.join('\n').slice(0, 4000)
}

function MusyawarahPage() {
  const [activeStoryId, setActiveStoryId] = useState(() => getActiveStoryId())
  const [meetings, setMeetings] = useState([])
  const [ranjiPersons, setRanjiPersons] = useState([])
  const [haratoAssets, setHaratoAssets] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [selectedMeeting, setSelectedMeeting] = useState(null)
  const [titleInput, setTitleInput] = useState('')
  const [statusInput, setStatusInput] = useState('draft')
  const [hasilInput, setHasilInput] = useState('')
  const [simulation, setSimulation] = useState(emptySimulationData)
  const [opinionInput, setOpinionInput] = useState('')
  const [replyTarget, setReplyTarget] = useState(null)
  const [createForm, setCreateForm] = useState({ judul: '', summary: '' })
  const [listLoading, setListLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [creating, setCreating] = useState(false)
  const [facilitating, setFacilitating] = useState(false)
  const [listError, setListError] = useState('')
  const [detailError, setDetailError] = useState('')
  const [notice, setNotice] = useState('')
  const [noticeType, setNoticeType] = useState('success')
  const [detailReloadToken, setDetailReloadToken] = useState(0)
  const [isCreateOpen, setIsCreateOpen] = useState(false)

  const showError = useCallback((message) => {
    setNotice(message)
    setNoticeType('error')
  }, [])

  const applyMeetingState = useCallback((meeting) => {
    setSelectedMeeting(meeting)
    setTitleInput(meeting.judul)
    setStatusInput(meeting.status)
    setHasilInput(meeting.hasil)
    setSimulation(meeting.simulation)
    setReplyTarget(null)
    setOpinionInput('')
  }, [])

  useEffect(() => subscribeActiveStoryId(setActiveStoryId), [])

  const refreshContextData = useCallback(async () => {
    if (!activeStoryId) {
      setRanjiPersons([])
      setHaratoAssets([])
      return
    }
    const [personsRes, assetsRes] = await Promise.allSettled([
      apiRequest(`/persons/?story_id=${activeStoryId}`),
      apiRequest(`/assets/?story_id=${activeStoryId}`),
    ])
    if (personsRes.status === 'fulfilled' && Array.isArray(personsRes.value)) {
      setRanjiPersons(personsRes.value)
    }
    if (assetsRes.status === 'fulfilled' && Array.isArray(assetsRes.value)) {
      setHaratoAssets(assetsRes.value)
    }
  }, [activeStoryId])

  const refreshMeetings = useCallback(async ({ preferredId = null, showNotice = false } = {}) => {
    if (!activeStoryId) {
      setMeetings([])
      setSelectedId(null)
      setSelectedMeeting(null)
      setListError('')
      setListLoading(false)
      return true
    }
    setListLoading(true)
    setListError('')

    try {
      const response = await apiRequest(`/musyawarah/?story_id=${activeStoryId}`)
      if (!Array.isArray(response)) {
        throw new Error('Backend tidak mengembalikan daftar musyawarah dalam format array.')
      }

      const loadedMeetings = response.map(mapMeeting)
      setMeetings(loadedMeetings)
      setSelectedId((currentId) => {
        if (preferredId != null && loadedMeetings.some((meeting) => meeting.id === preferredId)) {
          return preferredId
        }
        if (loadedMeetings.some((meeting) => meeting.id === currentId)) return currentId
        return loadedMeetings[0]?.id ?? null
      })
      setDetailReloadToken((current) => current + 1)
      if (showNotice) {
        setNotice('Daftar musyawarah, data Ranji, dan aset Harato sesi ini berhasil dimuat ulang.')
        setNoticeType('success')
      }
      return true
    } catch (error) {
      setListError(error instanceof Error ? error.message : 'Daftar musyawarah gagal dimuat.')
      return false
    } finally {
      setListLoading(false)
    }
  }, [activeStoryId])

  useEffect(() => {
    refreshMeetings()
    refreshContextData()
  }, [refreshMeetings, refreshContextData])

  useEffect(() => {
    if (selectedId == null) {
      setSelectedMeeting(null)
      setTitleInput('')
      setStatusInput('draft')
      setHasilInput('')
      setSimulation(emptySimulationData())
      setDetailLoading(false)
      setDetailError('')
      return undefined
    }

    let active = true
    setSelectedMeeting(null)
    setDetailLoading(true)
    setDetailError('')

    apiRequest(`/musyawarah/${selectedId}`)
      .then((response) => {
        if (!active) return
        const detail = mapMeeting(response)
        if (detail.id !== selectedId) {
          throw new Error('Backend mengembalikan detail musyawarah yang tidak sesuai.')
        }
        applyMeetingState(detail)
      })
      .catch((error) => {
        if (!active) return
        setDetailError(error instanceof Error ? error.message : 'Detail musyawarah gagal dimuat.')
      })
      .finally(() => {
        if (active) setDetailLoading(false)
      })

    return () => {
      active = false
    }
  }, [selectedId, detailReloadToken, applyMeetingState])

  async function persistMeeting(nextSimData, overrides = {}, successMessage = '') {
    if (selectedId == null) return null
    const nextTitle = (overrides.judul ?? titleInput).trim()
    if (!nextTitle) {
      showError('Judul musyawarah wajib diisi.')
      return null
    }
    const nextHasil = overrides.hasil ?? hasilInput
    const nextStatus = overrides.status ?? statusInput

    if (nextStatus === 'selesai' && !nextHasil.trim()) {
      showError('Hasil atau kesimpulan musyawarah wajib diisi sebelum menandai status selesai.')
      return null
    }

    setSaving(true)
    try {
      const updated = mapMeeting(await apiRequest(`/musyawarah/${selectedId}`, {
        method: 'PUT',
        body: JSON.stringify({
          judul: nextTitle,
          deskripsi: serializeSimulationDescription(nextSimData, activeStoryId),
          status: nextStatus,
          hasil: nextHasil.trim() || null,
        }),
      }))
      applyMeetingState(updated)
      setMeetings((current) => current.map((item) => (item.id === updated.id ? updated : item)))
      if (successMessage) {
        setNotice(successMessage)
        setNoticeType('success')
      }
      return updated
    } catch (error) {
      showError(error instanceof Error ? error.message : 'Perubahan musyawarah gagal disimpan.')
      return null
    } finally {
      setSaving(false)
    }
  }

  async function createMeeting(event) {
    event.preventDefault()
    if (!createForm.judul.trim()) {
      showError('Judul musyawarah wajib diisi.')
      return
    }

    setCreating(true)
    setNotice('')
    const initialSim = {
      ...emptySimulationData(),
      summary: createForm.summary.trim(),
    }

    try {
      const createdMeeting = mapMeeting(await apiRequest('/musyawarah/', {
        method: 'POST',
        body: JSON.stringify({
          judul: createForm.judul.trim(),
          deskripsi: serializeSimulationDescription(initialSim, activeStoryId),
        }),
      }))

      setMeetings((current) => [
        createdMeeting,
        ...current.filter((meeting) => meeting.id !== createdMeeting.id),
      ])
      setSelectedId(createdMeeting.id)
      applyMeetingState(createdMeeting)
      setCreateForm({ judul: '', summary: '' })
      setIsCreateOpen(false)
      setNotice('Sesi simulasi musyawarah berhasil dibuat. Mulai dari tahap Pembukaan.')
      setNoticeType('success')
      await refreshMeetings({ preferredId: createdMeeting.id })
    } catch (error) {
      showError(error instanceof Error ? error.message : 'Musyawarah gagal dibuat.')
    } finally {
      setCreating(false)
    }
  }

  async function deleteMeeting() {
    if (selectedId == null || !selectedMeeting) return
    if (!window.confirm(`Hapus musyawarah “${selectedMeeting.judul}”?`)) return

    setDeleting(true)
    setNotice('')
    try {
      const deletedId = selectedId
      await apiRequest(`/musyawarah/${deletedId}`, { method: 'DELETE' })
      setMeetings((current) => current.filter((meeting) => meeting.id !== deletedId))
      setSelectedId((currentId) => (currentId === deletedId ? null : currentId))
      setSelectedMeeting(null)
      setNotice('Musyawarah berhasil dihapus dari backend.')
      setNoticeType('success')
      await refreshMeetings()
    } catch (error) {
      showError(error instanceof Error ? error.message : 'Musyawarah gagal dihapus.')
    } finally {
      setDeleting(false)
    }
  }

  function toggleSelection(field, id) {
    setSimulation((current) => {
      const list = current[field]
      const exists = list.includes(id)
      return {
        ...current,
        [field]: exists ? list.filter((item) => item !== id) : [...list, id],
      }
    })
  }

  async function handleStageChange(nextStage) {
    const nextSim = { ...simulation, stage: nextStage }
    const nextStatus = stageToBackendStatus(nextStage, hasilInput)
    setSimulation(nextSim)
    setStatusInput(nextStatus)
    if (selectedId != null) {
      await persistMeeting(nextSim, { status: nextStatus })
    }
  }

  async function handleAddOpinion(event) {
    event.preventDefault()
    if (selectedId == null) return
    const text = opinionInput.trim()
    if (text.length < 3) {
      showError('Tuliskan pendapat minimal 3 karakter.')
      return
    }

    const newMessage = {
      id: `msg-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      role: simulation.activeRole,
      stage: simulation.stage === 'pembukaan' ? 'pendapat' : simulation.stage,
      text,
      replyToId: replyTarget?.id ?? null,
      replyToRole: replyTarget?.role ?? null,
      createdAt: new Date().toISOString(),
    }

    const nextStage = simulation.stage === 'pembukaan' ? 'pendapat' : simulation.stage
    const nextSim = {
      ...simulation,
      stage: nextStage,
      messages: [...simulation.messages, newMessage],
    }
    const nextStatus = stageToBackendStatus(nextStage, hasilInput)
    const saved = await persistMeeting(
      nextSim,
      { status: nextStatus },
      replyTarget
        ? `Tanggapan ${simulation.activeRole} terhadap ${replyTarget.role} berhasil disimpan.`
        : `Pendapat ${simulation.activeRole} berhasil disimpan.`,
    )
    if (saved) {
      setOpinionInput('')
      setReplyTarget(null)
    }
  }

  async function handleRemoveMessage(messageId) {
    if (selectedId == null || !window.confirm('Hapus pendapat ini dari sesi musyawarah?')) return
    const nextSim = {
      ...simulation,
      messages: simulation.messages.filter((item) => item.id !== messageId),
    }
    await persistMeeting(nextSim, {}, 'Pendapat dihapus dari sesi musyawarah.')
  }

  async function handleRunFacilitator() {
    if (selectedId == null || facilitating) return
    if (!simulation.messages.length) {
      showError('Sampaikan pendapat dari peran musyawarah terlebih dahulu sebelum meminta rangkuman fasilitator AI.')
      return
    }

    setFacilitating(true)
    setNotice('')
    try {
      const selectedPersons = ranjiPersons.filter((p) => simulation.selectedPersonIds.includes(p.id))
      const selectedAssets = haratoAssets.filter((a) => simulation.selectedAssetIds.includes(a.id))
      const question = buildFacilitatorQuestion(titleInput, simulation, selectedPersons, selectedAssets)
      const response = await apiRequest('/ai/assistant', {
        method: 'POST',
        body: JSON.stringify({ question }),
      })

      if (!response || typeof response.answer !== 'string' || !response.answer.trim()) {
        throw new Error('AI Fasilitator tidak mengembalikan rangkuman yang valid.')
      }

      const aiSummary = {
        answer: response.answer.trim(),
        clarifyingQuestions: Array.isArray(response.clarifying_questions)
          ? response.clarifying_questions
          : [],
        insufficientContext: Boolean(response.insufficient_context),
        sourcesCount: Array.isArray(response.sources) ? response.sources.length : 0,
        generatedAt: new Date().toISOString(),
      }

      const nextSim = {
        ...simulation,
        stage: 'kesimpulan',
        aiSummary,
      }
      const nextHasil = hasilInput.trim() ? hasilInput : aiSummary.answer
      setHasilInput(nextHasil)
      await persistMeeting(
        nextSim,
        { hasil: nextHasil, status: 'berlangsung' },
        'Rangkuman fasilitator AI berhasil dibuat. Tinjau kembali sebelum menyimpan kesimpulan akhir.',
      )
    } catch (error) {
      showError(error instanceof Error ? error.message : 'Fasilitator AI gagal menyusun rangkuman.')
    } finally {
      setFacilitating(false)
    }
  }

  async function handleSaveConclusion(event) {
    event.preventDefault()
    if (!hasilInput.trim()) {
      showError('Isi kesimpulan atau hasil musyawarah terlebih dahulu.')
      return
    }
    const nextSim = { ...simulation, stage: 'kesimpulan' }
    await persistMeeting(
      nextSim,
      { hasil: hasilInput.trim(), status: 'selesai' },
      'Hasil musyawarah berhasil disimpan dan ditandai selesai.',
    )
  }

  const activeMeeting = selectedMeeting?.id === selectedId
    ? selectedMeeting
    : meetings.find((meeting) => meeting.id === selectedId) ?? null
  const activeStageIndex = simulationStages.findIndex((stage) => stage.id === simulation.stage)
  const selectedPersons = ranjiPersons.filter((p) => simulation.selectedPersonIds.includes(p.id))
  const selectedAssets = haratoAssets.filter((a) => simulation.selectedAssetIds.includes(a.id))
  const participatedRoles = new Set(simulation.messages.map((msg) => msg.role))

  return (
    <TranslatedUi>
      <main className="meeting-page">
        <div className="meeting-container">
          <header className="meeting-intro">
            <div className="meeting-eyebrow-row">
              <p className="meeting-eyebrow">04 / Simulasi musyawarah adat</p>
              <span>
                {activeStoryId
                  ? activeMeeting ? `Sesi cerita #${activeStoryId} · Musyawarah #${activeMeeting.id}` : `Sesi cerita #${activeStoryId}`
                  : 'Belum ada sesi aktif'}
              </span>
            </div>
            <h1>Ruang Musyawarah</h1>
            <p>
              Simulasi musyawarah adat Minangkabau bersama <strong>Mamak</strong>, <strong>Kemenakan</strong>, dan <strong>Bundo Kanduang</strong> berdasarkan data Ranji serta Harato Saya.
            </p>
          </header>

          <section className="meeting-scenario-card">
            <span className="meeting-scenario-icon"><Users aria-hidden="true" size={14} /></span>
            <div className="meeting-scenario-copy">
              <p className="meeting-eyebrow">Sesi terpilih</p>
              <h2>{activeMeeting?.judul ?? 'Belum ada musyawarah'}</h2>
              <p>
                {activeMeeting
                  ? `ID ${activeMeeting.id} · ${getStatusLabel(statusInput)} · ${simulation.messages.length} pendapat tercatat`
                  : 'Buat sesi baru untuk memulai simulasi musyawarah kaum.'}
              </p>
            </div>
            <div className="meeting-header-actions">
              <button
                className="meeting-outline-button"
                disabled={listLoading}
                onClick={() => {
                  refreshMeetings({ showNotice: true })
                  refreshContextData()
                }}
                type="button"
              >
                <RefreshCw aria-hidden="true" className={listLoading ? 'meeting-spinner' : ''} size={13} />
                Muat ulang
              </button>
              <button
                className="meeting-submit-button"
                disabled={!activeStoryId}
                onClick={() => setIsCreateOpen(true)}
                type="button"
              >
                <Plus aria-hidden="true" size={14} /> Buat musyawarah
              </button>
            </div>
          </section>

          {notice && (
            <p aria-live={noticeType === 'error' ? 'assertive' : 'polite'} className={`meeting-notice${noticeType === 'error' ? ' meeting-notice-error' : ''}`}>
              {noticeType === 'error' && <AlertCircle aria-hidden="true" size={15} />}
              {notice}
            </p>
          )}

          <div className="meeting-layout">
            <section aria-label="Ruang simulasi musyawarah" className="meeting-panel">
              {!activeMeeting && !detailLoading && (
                <div className="meeting-state">
                  {!activeStoryId ? (
                    <p>
                      Belum ada sesi cerita Ranji aktif. Proses cerita di halaman{' '}
                      <Link className="font-semibold text-[#713044] underline" to="/ranji">Ranji</Link> terlebih dahulu untuk memulai musyawarah.
                    </p>
                  ) : (
                    <p>Belum ada sesi musyawarah untuk cerita #{activeStoryId}. Buat sesi baru untuk memulai simulasi adat Minangkabau.</p>
                  )}
                </div>
              )}

              {detailLoading && (
                <p className="meeting-state">
                  <LoaderCircle aria-hidden="true" className="meeting-spinner" size={16} />
                  Memuat sesi musyawarah...
                </p>
              )}

              {detailError && (
                <p aria-live="assertive" className="meeting-error">
                  <AlertCircle aria-hidden="true" size={15} />
                  <span>Detail musyawarah gagal dimuat: {detailError}</span>
                  <button onClick={() => setDetailReloadToken((current) => current + 1)} type="button">Coba lagi</button>
                </p>
              )}

              {activeMeeting && !detailLoading && !detailError && (
                <>
                  <div className="meeting-discussion-heading">
                    <div>
                      <h2>{titleInput || activeMeeting.judul}</h2>
                      <p>Alur: Pembukaan → Pendapat Tiap Peran → Pembahasan → Kesimpulan</p>
                    </div>
                    <span className="meeting-simulation-badge">Simulasi Adat</span>
                  </div>

                  {/* Step indicator */}
                  <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
                    {simulationStages.map((stage, idx) => {
                      const active = simulation.stage === stage.id
                      const passed = idx < activeStageIndex
                      return (
                        <button
                          className={`rounded-md border px-2.5 py-2 text-left transition ${
                            active
                              ? 'border-[#713044] bg-[#713044] text-[#fffdf8]'
                              : passed
                                ? 'border-[#c9b49a] bg-[#f7efe4] text-[#4c2832]'
                                : 'border-[#e5d9c9] bg-[#fffdf8] text-[#6d6055]'
                          }`}
                          disabled={saving}
                          key={stage.id}
                          onClick={() => handleStageChange(stage.id)}
                          type="button"
                        >
                          <span className="block text-[11px] font-semibold leading-tight">{stage.label}</span>
                          <span className={`mt-0.5 block text-[10px] leading-snug ${active ? 'text-[#f3e6e9]' : 'text-[#847568]'}`}>
                            {stage.desc}
                          </span>
                        </button>
                      )
                    })}
                  </div>

                  {/* Stage 1: Pembukaan */}
                  {simulation.stage === 'pembukaan' && (
                    <div className="mt-5 space-y-4 border-t border-[#eee4d7] pt-4">
                      <div className="meeting-field">
                        <span>Judul / agenda musyawarah</span>
                        <input
                          onChange={(event) => setTitleInput(event.target.value)}
                          value={titleInput}
                        />
                      </div>
                      <div className="meeting-field">
                        <span>Konteks persoalan yang dibahas</span>
                        <textarea
                          onChange={(event) => setSimulation((current) => ({ ...current, summary: event.target.value }))}
                          placeholder="Jelaskan persoalan kaum, rencana pengelolaan, atau hal yang perlu dimusyawarahkan..."
                          rows={3}
                          value={simulation.summary}
                        />
                      </div>

                      <div>
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-[#5a3b34]">Anggota dari Ranji terkait ({selectedPersons.length} dipilih)</span>
                          <Link className="text-[11px] font-semibold text-[#713044] hover:underline" to="/ranji">
                            Lihat Ranji
                          </Link>
                        </div>
                        {ranjiPersons.length === 0 ? (
                          <p className="mt-1 text-xs text-[#7d6f62]">Belum ada data anggota Ranji di database.</p>
                        ) : (
                          <div className="mt-2 flex flex-wrap gap-1.5">
                            {ranjiPersons.map((person) => {
                              const picked = simulation.selectedPersonIds.includes(person.id)
                              return (
                                <button
                                  aria-pressed={picked}
                                  className={`rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
                                    picked
                                      ? 'border-[#713044] bg-[#713044] text-white'
                                      : 'border-[#dfd2c0] bg-[#fffdf8] text-[#55463c]'
                                  }`}
                                  key={person.id}
                                  onClick={() => toggleSelection('selectedPersonIds', person.id)}
                                  type="button"
                                >
                                  {picked && <Check aria-hidden="true" className="mr-1 inline" size={11} />}
                                  {person.nama}{person.hubungan ? ` · ${person.hubungan}` : ''}
                                </button>
                              )
                            })}
                          </div>
                        )}
                      </div>

                      <div>
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-[#5a3b34]">Aset dari Harato Saya terkait ({selectedAssets.length} dipilih)</span>
                          <Link className="text-[11px] font-semibold text-[#713044] hover:underline" to="/harato">
                            Lihat Harato Saya
                          </Link>
                        </div>
                        {haratoAssets.length === 0 ? (
                          <p className="mt-1 text-xs text-[#7d6f62]">Belum ada aset dari cerita Ranji di Harato Saya.</p>
                        ) : (
                          <div className="mt-2 flex flex-wrap gap-1.5">
                            {haratoAssets.map((asset) => {
                              const picked = simulation.selectedAssetIds.includes(asset.id)
                              return (
                                <button
                                  aria-pressed={picked}
                                  className={`rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
                                    picked
                                      ? 'border-[#713044] bg-[#713044] text-white'
                                      : 'border-[#dfd2c0] bg-[#fffdf8] text-[#55463c]'
                                  }`}
                                  key={asset.id}
                                  onClick={() => toggleSelection('selectedAssetIds', asset.id)}
                                  type="button"
                                >
                                  {picked && <Check aria-hidden="true" className="mr-1 inline" size={11} />}
                                  {asset.nama_aset} · {asset.kategori || 'Belum Diklasifikasikan'}
                                </button>
                              )
                            })}
                          </div>
                        )}
                      </div>

                      <div className="flex flex-wrap gap-2 pt-2">
                        <button
                          className="meeting-outline-button"
                          disabled={saving}
                          onClick={() => persistMeeting(simulation, {}, 'Pembukaan musyawarah berhasil disimpan.')}
                          type="button"
                        >
                          <Save aria-hidden="true" size={13} /> Simpan pembukaan
                        </button>
                        <button
                          className="meeting-submit-button"
                          disabled={saving}
                          onClick={() => handleStageChange('pendapat')}
                          type="button"
                        >
                          Lanjut ke Penyampaian Pendapat <ArrowRight aria-hidden="true" size={13} />
                        </button>
                      </div>
                    </div>
                  )}

                  {/* Stage 2 & 3: Penyampaian Pendapat & Pembahasan */}
                  {(simulation.stage === 'pendapat' || simulation.stage === 'pembahasan') && (
                    <div className="mt-4 space-y-4 border-t border-[#eee4d7] pt-4">
                      {/* Context summary bar */}
                      {(selectedPersons.length > 0 || selectedAssets.length > 0 || simulation.summary.trim()) && (
                        <div className="rounded-md border border-[#e7dac8] bg-[#fbf6ef] p-3 text-xs text-[#594b40]">
                          {simulation.summary.trim() && <p className="mb-1.5"><strong>Persoalan:</strong> {simulation.summary}</p>}
                          {selectedPersons.length > 0 && (
                            <p><strong>Ranji:</strong> {selectedPersons.map((p) => p.nama).join(', ')}</p>
                          )}
                          {selectedAssets.length > 0 && (
                            <p><strong>Harato:</strong> {selectedAssets.map((a) => `${a.nama_aset} (${a.kategori || 'Perlu verifikasi'})`).join(', ')}</p>
                          )}
                        </div>
                      )}

                      {/* Role participation status */}
                      <div className="grid grid-cols-3 gap-2">
                        {musyawarahRoles.map((role) => {
                          const RoleIcon = role.icon
                          const isSelected = simulation.activeRole === role.id
                          const spoke = participatedRoles.has(role.id)
                          return (
                            <button
                              aria-pressed={isSelected}
                              className={`flex flex-col items-start rounded-md border p-2.5 text-left transition ${
                                isSelected
                                  ? 'border-[#713044] bg-[#fdf5f7]'
                                  : 'border-[#e5d9c9] bg-[#fffdf8]'
                              }`}
                              key={role.id}
                              onClick={() => setSimulation((current) => ({ ...current, activeRole: role.id }))}
                              type="button"
                            >
                              <span className="flex w-full items-center justify-between gap-1">
                                <span className="flex items-center gap-1.5 text-xs font-semibold text-[#3f252c]">
                                  <RoleIcon aria-hidden="true" size={13} /> {role.id}
                                </span>
                                {spoke && <Check aria-hidden="true" className="text-emerald-700" size={12} />}
                              </span>
                              <span className="mt-1 text-[10px] leading-snug text-[#76675b]">{role.description}</span>
                            </button>
                          )
                        })}
                      </div>

                      {/* Messages thread */}
                      <div className="meeting-conversation">
                        {simulation.messages.length === 0 ? (
                          <p className="meeting-state">Belum ada pendapat disampaikan. Pilih peran di atas dan tulis pendapat pertama.</p>
                        ) : (
                          simulation.messages.map((msg) => {
                            const roleMeta = getRoleMeta(msg.role)
                            const RoleIcon = roleMeta.icon
                            return (
                              <article className={`meeting-message meeting-message-${roleMeta.slug}`} key={msg.id}>
                                <span className={`meeting-avatar meeting-avatar-${roleMeta.slug}`}>
                                  <RoleIcon aria-hidden="true" size={14} />
                                </span>
                                <div className="meeting-message-body">
                                  <div className="meeting-speaker">
                                    <strong>{msg.role}</strong>
                                    <span>
                                      {msg.replyToRole ? `Menanggapi ${msg.replyToRole}` : 'Pendapat'}
                                    </span>
                                  </div>
                                  <div className="meeting-bubble">
                                    <p>{msg.text}</p>
                                  </div>
                                  <div className="mt-1 flex items-center gap-3 text-[11px]">
                                    <button
                                      className="inline-flex items-center gap-1 font-medium text-[#713044] hover:underline"
                                      onClick={() => {
                                        setReplyTarget(msg)
                                        if (simulation.stage !== 'pembahasan') {
                                          setSimulation((current) => ({ ...current, stage: 'pembahasan' }))
                                        }
                                      }}
                                      type="button"
                                    >
                                      <Reply aria-hidden="true" size={12} /> Tanggapi
                                    </button>
                                    <button
                                      className="inline-flex items-center gap-1 text-[#8c7a6b] hover:text-red-700"
                                      disabled={saving}
                                      onClick={() => handleRemoveMessage(msg.id)}
                                      type="button"
                                    >
                                      <Trash2 aria-hidden="true" size={11} /> Hapus
                                    </button>
                                  </div>
                                </div>
                              </article>
                            )
                          })
                        )}
                      </div>

                      {/* Add opinion / reply form */}
                      <form className="meeting-opinion-form" onSubmit={handleAddOpinion}>
                        {replyTarget && (
                          <div className="mb-2 flex items-center justify-between gap-2 rounded bg-[#f5ebe0] px-2.5 py-1.5 text-[11px] text-[#5e3a43]">
                            <span>
                              Menanggapi <strong>{replyTarget.role}</strong>: “{replyTarget.text.slice(0, 70)}{replyTarget.text.length > 70 ? '…' : ''}”
                            </span>
                            <button onClick={() => setReplyTarget(null)} type="button">
                              <X aria-hidden="true" size={13} />
                            </button>
                          </div>
                        )}
                        <label className="meeting-field">
                          <span>
                            {replyTarget
                              ? `Tanggapan sebagai ${simulation.activeRole}`
                              : `Sampaikan pendapat sebagai ${simulation.activeRole}`}
                          </span>
                          <textarea
                            disabled={saving}
                            onChange={(event) => setOpinionInput(event.target.value)}
                            placeholder={`Tuliskan pandangan dari sudut pandang ${simulation.activeRole}...`}
                            rows={3}
                            value={opinionInput}
                          />
                        </label>
                        <div className="mt-2 flex flex-wrap justify-between gap-2">
                          <button className="meeting-submit-button" disabled={saving} type="submit">
                            {saving
                              ? <LoaderCircle aria-hidden="true" className="meeting-spinner" size={14} />
                              : <MessageCircle aria-hidden="true" size={14} />}
                            {replyTarget ? 'Kirim tanggapan' : 'Kirim pendapat'}
                          </button>
                          <div className="flex flex-wrap gap-2">
                            {simulation.stage === 'pendapat' && (
                              <button
                                className="meeting-outline-button"
                                disabled={saving}
                                onClick={() => handleStageChange('pembahasan')}
                                type="button"
                              >
                                Masuk Pembahasan <ArrowRight aria-hidden="true" size={13} />
                              </button>
                            )}
                            <button
                              className="meeting-outline-button"
                              disabled={saving || !simulation.messages.length}
                              onClick={() => handleStageChange('kesimpulan')}
                              type="button"
                            >
                              Ke Kesimpulan <ArrowRight aria-hidden="true" size={13} />
                            </button>
                          </div>
                        </div>
                      </form>
                    </div>
                  )}

                  {/* Stage 4: Kesimpulan & AI Fasilitator */}
                  {simulation.stage === 'kesimpulan' && (
                    <div className="mt-4 space-y-4 border-t border-[#eee4d7] pt-4">
                      <div className="rounded-md border border-[#e3d2bc] bg-[#fbf5ec] p-4">
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div>
                            <p className="meeting-eyebrow">AI sebagai fasilitator</p>
                            <h3 className="mt-1 font-display text-lg font-semibold text-ink">Rangkuman &amp; Rekomendasi Non-Mengikat</h3>
                            <p className="mt-1 text-xs text-[#6e5e51]">
                              AI merangkum pendapat tiap peran dan menyusun saran musyawarah — bukan memutuskan hukum adat.
                            </p>
                          </div>
                          <button
                            className="meeting-submit-button"
                            disabled={facilitating || saving || !simulation.messages.length}
                            onClick={handleRunFacilitator}
                            type="button"
                          >
                            {facilitating
                              ? <LoaderCircle aria-hidden="true" className="meeting-spinner" size={14} />
                              : <Sparkles aria-hidden="true" size={14} />}
                            {facilitating ? 'Merangkum...' : 'Rangkum dengan AI'}
                          </button>
                        </div>

                        {simulation.aiSummary && (
                          <div className="mt-3 border-t border-[#e6d6c2] pt-3 text-xs leading-6 text-[#4a3b34]">
                            <p className="whitespace-pre-line">{simulation.aiSummary.answer}</p>
                            {simulation.aiSummary.clarifyingQuestions?.length > 0 && (
                              <div className="mt-2">
                                <strong className="block text-[11px] text-[#713044]">Hal yang perlu diklarifikasi lebih lanjut:</strong>
                                <ul className="mt-1 list-disc pl-4">
                                  {simulation.aiSummary.clarifyingQuestions.map((item, idx) => (
                                    <li key={`${item}-${idx}`}>{item}</li>
                                  ))}
                                </ul>
                              </div>
                            )}
                          </div>
                        )}
                      </div>

                      <form className="meeting-edit-form" onSubmit={handleSaveConclusion}>
                        <label className="meeting-field">
                          <span>Status musyawarah</span>
                          <select
                            onChange={(event) => setStatusInput(event.target.value)}
                            value={statusInput}
                          >
                            {meetingStatuses.map((status) => (
                              <option key={status.value} value={status.value}>{status.label}</option>
                            ))}
                          </select>
                        </label>
                        <label className="meeting-field">
                          <span>Kesimpulan &amp; hasil musyawarah</span>
                          <textarea
                            onChange={(event) => setHasilInput(event.target.value)}
                            placeholder="Tuliskan atau sunting kesimpulan bersama kaum berdasarkan hasil pembahasan..."
                            required
                            rows={6}
                            value={hasilInput}
                          />
                        </label>
                        <div className="meeting-form-actions">
                          <button className="meeting-submit-button" disabled={saving || deleting} type="submit">
                            {saving
                              ? <LoaderCircle aria-hidden="true" className="meeting-spinner" size={14} />
                              : <Save aria-hidden="true" size={14} />}
                            {saving ? 'Menyimpan...' : 'Simpan hasil musyawarah'}
                          </button>
                          <button
                            className="meeting-delete-button"
                            disabled={saving || deleting}
                            onClick={deleteMeeting}
                            type="button"
                          >
                            <Trash2 aria-hidden="true" size={14} /> Hapus sesi
                          </button>
                        </div>
                      </form>
                    </div>
                  )}
                </>
              )}
            </section>

            {/* Sidebar: daftar sesi tersimpan */}
            <aside className="meeting-sidebar">
              <section aria-label="Daftar musyawarah" className="meeting-panel meeting-list-panel">
                <div className="meeting-discussion-heading">
                  <div>
                    <h2>Daftar musyawarah</h2>
                    <p>{meetings.length} sesi tersimpan di backend</p>
                  </div>
                </div>

                {listError && (
                  <p aria-live="assertive" className="meeting-error">
                    <AlertCircle aria-hidden="true" size={15} />
                    <span>Gagal memuat: {listError}</span>
                    <button onClick={() => refreshMeetings()} type="button">Coba lagi</button>
                  </p>
                )}

                <div aria-busy={listLoading} className="meeting-list">
                  {listLoading && meetings.length === 0 && (
                    <p className="meeting-state">
                      <LoaderCircle aria-hidden="true" className="meeting-spinner" size={16} />
                      Memuat daftar musyawarah...
                    </p>
                  )}
                  {!listLoading && !listError && meetings.length === 0 && (
                    <p className="meeting-state">Belum ada sesi musyawarah. Buat sesi pertama untuk memulai.</p>
                  )}
                  {meetings.map((meeting) => (
                    <button
                      aria-pressed={selectedId === meeting.id}
                      className={`meeting-list-item${selectedId === meeting.id ? ' meeting-list-item-active' : ''}`}
                      key={meeting.id}
                      onClick={() => {
                        setSelectedId(meeting.id)
                        setNotice('')
                      }}
                      type="button"
                    >
                      <span className="meeting-list-item-main">
                        <span className="meeting-list-item-id">SESI #{meeting.id}</span>
                        <strong>{meeting.judul}</strong>
                        <span>
                          {meeting.simulation.summary
                            || `${meeting.simulation.messages.length} pendapat tercatat`}
                        </span>
                      </span>
                      <span className={`meeting-status meeting-status-${meeting.status}`}>
                        {getStatusLabel(meeting.status)}
                      </span>
                    </button>
                  ))}
                </div>
              </section>

              <section className="meeting-panel meeting-capability-note">
                <p className="meeting-eyebrow">Data terhubung</p>
                <h2><Users aria-hidden="true" size={16} /> Konteks Ranji &amp; Harato</h2>
                <p>
                  Tersedia <strong>{ranjiPersons.length} anggota Ranji</strong> dan <strong>{haratoAssets.length} aset Harato Saya</strong> dari cerita pengguna untuk dijadikan bahan bahasan dalam sesi simulasi.
                </p>
              </section>
            </aside>
          </div>

          <aside className="meeting-adat-note">
            <strong><MessageCircle aria-hidden="true" size={14} /> Adat Salingka Nagari</strong>
            <span>Simulasi digital dan rangkuman fasilitator AI hanya alat bantu dokumentasi serta pembelajaran, bukan pengganti musyawarah mufakat kaum atau keputusan adat.</span>
          </aside>
        </div>

        {isCreateOpen && (
          <div
            className="modal-backdrop"
            onMouseDown={(event) => {
              if (event.target === event.currentTarget && !creating) setIsCreateOpen(false)
            }}
          >
            <section aria-labelledby="meeting-create-title" aria-modal="true" className="modal-panel" role="dialog">
              <div className="meeting-modal-heading">
                <div>
                  <p className="eyebrow">Sesi simulasi baru</p>
                  <h2 id="meeting-create-title">Buat musyawarah</h2>
                </div>
                <button
                  aria-label="Tutup"
                  className="meeting-close-button"
                  disabled={creating}
                  onClick={() => setIsCreateOpen(false)}
                  type="button"
                >
                  <X aria-hidden="true" size={17} />
                </button>
              </div>
              <form className="meeting-edit-form" onSubmit={createMeeting}>
                <label className="meeting-field">
                  <span>Judul / topik persoalan</span>
                  <input
                    autoFocus
                    onChange={(event) => setCreateForm((current) => ({ ...current, judul: event.target.value }))}
                    placeholder="Contoh: Pemanfaatan Sawah Kaum"
                    required
                    value={createForm.judul}
                  />
                </label>
                <label className="meeting-field">
                  <span>Konteks awal (opsional)</span>
                  <textarea
                    onChange={(event) => setCreateForm((current) => ({ ...current, summary: event.target.value }))}
                    placeholder="Ringkasan persoalan yang ingin dimusyawarahkan..."
                    rows={4}
                    value={createForm.summary}
                  />
                </label>
                <p className="meeting-create-hint">Sesi dimulai dari tahap Pembukaan dengan status draf.</p>
                <div className="meeting-form-actions">
                  <button className="meeting-submit-button" disabled={creating} type="submit">
                    {creating
                      ? <LoaderCircle aria-hidden="true" className="meeting-spinner" size={14} />
                      : <Plus aria-hidden="true" size={14} />}
                    {creating ? 'Membuat...' : 'Mulai simulasi'}
                  </button>
                  <button
                    className="meeting-outline-button"
                    disabled={creating}
                    onClick={() => setIsCreateOpen(false)}
                    type="button"
                  >
                    Batal
                  </button>
                </div>
              </form>
            </section>
          </div>
        )}
      </main>
    </TranslatedUi>
  )
}

export default MusyawarahPage
