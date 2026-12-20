import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, ArrowRight, Check, GitBranch, LoaderCircle, Minus, Plus, RefreshCw, Trash2, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { apiRequest } from '../services/apiClient'
import { TranslatedUi } from '../i18n/LanguageContext'
import { clearActiveStoryId, getActiveStoryId, setActiveStoryId } from '../utils/storySession'

function displayValue(value) {
  if (value == null) return ''
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  if (Array.isArray(value)) return value.map(displayValue).filter(Boolean).join(', ')
  if (typeof value === 'object') return JSON.stringify(value)
  return ''
}

function mapExtractionDraft(draft) {
  const result = draft?.hasil_ekstraksi
  if (!result || typeof result !== 'object' || Array.isArray(result)) {
    throw new Error('Backend tidak mengembalikan hasil_ekstraksi yang valid.')
  }

  const keluarga = result.keluarga ?? []
  const harta = result.harta ?? []
  const relationships = result.relationships ?? []
  const clarificationQuestions = result.clarification_questions ?? []
  const uncertainPoints = result.uncertain_points ?? []
  if (![keluarga, harta, relationships, clarificationQuestions, uncertainPoints].every(Array.isArray)) {
    throw new Error('Format hasil ekstraksi dari backend tidak valid.')
  }

  const summary = displayValue(result.summary).trim()
  if (
    !keluarga.length
    && !harta.length
    && !relationships.length
    && !clarificationQuestions.length
    && !uncertainPoints.length
    && !summary
  ) {
    throw new Error('AI selesai memproses cerita, tetapi tidak menemukan data untuk ditampilkan. Periksa cerita lalu coba lagi.')
  }

  const members = keluarga.map((person, index) => {
    if (!person || typeof person.nama !== 'string' || !person.nama.trim()) {
      throw new Error('Data anggota keluarga dari backend tidak memiliki nama yang valid.')
    }

    const details = [
      person.ibu && `Ibu: ${person.ibu}`,
      person.ayah && `Ayah: ${person.ayah}`,
    ].filter(Boolean)

    return {
      id: `P-${String(index + 1).padStart(2, '0')}`,
      name: person.nama,
      sourceName: person.nama,
      relation: person.hubungan || 'Hubungan belum disebut',
      relationshipValue: person.hubungan || null,
      detail: details.join(' · ') || 'Detail belum disebut',
      gender: person.jenis_kelamin || '',
      motherName: typeof person.ibu === 'string' ? person.ibu.trim() : '',
      fatherName: typeof person.ayah === 'string' ? person.ayah.trim() : '',
      evidence: displayValue(person.evidence).trim(),
      needsReview: false,
    }
  })

  const assets = harta.map((asset, index) => {
    if (!asset || typeof asset.nama_aset !== 'string' || !asset.nama_aset.trim()) {
      throw new Error('Data aset dari backend tidak memiliki nama_aset yang valid.')
    }

    return {
      id: `A-${String(index + 1).padStart(2, '0')}`,
      index,
      name: asset.nama_aset,
      type: asset.jenis_aset || '',
      category: asset.kategori || '',
      location: asset.lokasi || '',
      owner: displayValue(asset.pemilik_dilaporkan || asset.pemilik).trim(),
      evidence: displayValue(asset.evidence).trim(),
    }
  })

  const mappedRelationships = relationships.map((relationship) => {
    if (
      !relationship
      || typeof relationship.person_1 !== 'string'
      || typeof relationship.person_2 !== 'string'
      || typeof relationship.relationship !== 'string'
    ) {
      throw new Error('Format relationships dari backend tidak valid.')
    }
    return {
      ...relationship,
      evidence: displayValue(relationship.evidence).trim(),
    }
  })

  const mappedQuestions = clarificationQuestions.map((item) => {
    if (typeof item === 'string' && item.trim()) {
      return { question: item.trim(), reason: '' }
    }
    if (item && typeof item.question === 'string' && item.question.trim()) {
      return {
        question: item.question.trim(),
        reason: displayValue(item.reason).trim(),
      }
    }
    throw new Error('Format pertanyaan klarifikasi dari backend tidak valid.')
  })

  const mappedUncertainPoints = uncertainPoints
    .map((item) => displayValue(item).trim())
    .filter(Boolean)

  return {
    members,
    assets,
    relationships: mappedRelationships,
    clarificationQuestions: mappedQuestions,
    uncertainPoints: mappedUncertainPoints,
    summary,
    rawResult: result,
  }
}

function mapRanjiTree(nodes, personsById = {}) {
  if (!Array.isArray(nodes)) {
    throw new Error('Backend tidak mengembalikan array data pohon Ranji yang valid.')
  }

  function mapNode(node) {
    if (!node || node.id == null || typeof node.nama !== 'string' || !node.nama.trim()) {
      throw new Error('Data pohon Ranji dari backend tidak valid.')
    }

    const children = node.anak ?? []
    if (!Array.isArray(children)) {
      throw new Error('Format anggota anak pada pohon Ranji tidak valid.')
    }

    const personRecord = personsById[node.id] ?? null
    const details = [
      node.jenis_kelamin && `Jenis kelamin: ${node.jenis_kelamin}`,
      node.tanggal_lahir && `Tanggal lahir: ${node.tanggal_lahir}`,
      node.ibu?.nama && `Ibu: ${node.ibu.nama}`,
      node.ayah?.nama && `Ayah: ${node.ayah.nama}`,
    ].filter(Boolean)

    return {
      id: `DB-${node.id}`,
      dbId: node.id,
      name: node.nama,
      gender: node.jenis_kelamin || '',
      birthDate: node.tanggal_lahir || '',
      motherId: node.ibu?.id ?? personRecord?.ibu_id ?? null,
      fatherId: node.ayah?.id ?? personRecord?.ayah_id ?? null,
      relation: personRecord?.hubungan || 'Anggota Ranji',
      detail: details.join(' · ') || 'Detail belum tersedia',
      children: children.map(mapNode),
    }
  }

  return nodes.map(mapNode)
}

