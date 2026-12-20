import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, ArrowRight, Check, Download, GitBranch, LoaderCircle, Mic2, Minus, Plus, RefreshCw, Save, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { apiRequest } from '../services/apiClient'
import { TranslatedUi } from '../i18n/LanguageContext'

const sampleStory = 'Nenek saya Siti Rahmah, suku Chaniago. Ibu saya Nuraini. Mamak saya Idris Dt. Rajo Nan Sati. Saya Nisa, anak Nuraini. Nenek dahulu mengurus Sawah Kaum di Banda Gadang. Kami juga punya Rumah Gadang Kaum dan Tanah Pusaka di Lurah.'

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
  if (![keluarga, harta, relationships, clarificationQuestions].every(Array.isArray)) {
    throw new Error('Format hasil ekstraksi dari backend tidak valid.')
  }

  const summary = displayValue(result.summary).trim()
  if (
    !keluarga.length
    && !harta.length
    && !relationships.length
    && !clarificationQuestions.length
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
      name: asset.nama_aset,
      type: asset.jenis_aset || asset.kategori || '',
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

  return {
    members,
    assets,
    relationships: mappedRelationships,
    clarificationQuestions: mappedQuestions,
    summary,
  }
}

function mapRanjiTree(nodes) {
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

    const details = [
      node.jenis_kelamin && `Jenis kelamin: ${node.jenis_kelamin}`,
      node.tanggal_lahir && `Tanggal lahir: ${node.tanggal_lahir}`,
      node.ibu?.nama && `Ibu: ${node.ibu.nama}`,
      node.ayah?.nama && `Ayah: ${node.ayah.nama}`,
    ].filter(Boolean)

    return {
      id: `DB-${node.id}`,
      name: node.nama,
      relation: 'Anggota Ranji',
      detail: details.join(' · ') || 'Detail belum tersedia',
      children: children.map(mapNode),
    }
  }

  return nodes.map(mapNode)
}

function countRanjiMembers(nodes) {
  return nodes.reduce(
    (total, node) => total + 1 + countRanjiMembers(node.children),
    0,
  )
}