function buildDraftPreviewTree(members, relationships = []) {
  if (!Array.isArray(members) || !members.length) return []

  const memberByKey = new Map()
  for (const member of members) {
    const key = member.name.trim().toLowerCase()
    if (key && !memberByKey.has(key)) {
      memberByKey.set(key, member)
    }
  }

  const parentByChild = new Map()
  const isFemale = (key) => {
    const gender = memberByKey.get(key)?.gender || ''
    return gender.toLowerCase() === 'perempuan'
  }

  function assignParent(childKey, parentKey, preferOverwrite = false) {
    if (!childKey || !parentKey || childKey === parentKey) return
    if (!memberByKey.has(childKey) || !memberByKey.has(parentKey)) return

    if (!parentByChild.has(childKey)) {
      parentByChild.set(childKey, parentKey)
      return
    }

    const currentParent = parentByChild.get(childKey)
    if (preferOverwrite && !isFemale(currentParent) && isFemale(parentKey)) {
      parentByChild.set(childKey, parentKey)
    }
  }

  // 1. Explicit mother links (matrilineal priority).
  for (const member of members) {
    const childKey = member.name.trim().toLowerCase()
    const motherKey = (member.motherName || '').trim().toLowerCase()
    if (motherKey) assignParent(childKey, motherKey, true)
  }

  // 2. Parent -> child relationships from AI Service ("anak": person_1 = parent, person_2 = child).
  for (const relationship of relationships) {
    if ((relationship?.relationship || '').trim().toLowerCase() !== 'anak') continue
    const parentKey = (relationship.person_1 || '').trim().toLowerCase()
    const childKey = (relationship.person_2 || '').trim().toLowerCase()
    assignParent(childKey, parentKey, true)
  }

  // 3. Fallback to explicit father link if no parent is assigned yet.
  for (const member of members) {
    const childKey = member.name.trim().toLowerCase()
    const fatherKey = (member.fatherName || '').trim().toLowerCase()
    if (fatherKey) assignParent(childKey, fatherKey, false)
  }

  const childrenByParent = new Map()
  for (const [childKey, parentKey] of parentByChild.entries()) {
    if (!childrenByParent.has(parentKey)) {
      childrenByParent.set(parentKey, [])
    }
    childrenByParent.get(parentKey).push(childKey)
  }

  const builtKeys = new Set()

  function buildNode(key, pathVisited = new Set()) {
    if (pathVisited.has(key)) return null
    const member = memberByKey.get(key)
    if (!member) return null

    builtKeys.add(key)
    const nextVisited = new Set(pathVisited)
    nextVisited.add(key)

    const childNodes = (childrenByParent.get(key) || [])
      .map((childKey) => buildNode(childKey, nextVisited))
      .filter(Boolean)

    return {
      id: member.id,
      dbId: null,
      isDraft: true,
      name: member.name,
      gender: member.gender || '',
      relation: member.relation,
      detail: member.detail,
      children: childNodes,
    }
  }

  const roots = []
  for (const key of memberByKey.keys()) {
    if (!parentByChild.has(key)) {
      const node = buildNode(key)
      if (node) roots.push(node)
    }
  }

  // Ensure nodes involved in pure cycles are still shown instead of dropped.
  for (const key of memberByKey.keys()) {
    if (!builtKeys.has(key)) {
      const node = buildNode(key)
      if (node) roots.push(node)
    }
  }

  return roots
}

function collectTreeDbIds(nodes, ids = new Set()) {
  for (const node of nodes) {
    if (node.dbId != null) ids.add(node.dbId)
    if (node.children?.length) collectTreeDbIds(node.children, ids)
  }
  return ids
}

function countRanjiMembers(nodes) {
  return nodes.reduce(
    (total, node) => total + 1 + countRanjiMembers(node.children),
    0,
  )
}

function RanjiTreeBranch({ members, onSelect }) {
  if (!members.length) return null

  return (
    <TranslatedUi>
    <ul className="ranji-tree-branch">
      {members.map((member) => (
        <li key={member.id}>
          <PersonCard member={member} onSelect={onSelect} />
          <RanjiTreeBranch members={member.children} onSelect={onSelect} />
        </li>
      ))}
    </ul>
    </TranslatedUi>
  )
}

function PersonCard({ member, onSelect }) {
  return (
    <TranslatedUi>
    <button className="ranji-person-card" onClick={() => onSelect(member)} type="button">
      <span className="ranji-person-role">
        {member.relation} · {member.id}
      </span>
      <span className="ranji-person-name">{member.name}</span>
      <span className="ranji-person-detail">{member.detail}</span>
    </button>
    </TranslatedUi>
  )
}