function updateRanjiMember(nodes, member) {
  return nodes.map((node) => {
    if (node.id === member.id) {
      return { ...node, ...member, children: node.children }
    }
    return { ...node, children: updateRanjiMember(node.children, member) }
  })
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

function MemberDialog({ member, onClose, onSave }) {
  const [name, setName] = useState(member?.name ?? '')
  const [relation, setRelation] = useState(member?.relation ?? '')
  const [detail, setDetail] = useState(member?.detail ?? 'Suku Chaniago')

  function submit(event) {
    event.preventDefault()
    if (!name.trim() || !relation.trim()) return
    onSave({ ...member, name: name.trim(), relation: relation.trim(), detail: detail.trim() })
  }

  return (
    <TranslatedUi>
    <div className="modal-backdrop" onMouseDown={(event) => {
      if (event.target === event.currentTarget) onClose()
    }}>
      <section aria-labelledby="member-dialog-title" aria-modal="true" className="modal-panel" role="dialog">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="eyebrow">{member ? `Edit anggota · ${member.id}` : 'Edit Ranji'}</p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-ink" id="member-dialog-title">
              {member ? 'Perbarui anggota' : 'Tambah anggota'}
            </h2>
          </div>
          <button aria-label="Tutup" className="rounded-full border border-stone-300 p-2 text-stone-600" onClick={onClose} type="button">
            <X size={17} />
          </button>
        </div>
        <form className="mt-5 space-y-4" onSubmit={submit}>
          <label>
            <span className="field-label">Nama lengkap</span>
            <input autoFocus className="field-control" onChange={(event) => setName(event.target.value)} placeholder="Masukkan nama" required value={name} />
          </label>
          <label>
            <span className="field-label">Hubungan keluarga</span>
            <input className="field-control" onChange={(event) => setRelation(event.target.value)} placeholder="Contoh: Ibu, Mamak" required value={relation} />
          </label>
          <label>
            <span className="field-label">Keterangan</span>
            <input className="field-control" onChange={(event) => setDetail(event.target.value)} value={detail} />
          </label>
          <div className="flex flex-wrap justify-end gap-2 pt-2">
            <button className="button button-outline" onClick={onClose} type="button">Batal</button>
            <button className="button button-primary" type="submit">Simpan anggota</button>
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
  const [summary, setSummary] = useState('')
  const [story, setStory] = useState('')
  const [extractedStory, setExtractedStory] = useState('')
  const [interviewee, setInterviewee] = useState('')
  const [dialog, setDialog] = useState(null)
  const [saved, setSaved] = useState(false)
  const [notice, setNotice] = useState('')
  const [noticeType, setNoticeType] = useState('success')
  const [draftId, setDraftId] = useState(null)
  const [draftStatus, setDraftStatus] = useState('')
  const [hasLiveResults, setHasLiveResults] = useState(false)
  const [hasAttemptedExtraction, setHasAttemptedExtraction] = useState(false)
  const [personMatches, setPersonMatches] = useState([])
  const [mappingDecisions, setMappingDecisions] = useState({})
  const [ranjiTree, setRanjiTree] = useState(null)
  const [treeHasLocalChanges, setTreeHasLocalChanges] = useState(false)
  const [treeLoading, setTreeLoading] = useState(true)
  const [treeError, setTreeError] = useState('')
  const [showMapping, setShowMapping] = useState(false)
  const [loading, setLoading] = useState(false)
  const [actionLoading, setActionLoading] = useState(false)
  const [mappingLoading, setMappingLoading] = useState(false)
  const [showVoiceHelp, setShowVoiceHelp] = useState(false)
  const [zoom, setZoom] = useState(100)
  const storyMatchesDraft = hasLiveResults && extractedStory === story.trim()

  const refreshRanjiTree = useCallback(async (showSuccessNotice = false) => {
    setTreeLoading(true)
    setTreeError('')
    try {
      const response = await apiRequest('/ranji/tree')
      if (response?.success !== true) {
        throw new Error(response?.message || 'Backend tidak mengonfirmasi keberhasilan pemuatan pohon Ranji.')
      }

      setRanjiTree(mapRanjiTree(response.data))
      setTreeHasLocalChanges(false)
      if (showSuccessNotice) {
        setNoticeType('success')
        setNotice('Pohon Ranji berhasil dimuat ulang dari backend.')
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
  }, [])

  useEffect(() => {
    refreshRanjiTree()
  }, [refreshRanjiTree])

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
    setPersonMatches([])
    setMappingDecisions({})
    setShowMapping(false)
    setMembers([])
    setAssets([])
    setRelationships([])
    setClarificationQuestions([])
    setSummary('')
    setSaved(false)

    try {
      const createdDraft = await apiRequest('/extraction-drafts/', {
        method: 'POST',
        body: JSON.stringify({ cerita: story.trim() }),
      })
      if (createdDraft?.id == null) {
        throw new Error('Backend tidak mengembalikan ID draft.')
      }

      setDraftId(createdDraft.id)
      await apiRequest(`/extraction-drafts/${createdDraft.id}/extract`, { method: 'POST' })
      const extractedDraft = await apiRequest(`/extraction-drafts/${createdDraft.id}`)
      const result = mapExtractionDraft(extractedDraft)

      setMembers(result.members)
      setAssets(result.assets)
      setRelationships(result.relationships)
      setClarificationQuestions(result.clarificationQuestions)
      setSummary(result.summary)
      setDraftStatus(extractedDraft.status || 'menunggu_review')
      setExtractedStory(story.trim())
      setHasLiveResults(true)
      setNoticeType('success')
      setNotice('Hasil ekstraksi berhasil diterima. Tinjau kembali setiap informasi sebelum menyetujui.')
    } catch (error) {
      setNoticeType('error')
      setNotice(error instanceof Error ? error.message : 'Terjadi kesalahan saat menghubungi backend.')
    } finally {
      setLoading(false)
    }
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
      if (action === 'approve') {
        await refreshRanjiTree()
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

  async function beginApproval() {
    if (!draftId || actionLoading || mappingLoading) return
    if (!storyMatchesDraft) {
      setNoticeType('error')
      setNotice('Cerita telah berubah setelah pemrosesan. Susun Ranji kembali sebelum menyetujui hasil ini.')
      return
    }
    const extractedMembers = members.filter((member) => member.sourceName)
    if (!extractedMembers.length) {
      await updateDraftStatus('approve')
      return
    }

    setMappingLoading(true)
    setNotice('')
    try {
      const response = await apiRequest(`/extraction-drafts/${draftId}/person-matches`)
      if (!Array.isArray(response?.hasil_pencocokan)) {
        throw new Error('Backend tidak mengembalikan daftar kandidat Person yang valid.')
      }

      setPersonMatches(response.hasil_pencocokan)
      setMappingDecisions(Object.fromEntries(
        extractedMembers.map((member) => [
          member.sourceName,
          { choice: '', gender: member.gender || '' },
        ]),
      ))
      setShowMapping(true)
    } catch (error) {
      setNoticeType('error')
      setNotice(error instanceof Error ? error.message : 'Kandidat Person gagal dimuat.')
    } finally {
      setMappingLoading(false)
    }
  }

  async function submitApproval() {
    if (!draftId || actionLoading) return
    if (!storyMatchesDraft) {
      setNoticeType('error')
      setNotice('Cerita telah berubah setelah pemrosesan. Susun Ranji kembali sebelum menyetujui hasil ini.')
      return
    }

    const personMatchesByName = new Map(
      personMatches.map((entry) => [entry.nama_ekstraksi, entry]),
    )
    const pemetaanPerson = {}

    for (const member of members.filter((item) => item.sourceName)) {
      const sourceName = member.sourceName
      const decision = mappingDecisions[sourceName]
      if (!decision?.choice) {
        setNoticeType('error')
        setNotice(`Pilih keputusan pemetaan untuk ${member.name}.`)
        return
      }

      if (decision.choice === 'buat_baru') {
        const gender = decision.gender || member.gender
        if (!gender) {
          setNoticeType('error')
          setNotice(`Pilih jenis kelamin ${member.name} sesuai informasi keluarga sebelum melanjutkan.`)
          return
        }
        pemetaanPerson[sourceName] = {
          aksi: 'buat_baru',
          person_id: null,
          jenis_kelamin: gender,
          hubungan: member.relationshipValue,
        }
        continue
      }

      const candidateId = Number(decision.choice.replace('existing:', ''))
      const candidate = personMatchesByName
        .get(sourceName)
        ?.kandidat
        ?.find((item) => item.id === candidateId)
      if (!Number.isInteger(candidateId) || !candidate) {
        setNoticeType('error')
        setNotice(`Kandidat Person untuk ${member.name} tidak valid. Muat ulang pemetaan dan coba lagi.`)
        return
      }

      pemetaanPerson[sourceName] = {
        aksi: 'gunakan_ada',
        person_id: candidateId,
        jenis_kelamin: candidate.jenis_kelamin || member.gender || null,
        hubungan: member.relationshipValue,
      }
    }

    setActionLoading(true)
    setNotice('')
    try {
      await apiRequest(`/extraction-drafts/${draftId}/person-mapping`, {
        method: 'PUT',
        body: JSON.stringify({ pemetaan_person: pemetaanPerson }),
      })
      const updatedDraft = await apiRequest(`/extraction-drafts/${draftId}/approve`, {
        method: 'POST',
      })
      setDraftStatus(updatedDraft.status || 'disetujui')
      setShowMapping(false)
      await refreshRanjiTree()
    } catch (error) {
      setNoticeType('error')
      setNotice(error instanceof Error ? error.message : 'Persetujuan draft gagal.')
    } finally {
      setActionLoading(false)
    }
  }

  function saveMember(member) {
    if (member.id) {
      setRanjiTree((current) => updateRanjiMember(current ?? [], member))
    } else {
      const newMember = {
        ...member,
        id: `LOCAL-${Date.now()}`,
        children: [],
      }
      setRanjiTree((current) => [...(current ?? []), newMember])
    }
    setTreeHasLocalChanges(true)
    setDialog(null)
    setSaved(false)
    setNoticeType('success')
    setNotice('Perubahan anggota hanya berlaku pada tampilan ini; data backend tidak diubah.')
  }

  function saveDraft() {
    setSaved(true)
    setNotice('Draf Ranji disimpan di tampilan ini. Periksa kembali relasi bersama keluarga sebelum digunakan.')
  }

  function printRanji() {
    window.print()
  }

  const displayedTreeCount = ranjiTree ? countRanjiMembers(ranjiTree) : 0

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
          <span className="ranji-session-tag">
            {draftId != null
              ? `Draft backend · #${draftId}`
              : treeLoading
                ? 'Memuat pohon Ranji'
                : treeError
                  ? 'Pohon Ranji belum tersedia'
                  : treeHasLocalChanges
                    ? 'Perubahan lokal belum tersimpan'
                  : ranjiTree !== null
                    ? 'Pohon tersambung ke backend'
                  : hasAttemptedExtraction
                    ? 'Menunggu hasil backend'
                    : 'Masukkan cerita untuk mulai'}
          </span>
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
                  setSaved(false)
                }} placeholder="Tuliskan cerita keluarga yang ingin disusun." value={story} />
              </label>
              <p className="ranji-hint">Sebutkan anggota keluarga dan hubungan yang diketahui.</p>
              <button className="ranji-voice-button" onClick={() => setShowVoiceHelp(true)} type="button">
                <Mic2 aria-hidden="true" size={10} /> Rekam suara
              </button>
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
                      ? 'Pilih apakah setiap anggota merupakan Person yang sudah ada atau perlu dicatat sebagai Person baru. Data yang belum lengkap akan dijelaskan oleh backend.'
                      : 'Cerita telah diubah sejak hasil ini dibuat. Jalankan Susun Ranji kembali untuk menyetujui hasil terbaru.'}
                  </p>
                  <div>
                    {!showMapping
                      ? (
                        <button
                          className="ranji-action-button ranji-primary-button"
                          disabled={actionLoading || loading || mappingLoading || !storyMatchesDraft}
                          onClick={beginApproval}
                          type="button"
                        >
                          {mappingLoading
                            ? <LoaderCircle aria-hidden="true" className="ranji-spinner" size={14} />
                            : <Check aria-hidden="true" size={14} />}
                          Pemetaan &amp; setujui
                        </button>
                      )
                      : (
                        <button
                          className="ranji-action-button ranji-outline-button"
                          disabled={actionLoading}
                          onClick={() => setShowMapping(false)}
                          type="button"
                        >
                          Batal pemetaan
                        </button>
                      )}
                    <button
                      className="ranji-action-button ranji-outline-button"
                      disabled={actionLoading || loading || mappingLoading}
                      onClick={() => updateDraftStatus('reject')}
                      type="button"
                    >
                      Tolak hasil
                    </button>
                  </div>
                </div>
              )}
              {showMapping && draftStatus === 'menunggu_review' && storyMatchesDraft && (
                <div className="ranji-mapping-panel">
                  <h3>Pemetaan anggota untuk persetujuan</h3>
                  <p>Pilih Person yang sudah ada atau tandai sebagai Person baru. Jenis kelamin tidak akan ditebak.</p>
                  {members.filter((item) => item.sourceName).map((member) => {
                    const sourceName = member.sourceName
                    const match = personMatches.find((entry) => entry.nama_ekstraksi === sourceName)
                    const decision = mappingDecisions[sourceName] || {}
                    return (
                      <div className="ranji-mapping-row" key={sourceName}>
                        <strong>{member.name}</strong>
                        <label className="ranji-mapping-field">
                          <span>Keputusan pemetaan</span>
                          <select
                            aria-label={`Keputusan pemetaan untuk ${member.name}`}
                            className="ranji-map-select"
                            onChange={(event) => setMappingDecisions((current) => ({
                              ...current,
                              [sourceName]: { ...current[sourceName], choice: event.target.value },
                            }))}
                            value={decision.choice || ''}
                          >
                            <option value="">Pilih keputusan</option>
                            <option value="buat_baru">Catat sebagai Person baru</option>
                            {(match?.kandidat || []).map((candidate) => (
                              <option key={candidate.id} value={`existing:${candidate.id}`}>
                                Gunakan {candidate.nama} · {candidate.jenis_kelamin} · ID {candidate.id}
                              </option>
                            ))}
                          </select>
                        </label>
                        {decision.choice === 'buat_baru' && (
                          member.gender
                            ? <p className="ranji-mapping-gender">Jenis kelamin dari hasil ekstraksi: {member.gender}</p>
                            : (
                              <label className="ranji-mapping-field">
                                <span>Jenis kelamin perlu dikonfirmasi</span>
                                <select
                                  aria-label={`Jenis kelamin ${member.name}`}
                                  className="ranji-map-select"
                                  onChange={(event) => setMappingDecisions((current) => ({
                                    ...current,
                                    [sourceName]: { ...current[sourceName], gender: event.target.value },
                                  }))}
                                  value={decision.gender || ''}
                                >
                                  <option value="">Pilih berdasarkan konfirmasi keluarga</option>
                                  <option value="Perempuan">Perempuan</option>
                                  <option value="Laki-laki">Laki-laki</option>
                                </select>
                              </label>
                            )
                        )}
                      </div>
                    )
                  })}
                  <button
                    className="ranji-action-button ranji-primary-button"
                    disabled={actionLoading}
                    onClick={submitApproval}
                    type="button"
                  >
                    {actionLoading
                      ? <LoaderCircle aria-hidden="true" className="ranji-spinner" size={14} />
                      : <Check aria-hidden="true" size={14} />}
                    Simpan pemetaan &amp; setujui
                  </button>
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
                  <p>{ranjiTree === null
                    ? 'Data pohon keluarga dari backend'
                    : `${displayedTreeCount} anggota · ${treeHasLocalChanges ? 'perubahan lokal belum tersimpan' : 'tersimpan di backend'}`}</p>
                </div>
                <span className="ranji-matrilineal">Matrilineal</span>
              </div>

              <div aria-busy={treeLoading} aria-label="Pohon Ranji dari backend" className="ranji-tree-canvas">
                <div className="ranji-tree-toolbar">
                  <span>Data pohon Ranji dari backend</span>
                  <div className="ranji-tree-tools">
                    <button
                      aria-label="Muat ulang pohon Ranji"
                      className="ranji-tree-reload"
                      disabled={treeLoading}
                      onClick={() => {
                        if (
                          !treeHasLocalChanges
                          || window.confirm('Muat ulang data backend dan buang perubahan anggota lokal yang belum tersimpan?')
                        ) refreshRanjiTree(true)
                      }}
                      type="button"
                    >
                      <RefreshCw aria-hidden="true" className={treeLoading ? 'ranji-spinner' : ''} size={13} />
                      Muat ulang
                    </button>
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
                {treeError && (
                  <p aria-live="assertive" className="ranji-tree-error">
                    <AlertCircle aria-hidden="true" size={15} />
                    <span>Gagal memuat pohon Ranji dari backend: {treeError}</span>
                  </p>
                )}
                <div className="ranji-tree-stage">
                  {treeLoading && ranjiTree === null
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
                {displayedTreeCount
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
              <div className="ranji-tree-save-actions">
                <button className="ranji-action-button ranji-primary-button" onClick={saveDraft} type="button">
                  <Save aria-hidden="true" size={9} /> {saved ? 'Draf Lokal Tersimpan' : 'Simpan Ranji'}
                </button>
                <button className="ranji-action-button ranji-outline-button" onClick={printRanji} type="button">
                  <Download aria-hidden="true" size={9} /> Ekspor Ranji
                </button>
              </div>
            </section>

            <section className="ranji-panel ranji-assets-panel">
              <p className="ranji-eyebrow">03 / Lanjut ke Harato</p>
              <h2>Aset yang Terdeteksi dari Cerita</h2>
              <div className="ranji-asset-list">
                {assets.map((asset) => (
                  <Link aria-label={`Lihat ${asset.name} di Harato Saya`} className="ranji-asset-row" key={asset.id} to="/harato">
                    <span className="ranji-asset-heading">
                      <span className="ranji-asset-name">{asset.name}</span>
                      <span className="ranji-asset-type">{asset.type || 'Jenis aset belum disebut'}</span>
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
                  </Link>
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
            {saved && <strong>Ranji tersimpan · </strong>}
            {notice}
          </p>
        )}
        <aside className="ranji-adat-note">
          <h2>Adat Salingka Nagari</h2>
          <p>Hubungan yang ditandai “Mohon dicek” perlu dikonfirmasi kepada keluarga atau ninik mamak.</p>
        </aside>
      </div>

      {showVoiceHelp && (
        <div className="modal-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setShowVoiceHelp(false)
        }}>
          <section aria-labelledby="voice-dialog-title" aria-modal="true" className="modal-panel" role="dialog">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="eyebrow">Ranji / Input suara</p>
                <h2 className="mt-2 font-display text-2xl font-semibold text-ink" id="voice-dialog-title">Rekam cerita keluarga</h2>
              </div>
              <button aria-label="Tutup" className="rounded-full border border-stone-300 p-2 text-stone-600" onClick={() => setShowVoiceHelp(false)} type="button">
                <X size={17} />
              </button>
            </div>
            <p className="mt-3 text-xs leading-6 text-stone-600">
              Ceritakan nama anggota kaum, hubungan keluarga, dan harta yang disebutkan.
              Perekaman dan transkripsi belum tersambung pada versi ini.
            </p>
            <div className="mt-4 flex flex-wrap justify-end gap-2">
              <button className="button button-outline" onClick={() => setShowVoiceHelp(false)} type="button">Tutup</button>
              <button className="button button-primary" onClick={() => {
                setStory(sampleStory)
                setShowVoiceHelp(false)
                setNotice('Contoh transkrip dimasukkan ke cerita. Silakan tinjau dan edit sebelum digunakan.')
              }} type="button">Gunakan contoh transkrip</button>
            </div>
          </section>
        </div>
      )}
      {dialog && <MemberDialog member={dialog.id ? dialog : null} onClose={() => setDialog(null)} onSave={saveMember} />}
    </main>
    </TranslatedUi>
  )
}

export default RanjiPage