function MemberDialog({ member, allPersons, onClose, onSave, onDelete }) {
  const [name, setName] = useState(member?.name ?? '')
  const [gender, setGender] = useState(member?.gender ?? '')
  const [birthDate, setBirthDate] = useState(member?.birthDate ?? '')
  const [relation, setRelation] = useState(
    member?.relation && member.relation !== 'Anggota Ranji' ? member.relation : '',
  )
  const [motherId, setMotherId] = useState(member?.motherId != null ? String(member.motherId) : '')
  const [fatherId, setFatherId] = useState(member?.fatherId != null ? String(member.fatherId) : '')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const motherOptions = allPersons.filter(
    (person) => person.jenis_kelamin === 'Perempuan' && person.id !== member?.dbId,
  )
  const fatherOptions = allPersons.filter(
    (person) => person.jenis_kelamin === 'Laki-laki' && person.id !== member?.dbId,
  )

  async function submit(event) {
    event.preventDefault()
    if (name.trim().length < 2) {
      setError('Nama lengkap minimal 2 karakter.')
      return
    }
    if (!gender) {
      setError('Pilih jenis kelamin anggota keluarga.')
      return
    }

    setSubmitting(true)
    setError('')
    try {
      await onSave({
        dbId: member?.dbId ?? null,
        nama: name.trim(),
        jenis_kelamin: gender,
        tanggal_lahir: birthDate || null,
        hubungan: relation.trim() || null,
        ibu_id: motherId ? Number(motherId) : null,
        ayah_id: fatherId ? Number(fatherId) : null,
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menyimpan anggota ke backend.')
      setSubmitting(false)
    }
  }

  async function handleDelete() {
    if (!member?.dbId || !onDelete) return
    if (!window.confirm(`Hapus anggota “${member.name}” dari database?`)) return
    setSubmitting(true)
    setError('')
    try {
      await onDelete(member.dbId)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menghapus anggota dari backend.')
      setSubmitting(false)
    }
  }

  return (
    <TranslatedUi>
    <div className="modal-backdrop" onMouseDown={(event) => {
      if (event.target === event.currentTarget && !submitting) onClose()
    }}>
      <section aria-labelledby="member-dialog-title" aria-modal="true" className="modal-panel" role="dialog">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="eyebrow">{member?.dbId ? `Edit anggota · ID ${member.dbId}` : 'Tambah anggota'}</p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-ink" id="member-dialog-title">
              {member?.dbId ? 'Perbarui anggota' : 'Tambah anggota'}
            </h2>
          </div>
          <button aria-label="Tutup" className="rounded-full border border-stone-300 p-2 text-stone-600" disabled={submitting} onClick={onClose} type="button">
            <X size={17} />
          </button>
        </div>
        <form className="mt-5 space-y-4" onSubmit={submit}>
          <label>
            <span className="field-label">Nama lengkap</span>
            <input autoFocus className="field-control" disabled={submitting} onChange={(event) => setName(event.target.value)} placeholder="Masukkan nama" required value={name} />
          </label>
          <label>
            <span className="field-label">Jenis kelamin</span>
            <select className="field-control" disabled={submitting} onChange={(event) => setGender(event.target.value)} required value={gender}>
              <option value="">Pilih jenis kelamin</option>
              <option value="Perempuan">Perempuan</option>
              <option value="Laki-laki">Laki-laki</option>
            </select>
          </label>
          <label>
            <span className="field-label">Tanggal lahir (opsional)</span>
            <input className="field-control" disabled={submitting} onChange={(event) => setBirthDate(event.target.value)} type="date" value={birthDate} />
          </label>
          <label>
            <span className="field-label">Hubungan keluarga (opsional)</span>
            <input className="field-control" disabled={submitting} onChange={(event) => setRelation(event.target.value)} placeholder="Contoh: Ibu, Mamak, Nenek" value={relation} />
          </label>
          <label>
            <span className="field-label">Ibu (opsional)</span>
            <select className="field-control" disabled={submitting} onChange={(event) => setMotherId(event.target.value)} value={motherId}>
              <option value="">Tidak dihubungkan</option>
              {motherOptions.map((person) => (
                <option key={person.id} value={person.id}>{person.nama} · ID {person.id}</option>
              ))}
            </select>
          </label>
          <label>
            <span className="field-label">Ayah (opsional)</span>
            <select className="field-control" disabled={submitting} onChange={(event) => setFatherId(event.target.value)} value={fatherId}>
              <option value="">Tidak dihubungkan</option>
              {fatherOptions.map((person) => (
                <option key={person.id} value={person.id}>{person.nama} · ID {person.id}</option>
              ))}
            </select>
          </label>
          {error && (
            <p aria-live="assertive" className="ranji-tree-error">
              <AlertCircle aria-hidden="true" size={15} />
              <span>{error}</span>
            </p>
          )}
          <div className="flex flex-wrap justify-between gap-2 pt-2">
            <div>
              {member?.dbId && (
                <button className="button button-outline text-red-700" disabled={submitting} onClick={handleDelete} type="button">
                  <Trash2 aria-hidden="true" size={14} /> Hapus
                </button>
              )}
            </div>
            <div className="flex flex-wrap justify-end gap-2">
              <button className="button button-outline" disabled={submitting} onClick={onClose} type="button">Batal</button>
              <button className="button button-primary" disabled={submitting} type="submit">
                {submitting ? 'Menyimpan...' : 'Simpan anggota'}
              </button>
            </div>
          </div>
        </form>
      </section>
    </div>
    </TranslatedUi>
  )
}

function RanjiPage() {
  const [members, setMembers] = useState([])
  const [assets, setAssets] = useState([])
  const [relationships, setRelationships] = useState([])
  const [clarificationQuestions, setClarificationQuestions] = useState([])
  const [uncertainPoints, setUncertainPoints] = useState([])
  const [rawHasilEkstraksi, setRawHasilEkstraksi] = useState(null)
  const [assetsDirty, setAssetsDirty] = useState(false)
  const [summary, setSummary] = useState('')
  const [story, setStory] = useState('')
  const [extractedStory, setExtractedStory] = useState('')
  const [interviewee, setInterviewee] = useState('')
  const [dialog, setDialog] = useState(null)
  const [notice, setNotice] = useState('')
  const [noticeType, setNoticeType] = useState('success')
  const [draftId, setDraftId] = useState(null)
  const [activeStoryId, setActiveStoryIdState] = useState(() => getActiveStoryId())
  const [draftStatus, setDraftStatus] = useState('')
  const [pendingDrafts, setPendingDrafts] = useState([])
  const [hasLiveResults, setHasLiveResults] = useState(false)
  const [hasAttemptedExtraction, setHasAttemptedExtraction] = useState(false)
  const [ranjiTree, setRanjiTree] = useState(null)
  const [allPersons, setAllPersons] = useState([])
  const [savedRelationships, setSavedRelationships] = useState([])
  const [relationshipSavingId, setRelationshipSavingId] = useState(null)
  const [treeLoading, setTreeLoading] = useState(true)
  const [treeError, setTreeError] = useState('')
  const [loading, setLoading] = useState(false)
  const [actionLoading, setActionLoading] = useState(false)
  const [treeViewMode, setTreeViewMode] = useState('database')
  const [zoom, setZoom] = useState(100)
  const storyMatchesDraft = hasLiveResults && extractedStory === story.trim()

  const applyExtractedDraft = useCallback((draft) => {
    setDraftId(draft.id)
    setDraftStatus(draft.status || 'menunggu_review')
    setStory(draft.cerita || '')
    setExtractedStory((draft.cerita || '').trim())
    setAssetsDirty(false)

    if (!draft.hasil_ekstraksi) {
      setRawHasilEkstraksi(null)
      setMembers([])
      setAssets([])
      setRelationships([])
      setClarificationQuestions([])
      setUncertainPoints([])
      setSummary('')
      setHasLiveResults(false)
      setHasAttemptedExtraction(false)
      setTreeViewMode('database')
      return false
    }

    const result = mapExtractionDraft(draft)
    setRawHasilEkstraksi(result.rawResult)
    setMembers(result.members)
    setAssets(result.assets)
    setRelationships(result.relationships)
    setClarificationQuestions(result.clarificationQuestions)
    setUncertainPoints(result.uncertainPoints)
    setSummary(result.summary)
    setHasLiveResults(true)
    setHasAttemptedExtraction(true)
    setTreeViewMode(result.members.length > 0 ? 'draft' : 'database')
    return true
  }, [])

  const refreshPendingDrafts = useCallback(async () => {
    setPendingDrafts([])
  }, [])

  const refreshRanjiTree = useCallback(async (showSuccessNotice = false, overrideStoryId = undefined) => {
    const targetStoryId = overrideStoryId === undefined ? activeStoryId : overrideStoryId
    if (!targetStoryId) {
      setRanjiTree([])
      setAllPersons([])
      setSavedRelationships([])
      setTreeLoading(false)
      setTreeError('')
      return true
    }

    setTreeLoading(true)
    setTreeError('')
    try {
      const [treeResult, personsResult, relationshipsResult] = await Promise.allSettled([
        apiRequest(`/ranji/tree?story_id=${targetStoryId}`),
        apiRequest(`/persons/?story_id=${targetStoryId}`),
        apiRequest(`/family-relationships/?story_id=${targetStoryId}`),
      ])
      if (treeResult.status === 'rejected') throw treeResult.reason
      const response = treeResult.value
      if (response?.success !== true) {
        throw new Error(response?.message || 'Backend tidak mengonfirmasi keberhasilan pemuatan pohon Ranji.')
      }

      const loadedPersons = personsResult.status === 'fulfilled' && Array.isArray(personsResult.value)
        ? personsResult.value
        : []
      setAllPersons(loadedPersons)
      const personsById = Object.fromEntries(loadedPersons.map((person) => [person.id, person]))
      setRanjiTree(mapRanjiTree(response.data, personsById))

      if (relationshipsResult.status === 'fulfilled' && Array.isArray(relationshipsResult.value)) {
        setSavedRelationships(relationshipsResult.value)
      }

      if (showSuccessNotice) {
        setNoticeType('success')
        setNotice('Data Ranji dan relasi keluarga sesi ini berhasil dimuat ulang.')
      }
      return true
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Kesalahan respons backend.'
      setTreeError(message)
      if (showSuccessNotice) {
        setNoticeType('error')
        setNotice(`Pohon Ranji gagal dimuat ulang: ${message}`)
      }
      return false
    } finally {
      setTreeLoading(false)
    }
  }, [activeStoryId])

  useEffect(() => {
    if (!activeStoryId) {
      setRanjiTree([])
      setAllPersons([])
      setSavedRelationships([])
      setTreeLoading(false)
      return
    }
    refreshRanjiTree(false, activeStoryId)
    apiRequest(`/extraction-drafts/${activeStoryId}`)
      .then((draft) => {
        if (draft && draft.id === activeStoryId) {
          applyExtractedDraft(draft)
        }
      })
      .catch(() => {
        clearActiveStoryId()
        setActiveStoryIdState(null)
      })
  }, [activeStoryId, refreshRanjiTree, applyExtractedDraft])

  async function runExtraction() {
    if (story.trim().length < 10) {
      setNoticeType('error')
      setNotice('Cerita keluarga minimal 10 karakter sebelum dapat diproses.')
      return
    }

    setLoading(true)
    setNotice('')
    setDraftId(null)
    setDraftStatus('')
    setHasLiveResults(false)
    setExtractedStory('')
    setHasAttemptedExtraction(true)
    setMembers([])
    setAssets([])
    setRelationships([])
    setClarificationQuestions([])
    setUncertainPoints([])
    setRawHasilEkstraksi(null)
    setAssetsDirty(false)
    setSummary('')

    try {
      const createdDraft = await apiRequest('/extraction-drafts/', {
        method: 'POST',
        body: JSON.stringify({ cerita: story.trim() }),
      })
      if (createdDraft?.id == null) {
        throw new Error('Backend tidak mengembalikan ID draft.')
      }

      setDraftId(createdDraft.id)
      setActiveStoryId(createdDraft.id)
      setActiveStoryIdState(createdDraft.id)
      const extractedDraft = await apiRequest(`/extraction-drafts/${createdDraft.id}/extract`, { method: 'POST' })
      applyExtractedDraft(extractedDraft)

      try {
        const approvedDraft = await apiRequest(`/extraction-drafts/${createdDraft.id}/approve`, {
          method: 'POST',
        })
        setDraftStatus(approvedDraft.status || 'disetujui')
        setTreeViewMode('draft')
        await Promise.all([refreshRanjiTree(false, createdDraft.id), refreshPendingDrafts()])
        setNoticeType('success')
        setNotice('Cerita berhasil diproses oleh AI, ditampilkan sebagai pohon Ranji, dan disimpan ke database.')
      } catch (approveError) {
        await refreshPendingDrafts()
        setNoticeType('error')
        const message = approveError instanceof Error
          ? approveError.message
          : 'Hasil AI belum dapat disimpan otomatis.'
        setNotice(`Pratinjau pohon Ranji ditampilkan, tetapi penyimpanan otomatis tertunda: ${message}`)
      }
    } catch (error) {
      setNoticeType('error')
      setNotice(error instanceof Error ? error.message : 'Terjadi kesalahan saat menghubungi backend.')
    } finally {
      setLoading(false)
    }
  }

  async function openPendingDraft(id) {
    if (loading || actionLoading) return
    setLoading(true)
    setNotice('')
    try {
      const draft = await apiRequest(`/extraction-drafts/${id}`)
      const hasResult = applyExtractedDraft(draft)
      setNoticeType('success')
      setNotice(
        hasResult
          ? `Draft #${id} dimuat kembali untuk ditinjau.`
          : `Draft #${id} dimuat, belum memiliki hasil ekstraksi. Klik Susun Ranji untuk memproses.`,
      )
    } catch (error) {
      setNoticeType('error')
      setNotice(error instanceof Error ? error.message : 'Gagal memuat draft.')
    } finally {
      setLoading(false)
    }
  }

  async function deletePendingDraft(id) {
    if (loading || actionLoading) return
    if (!window.confirm(`Hapus draft #${id} dari backend?`)) return
    setActionLoading(true)
    setNotice('')
    try {
      await apiRequest(`/extraction-drafts/${id}`, { method: 'DELETE' })
      if (draftId === id) {
        setDraftId(null)
        setDraftStatus('')
        setHasLiveResults(false)
        setMembers([])
        setAssets([])
        setRelationships([])
        setClarificationQuestions([])
        setUncertainPoints([])
        setRawHasilEkstraksi(null)
        setAssetsDirty(false)
        setSummary('')
        setTreeViewMode('database')
      }
      await refreshPendingDrafts()
      setNoticeType('success')
      setNotice(`Draft #${id} berhasil dihapus.`)
    } catch (error) {
      setNoticeType('error')
      setNotice(error instanceof Error ? error.message : 'Gagal menghapus draft.')
    } finally {
      setActionLoading(false)
    }
  }

  function updateAssetField(index, field, value) {
    setAssets((current) => current.map((asset) => (
      asset.index === index ? { ...asset, [field]: value } : asset
    )))
    setAssetsDirty(true)
  }

  async function persistAssetEditsIfNeeded() {
    if (!draftId || !rawHasilEkstraksi || !assets.length) return true

    for (const asset of assets) {
      const jenis = asset.type.trim()
      if (jenis.length < 2) {
        setNoticeType('error')
        setNotice(`Lengkapi jenis aset untuk “${asset.name}” (minimal 2 karakter) sebelum menyetujui draft.`)
        return false
      }
    }

    if (!assetsDirty) return true

    const updatedHarta = (rawHasilEkstraksi.harta ?? []).map((item, idx) => {
      const edited = assets.find((asset) => asset.index === idx)
      if (!edited) return item
      return {
        ...item,
        jenis_aset: edited.type.trim() || null,
        kategori: edited.category.trim() || null,
        lokasi: edited.location.trim() || null,
      }
    })
    const updatedHasil = {
      ...rawHasilEkstraksi,
      harta: updatedHarta,
    }
    const updatedDraft = await apiRequest(`/extraction-drafts/${draftId}`, {
      method: 'PUT',
      body: JSON.stringify({ hasil_ekstraksi: updatedHasil }),
    })
    setRawHasilEkstraksi(updatedDraft.hasil_ekstraksi ?? updatedHasil)
    setAssetsDirty(false)
    return true
  }

  async function updateDraftStatus(action) {
    if (!draftId || actionLoading) return
    if (
      action === 'reject'
      && !window.confirm('Tolak hasil ekstraksi ini? Draft akan ditandai sebagai ditolak.')
    ) return

    setActionLoading(true)
    setNotice('')
    try {
      const updatedDraft = await apiRequest(`/extraction-drafts/${draftId}/${action}`, {
        method: 'POST',
      })
      setDraftStatus(updatedDraft.status || (action === 'approve' ? 'disetujui' : 'ditolak'))
      await refreshPendingDrafts()
      if (action === 'approve') {
        setTreeViewMode(members.length > 0 ? 'draft' : 'database')
        await refreshRanjiTree()
        setNoticeType('success')
        setNotice('Draft disetujui dan data telah disimpan ke database.')
      } else {
        setNoticeType('success')
        setNotice('Draft hasil ekstraksi berhasil ditolak.')
      }
    } catch (error) {
      setNoticeType('error')
      setNotice(error instanceof Error ? error.message : 'Status draft gagal diperbarui.')
    } finally {
      setActionLoading(false)
    }
  }

  async function approveDraftDirectly() {
    if (!draftId || actionLoading) return
    if (draftStatus === 'disetujui') {
      await refreshRanjiTree(false, draftId)
      setTreeViewMode('database')
      setNoticeType('success')
      setNotice(`Draft #${draftId} sudah pernah diproses dan tersimpan. Menampilkan hasil Ranji yang tersimpan.`)
      return
    }
    if (!storyMatchesDraft) {
      setNoticeType('error')
      setNotice('Cerita telah berubah setelah pemrosesan. Susun Ranji kembali sebelum menyimpan hasil ini.')
      return
    }

    setActionLoading(true)
    setNotice('')
    try {
      const latestDraft = await apiRequest(`/extraction-drafts/${draftId}`)
      if (latestDraft?.status === 'disetujui') {
        setDraftStatus('disetujui')
        await refreshRanjiTree(false, draftId)
        setTreeViewMode('database')
        setNoticeType('success')
        setNotice(`Draft #${draftId} sudah pernah diproses dan tersimpan. Menampilkan hasil Ranji yang tersimpan.`)
        return
      }
      if (latestDraft?.status === 'ditolak') {
        setDraftStatus('ditolak')
        setNoticeType('error')
        setNotice(`Draft #${draftId} sudah ditolak. Jalankan Susun Ranji kembali untuk membuat draft baru.`)
        return
      }

      const savedOk = await persistAssetEditsIfNeeded()
      if (!savedOk) return

      const updatedDraft = await apiRequest(`/extraction-drafts/${draftId}/approve`, {
        method: 'POST',
      })
      setDraftStatus(updatedDraft.status || 'disetujui')
      setTreeViewMode(members.length > 0 ? 'draft' : 'database')
      await refreshRanjiTree(false, draftId)
      setNoticeType('success')
      setNotice('Draft disetujui dan data telah disimpan ke database.')
    } catch (error) {
      setNoticeType('error')
      setNotice(error instanceof Error ? error.message : 'Status draft gagal diperbarui.')
    } finally {
      setActionLoading(false)
    }
  }

  async function saveMember(payload) {
    if (payload.dbId != null) {
      const { dbId, ...body } = payload
      await apiRequest(`/persons/${dbId}`, {
        method: 'PUT',
        body: JSON.stringify(body),
      })
      setNoticeType('success')
      setNotice(`Data anggota “${body.nama}” berhasil diperbarui di backend.`)
    } else {
      const { dbId: _unused, ...body } = payload
      const endpoint = activeStoryId ? `/persons/?story_id=${activeStoryId}` : '/persons/'
      await apiRequest(endpoint, {
        method: 'POST',
        body: JSON.stringify(body),
      })
      setNoticeType('success')
      setNotice(`Anggota baru “${body.nama}” berhasil ditambahkan ke sesi ini.`)
    }
    setDialog(null)
    await refreshRanjiTree(false, activeStoryId)
  }

  async function deleteMember(dbId) {
    await apiRequest(`/persons/${dbId}`, { method: 'DELETE' })
    setDialog(null)
    await refreshRanjiTree()
    setNoticeType('success')
    setNotice('Anggota keluarga berhasil dihapus dari backend.')
  }

  async function updateRelationshipStatus(relationshipId, statusVerifikasi) {
    setRelationshipSavingId(relationshipId)
    setNotice('')
    try {
      const updated = await apiRequest(`/family-relationships/${relationshipId}`, {
        method: 'PUT',
        body: JSON.stringify({ status_verifikasi: statusVerifikasi }),
      })
      setSavedRelationships((current) => current.map((item) => (
        item.id === relationshipId ? updated : item
      )))
      setNoticeType('success')
      setNotice('Status verifikasi relasi keluarga diperbarui.')
    } catch (error) {
      setNoticeType('error')
      setNotice(error instanceof Error ? error.message : 'Gagal memperbarui status relasi.')
    } finally {
      setRelationshipSavingId(null)
    }
  }

  async function deleteRelationship(relationshipId) {
    if (!window.confirm('Hapus relasi keluarga ini dari database?')) return
    setRelationshipSavingId(relationshipId)
    setNotice('')
    try {
      await apiRequest(`/family-relationships/${relationshipId}`, { method: 'DELETE' })
      setSavedRelationships((current) => current.filter((item) => item.id !== relationshipId))
      setNoticeType('success')
      setNotice('Relasi keluarga berhasil dihapus.')
    } catch (error) {
      setNoticeType('error')
      setNotice(error instanceof Error ? error.message : 'Gagal menghapus relasi keluarga.')
    } finally {
      setRelationshipSavingId(null)
    }
  }

  const draftPreviewTree = hasLiveResults && members.length > 0
    ? buildDraftPreviewTree(members, relationships)
    : []
  const hasDraftPreview = hasLiveResults && draftPreviewTree.length > 0
  const showingDraftTree = treeViewMode === 'draft' && hasDraftPreview
  const displayedTreeCount = showingDraftTree
    ? countRanjiMembers(draftPreviewTree)
    : ranjiTree
      ? countRanjiMembers(ranjiTree)
      : 0
  const treeDbIds = ranjiTree ? collectTreeDbIds(ranjiTree) : new Set()
  const personsNotInTree = allPersons.filter((person) => !treeDbIds.has(person.id))
  const personNameById = Object.fromEntries(allPersons.map((person) => [person.id, person.nama]))

  function handleDraftNodeSelect(node) {
    setNoticeType('success')
    setNotice(
      draftStatus === 'disetujui'
        ? `“${node.name}” berasal dari hasil ekstraksi AI cerita ini (telah disimpan ke database).`
        : `“${node.name}” berasal dari hasil ekstraksi AI cerita ini.`,
    )
  }

  return (
    <TranslatedUi>
    <main className="ranji-page">
      <div className="ranji-container">
        <header className="ranji-page-intro">
          <div>
            <p className="ranji-eyebrow">01 / Silsilah keluarga</p>
            <h1>Ranji kaum</h1>
            <p>Susun silsilah matrilineal dari cerita keluarga, lalu periksa kembali sebelum menyimpannya.</p>
            <div className="ranji-tags">
              <span>Ranji keluarga</span>
              <span>Data dari cerita</span>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="ranji-session-tag">
              {activeStoryId != null
                ? `Sesi aktif · #${activeStoryId}`
                : 'Belum ada sesi aktif'}
            </span>
            {activeStoryId != null && (
              <button
                className="ranji-tree-reload"
                onClick={() => {
                  clearActiveStoryId()
                  setActiveStoryIdState(null)
                  setDraftId(null)
                  setDraftStatus('')
                  setStory('')
                  setExtractedStory('')
                  setHasLiveResults(false)
                  setHasAttemptedExtraction(false)
                  setMembers([])
                  setAssets([])
                  setRelationships([])
                  setClarificationQuestions([])
                  setUncertainPoints([])
                  setSummary('')
                  setRawHasilEkstraksi(null)
                  setRanjiTree([])
                  setAllPersons([])
                  setSavedRelationships([])
                  setTreeViewMode('database')
                  setNoticeType('success')
                  setNotice('Sesi baru dimulai. Silakan tulis cerita keluarga untuk menyusun Ranji.')
                }}
                type="button"
              >
                Sesi baru
              </button>
            )}
          </div>
        </header>

        <div className="ranji-layout">
          <div className="ranji-left-stack">
            <section className="ranji-panel ranji-story-panel">
              <p className="ranji-eyebrow">01 / Cerita keluarga</p>
              <h2>Ceritakan keluarga Anda</h2>
              <p className="ranji-section-description">
                Mulai dari garis ibu. Sebutkan nama, hubungan, suku, dan aset yang Anda ingat.
              </p>
              <label className="ranji-field">
                <span>Cerita keluarga</span>
                <textarea onChange={(event) => {
                  setStory(event.target.value)
                }} placeholder="Tuliskan cerita keluarga yang ingin disusun." value={story} />
              </label>
              <p className="ranji-hint">Sebutkan anggota keluarga dan hubungan yang diketahui.</p>
              <label className="ranji-field ranji-interviewee">
                <span>Nama narasumber (opsional)</span>
                <input onChange={(event) => setInterviewee(event.target.value)} value={interviewee} />
              </label>
              <button className="ranji-action-button ranji-primary-button ranji-submit-button" onClick={() => {
                runExtraction()
              }} disabled={loading || actionLoading} type="button">
                {loading
                  ? <><LoaderCircle aria-hidden="true" className="ranji-spinner" size={15} /> Memproses cerita...</>
                  : <>Susun Ranji <ArrowRight aria-hidden="true" size={10} /></>}
              </button>
              {pendingDrafts.length > 0 && (
                <div className="ranji-result-block ranji-pending-drafts">
                  <h3>Draft menunggu tinjauan ({pendingDrafts.length})</h3>
                  <ul className="ranji-result-list">
                    {pendingDrafts.slice(0, 5).map((draft) => (
                      <li className="ranji-pending-draft-item" key={draft.id}>
                        <button
                          className="ranji-pending-draft-open"
                          disabled={loading || actionLoading}
                          onClick={() => openPendingDraft(draft.id)}
                          type="button"
                        >
                          <strong>Draft #{draft.id}</strong>
                          <span>{(draft.cerita || '').slice(0, 65)}{(draft.cerita || '').length > 65 ? '…' : ''}</span>
                        </button>
                        <button
                          aria-label={`Hapus draft #${draft.id}`}
                          className="ranji-pending-draft-delete"
                          disabled={loading || actionLoading}
                          onClick={() => deletePendingDraft(draft.id)}
                          type="button"
                        >
                          <Trash2 aria-hidden="true" size={13} />
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>

            <article className="ranji-panel ranji-findings-panel">
              <div className="ranji-panel-title-row">
                <div>
                  <p className="ranji-eyebrow">02 / Temuan dari cerita</p>
                  <h2>Temuan dari cerita</h2>
                </div>
                <span className="ranji-ai-badge">
                  {hasLiveResults
                    ? storyMatchesDraft ? 'Hasil AI · tinjau' : 'Draft cerita sebelumnya'
                    : loading
                      ? 'Memproses'
                      : hasAttemptedExtraction
                        ? 'Belum ada hasil'
                      : 'Belum diproses'}
                </span>
              </div>
              <p className="ranji-section-description">
                Periksa detail bersama keluarga. Hasil AI merupakan draf dan belum terverifikasi.
              </p>
              <div className="ranji-stats">
                <div>
                  <strong>{members.length}</strong>
                  <span>Anggota keluarga</span>
                </div>
                <div>
                  <strong>{assets.length}</strong>
                  <span>Aset disebut</span>
                </div>
              </div>
              <ul className="ranji-member-list">
                {members.map((member) => (
                  <li key={member.id}>
                    <div className="ranji-member-heading">
                      <span>{member.name}</span>
                      <span>{member.relation}</span>
                    </div>
                    <p className="ranji-member-meta">
                      Jenis kelamin: {member.gender || 'Belum diketahui'}
                    </p>
                    {member.detail && member.detail !== 'Detail belum disebut' && (
                      <p className="ranji-member-meta">{member.detail}</p>
                    )}
                    {member.evidence && (
                      <p className="ranji-member-evidence">
                        <strong>Bukti:</strong> {member.evidence}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
              {!members.length && hasLiveResults && (
                <p className="ranji-empty-result">AI tidak menemukan anggota keluarga dari cerita ini.</p>
              )}
              {summary && (
                <div className="ranji-result-block">
                  <h3>Ringkasan cerita</h3>
                  <p>{summary}</p>
                </div>
              )}
              {relationships.length > 0 && (
                <div className="ranji-result-block">
                  <h3>Hubungan keluarga</h3>
                  <ul className="ranji-result-list">
                    {relationships.map((relationship, index) => (
                      <li key={`${relationship.person_1}-${relationship.person_2}-${index}`}>
                        <div className="ranji-relationship-line">
                          <strong>{relationship.person_1}</strong>
                          <span>{relationship.relationship}</span>
                          <strong>{relationship.person_2}</strong>
                        </div>
                        {relationship.evidence && (
                          <p className="ranji-member-evidence">
                            <strong>Bukti:</strong> {relationship.evidence}
                          </p>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {uncertainPoints.length > 0 && (
                <div className="ranji-result-block">
                  <h3>Hal yang belum pasti</h3>
                  <ul className="ranji-result-list">
                    {uncertainPoints.map((point, index) => (
                      <li key={`${point}-${index}`}>{point}</li>
                    ))}
                  </ul>
                </div>
              )}
              {hasLiveResults && (
                <div className="ranji-result-block">
                  <h3>Pertanyaan klarifikasi</h3>
                  {clarificationQuestions.length > 0 ? (
                    <ul className="ranji-result-list ranji-question-list">
                      {clarificationQuestions.map((item, index) => (
                        <li key={`${item.question}-${index}`}>
                          <strong>{item.question}</strong>
                          {item.reason && <p><strong>Alasan:</strong> {item.reason}</p>}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p>Tidak ada pertanyaan klarifikasi.</p>
                  )}
                </div>
              )}
              {!hasAttemptedExtraction && (
                <p className="ranji-lineage">Hasil keluarga akan tampil setelah cerita diproses.</p>
              )}
              {hasAttemptedExtraction && !hasLiveResults && !loading && (
                <p className="ranji-empty-result">Hasil AI belum tersedia. Periksa notifikasi, lalu kirim ulang cerita jika diperlukan.</p>
              )}
              {hasLiveResults && draftStatus === 'menunggu_review' && (
                <div className="ranji-review-actions">
                  <p>
                    {storyMatchesDraft
                      ? 'Draft ini belum tersimpan ke database. Lengkapi data yang diperlukan lalu simpan langsung tanpa pemetaan manual.'
                      : 'Cerita telah diubah sejak hasil ini dibuat. Jalankan Susun Ranji kembali untuk menyimpan hasil terbaru.'}
                  </p>
                  <div>
                    <button
                      className="ranji-action-button ranji-primary-button"
                      disabled={actionLoading || loading || !storyMatchesDraft}
                      onClick={approveDraftDirectly}
                      type="button"
                    >
                      {actionLoading
                        ? <LoaderCircle aria-hidden="true" className="ranji-spinner" size={14} />
                        : <Check aria-hidden="true" size={14} />}
                      Simpan &amp; setujui
                    </button>
                    <button
                      className="ranji-action-button ranji-outline-button"
                      disabled={actionLoading || loading}
                      onClick={() => updateDraftStatus('reject')}
                      type="button"
                    >
                      Tolak hasil
                    </button>
                  </div>
                </div>
              )}
              {hasLiveResults && draftStatus && draftStatus !== 'menunggu_review' && (
                <p className="ranji-lineage">Status draft: {draftStatus}</p>
              )}
            </article>
          </div>

          <div className="ranji-right-stack">
            <section className="ranji-panel ranji-tree-panel">
              <div className="ranji-tree-heading">
                <span className="ranji-tree-icon"><GitBranch aria-hidden="true" size={13} /></span>
                <div>
                  <h2>Pohon Ranji</h2>
                  <p>{showingDraftTree
                    ? `${displayedTreeCount} anggota dari hasil cerita AI${draftStatus === 'disetujui' ? ' (tersimpan)' : ' (draf)'}`
                    : ranjiTree === null
                      ? 'Data pohon keluarga dari backend'
                      : `${displayedTreeCount} anggota di pohon · ${allPersons.length} total di database`}</p>
                </div>
                <span className="ranji-matrilineal">Matrilineal</span>
              </div>

              <div aria-busy={!showingDraftTree && treeLoading} aria-label={showingDraftTree ? 'Pohon Ranji dari hasil cerita AI' : 'Pohon Ranji dari backend'} className="ranji-tree-canvas">
                <div className="ranji-tree-toolbar">
                  <span>{showingDraftTree ? 'Hasil cerita AI' : 'Data pohon Ranji dari backend'}</span>
                  <div className="ranji-tree-tools">
                    {hasDraftPreview && (
                      <div aria-label="Pilih sumber pohon Ranji" className="ranji-tree-tools">
                        <button
                          aria-pressed={showingDraftTree}
                          className={`ranji-tree-reload${showingDraftTree ? ' is-active' : ''}`}
                          onClick={() => setTreeViewMode('draft')}
                          type="button"
                        >
                          Hasil cerita AI
                        </button>
                        <button
                          aria-pressed={!showingDraftTree}
                          className={`ranji-tree-reload${!showingDraftTree ? ' is-active' : ''}`}
                          onClick={() => setTreeViewMode('database')}
                          type="button"
                        >
                          Database
                        </button>
                      </div>
                    )}
                    {!showingDraftTree && (
                      <button
                        aria-label="Muat ulang pohon Ranji"
                        className="ranji-tree-reload"
                        disabled={treeLoading}
                        onClick={() => refreshRanjiTree(true)}
                        type="button"
                      >
                        <RefreshCw aria-hidden="true" className={treeLoading ? 'ranji-spinner' : ''} size={13} />
                        Muat ulang
                      </button>
                    )}
                    <div aria-label="Kontrol perbesaran pohon" className="ranji-zoom-controls">
                      <button aria-label="Perkecil pohon" disabled={zoom <= 70} onClick={() => setZoom((value) => Math.max(70, value - 15))} type="button">
                        <Minus aria-hidden="true" size={9} />
                      </button>
                      <span>{zoom}%</span>
                      <button aria-label="Perbesar pohon" disabled={zoom >= 130} onClick={() => setZoom((value) => Math.min(130, value + 15))} type="button">
                        <Plus aria-hidden="true" size={9} />
                      </button>
                    </div>
                  </div>
                </div>
                {!showingDraftTree && treeError && (
                  <p aria-live="assertive" className="ranji-tree-error">
                    <AlertCircle aria-hidden="true" size={15} />
                    <span>Gagal memuat pohon Ranji dari backend: {treeError}</span>
                  </p>
                )}
                <div className="ranji-tree-stage">
                  {showingDraftTree
                    ? (
                      <div className="ranji-tree-fit">
                        <div className="ranji-tree-diagram" style={{ transform: `scale(${zoom / 100})` }}>
                          <RanjiTreeBranch members={draftPreviewTree} onSelect={handleDraftNodeSelect} />
                        </div>
                      </div>
                    )
                    : treeLoading && ranjiTree === null
                      ? <p className="ranji-tree-state"><LoaderCircle aria-hidden="true" className="ranji-spinner" size={16} /> Memuat data pohon Ranji...</p>
                      : ranjiTree === null
                        ? <p className="ranji-tree-state">Data pohon belum tersedia. Muat ulang untuk mencoba kembali.</p>
                        : ranjiTree.length
                          ? (
                            <div className="ranji-tree-fit">
                              <div className="ranji-tree-diagram" style={{ transform: `scale(${zoom / 100})` }}>
                                <RanjiTreeBranch members={ranjiTree} onSelect={setDialog} />
                              </div>
                            </div>
                          )
                          : <p className="ranji-tree-state">Belum ada anggota pada pohon Ranji tersimpan.</p>}
                </div>
              </div>
              <p className="ranji-tree-hint">
                {showingDraftTree
                  ? 'Pohon Ranji dibangun langsung dari hasil ekstraksi AI untuk cerita terbaru.'
                  : displayedTreeCount
                    ? 'Klik anggota untuk meninjau detail pohon keluarga.'
                    : 'Pohon belum memiliki anggota untuk ditampilkan.'}
              </p>

              <div className="ranji-tree-edit-actions">
                <button className="ranji-action-button ranji-outline-button" onClick={() => setDialog({})} type="button">
                  <Plus aria-hidden="true" size={9} /> Tambah Anggota
                </button>
                <button className="ranji-action-button ranji-outline-button" disabled={!ranjiTree?.length} onClick={() => setDialog(ranjiTree?.[0])} type="button">
                  Edit Ranji
                </button>
              </div>
              {personsNotInTree.length > 0 && (
                <div className="ranji-result-block">
                  <h3>Anggota lain di database ({personsNotInTree.length})</h3>
                  <p className="ranji-tree-hint">Tidak tampil di akar matrilineal karena belum terhubung ke ibu perempuan.</p>
                  <ul className="ranji-result-list">
                    {personsNotInTree.map((person) => (
                      <li className="ranji-db-extra-row" key={person.id}>
                        <div>
                          <strong>{person.nama}</strong>
                          <span className="ranji-member-meta"> · {person.jenis_kelamin}{person.hubungan ? ` · ${person.hubungan}` : ''} · ID {person.id}</span>
                        </div>
                        <button
                          className="ranji-tree-reload"
                          onClick={() => setDialog({
                            id: `DB-${person.id}`,
                            dbId: person.id,
                            name: person.nama,
                            gender: person.jenis_kelamin,
                            birthDate: person.tanggal_lahir || '',
                            motherId: person.ibu_id ?? null,
                            fatherId: person.ayah_id ?? null,
                            relation: person.hubungan || '',
                          })}
                          type="button"
                        >
                          Edit
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {savedRelationships.length > 0 && (
                <div className="ranji-result-block">
                  <h3>Relasi keluarga tersimpan ({savedRelationships.length})</h3>
                  <ul className="ranji-result-list">
                    {savedRelationships.map((rel) => (
                      <li className="ranji-saved-rel-row" key={rel.id}>
                        <div>
                          <div className="ranji-relationship-line">
                            <strong>{personNameById[rel.person_1_id] || `ID ${rel.person_1_id}`}</strong>
                            <span>{rel.jenis_hubungan}</span>
                            <strong>{personNameById[rel.person_2_id] || `ID ${rel.person_2_id}`}</strong>
                          </div>
                          {rel.evidence && (
                            <p className="ranji-member-evidence"><strong>Bukti:</strong> {rel.evidence}</p>
                          )}
                        </div>
                        <div className="ranji-saved-rel-actions">
                          <select
                            aria-label={`Status verifikasi relasi ${rel.id}`}
                            className="ranji-map-select"
                            disabled={relationshipSavingId === rel.id}
                            onChange={(event) => updateRelationshipStatus(rel.id, event.target.value)}
                            value={rel.status_verifikasi}
                          >
                            <option value="belum diverifikasi">Belum diverifikasi</option>
                            <option value="terverifikasi">Terverifikasi</option>
                            <option value="ditolak">Ditolak</option>
                          </select>
                          <button
                            aria-label={`Hapus relasi ${rel.id}`}
                            className="ranji-pending-draft-delete"
                            disabled={relationshipSavingId === rel.id}
                            onClick={() => deleteRelationship(rel.id)}
                            type="button"
                          >
                            <Trash2 aria-hidden="true" size={13} />
                          </button>
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>

            <section className="ranji-panel ranji-assets-panel">
              <p className="ranji-eyebrow">03 / Lanjut ke Harato</p>
              <h2>Aset yang Terdeteksi dari Cerita</h2>
              <div className="ranji-asset-list">
                {assets.map((asset) => (
                  <div className="ranji-asset-row" key={asset.id}>
                    <span className="ranji-asset-heading">
                      <span className="ranji-asset-name">{asset.name}</span>
                      <span className="ranji-asset-type">{asset.type || 'Jenis aset belum diisi'}</span>
                    </span>
                    {asset.owner && (
                      <span className="ranji-asset-detail">
                        <strong>Pemilik:</strong> {asset.owner}
                      </span>
                    )}
                    {asset.evidence && (
                      <span className="ranji-asset-detail">
                        <strong>Bukti:</strong> {asset.evidence}
                      </span>
                    )}
                    {draftStatus === 'menunggu_review' && hasLiveResults && (
                      <div className="ranji-asset-edit-grid">
                        <label className="ranji-mapping-field">
                          <span>Jenis aset (wajib sebelum setujui)</span>
                          <input
                            className="field-control"
                            disabled={actionLoading}
                            onChange={(event) => updateAssetField(asset.index, 'type', event.target.value)}
                            placeholder="Contoh: Sawah, Tanah, Rumah Gadang"
                            value={asset.type}
                          />
                        </label>
                        <label className="ranji-mapping-field">
                          <span>Lokasi (opsional)</span>
                          <input
                            className="field-control"
                            disabled={actionLoading}
                            onChange={(event) => updateAssetField(asset.index, 'location', event.target.value)}
                            placeholder="Contoh: Nagari..."
                            value={asset.location}
                          />
                        </label>
                      </div>
                    )}
                  </div>
                ))}
              </div>
              {!assets.length && hasLiveResults && (
                <p className="ranji-empty-result">Tidak ada aset yang disebutkan dalam hasil ekstraksi.</p>
              )}
              {!hasAttemptedExtraction && (
                <p className="ranji-assets-hint">Hasil aset akan tampil setelah cerita diproses.</p>
              )}
              <p className="ranji-assets-hint">Asal, klasifikasi, dan relasi perlu ditinjau bersama keluarga.</p>
              <Link className="ranji-action-button ranji-primary-button ranji-assets-link" to="/harato">
                Cek Harato <ArrowRight aria-hidden="true" size={10} />
              </Link>
            </section>
          </div>
        </div>

        {notice && (
          <p aria-live={noticeType === 'error' ? 'assertive' : 'polite'} className={`ranji-notice${noticeType === 'error' ? ' ranji-notice-error' : ''}`}>
            {noticeType === 'error' && <AlertCircle aria-hidden="true" size={16} />}
            {notice}
          </p>
        )}
        <aside className="ranji-adat-note">
          <h2>Adat Salingka Nagari</h2>
          <p>Hubungan yang ditandai “Mohon dicek” perlu dikonfirmasi kepada keluarga atau ninik mamak.</p>
        </aside>
      </div>

      {dialog && (
        <MemberDialog
          allPersons={allPersons}
          member={dialog.dbId ? dialog : null}
          onClose={() => setDialog(null)}
          onDelete={deleteMember}
          onSave={saveMember}
        />
      )}
    </main>
    </TranslatedUi>
  )
}

export default RanjiPage
