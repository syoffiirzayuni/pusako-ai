import { useState } from 'react'
import { ArrowRight, Download, GitBranch, Mic2, Minus, Plus, Save, X } from 'lucide-react'
import { Link } from 'react-router-dom'

const initialMembers = [
  { id: 'P-01', name: 'Siti Rahmah', relation: 'Nenek', detail: 'Suku Chaniago' },
  { id: 'P-02', name: 'Nuraini', relation: 'Ibu', detail: 'Garis ibu' },
  { id: 'P-03', name: 'Idris Dt. Rajo Nan Sati', relation: 'Mamak', detail: 'Mohon dicek' },
  { id: 'P-04', name: 'Nisa', relation: 'Kemenakan', detail: 'Anak' },
]

const sampleStory = 'Nenek saya Siti Rahmah, suku Chaniago. Ibu saya Nuraini. Mamak saya Idris Dt. Rajo Nan Sati. Saya Nisa, anak Nuraini. Nenek dahulu mengurus Sawah Kaum di Banda Gadang. Kami juga punya Rumah Gadang Kaum dan Tanah Pusaka di Lurah.'

const sampleAssets = [
  { id: 'A-01', name: 'Sawah Kaum di Banda Gadang' },
  { id: 'A-02', name: 'Rumah Gadang Kaum' },
  { id: 'A-03', name: 'Tanah Pusaka di Lurah' },
]

function PersonCard({ className = '', member, onSelect }) {
  return (
    <button className={`ranji-person-card ${className}`} onClick={() => onSelect(member)} type="button">
      <span className="ranji-person-role">
        {member.relation} · {member.id}
      </span>
      <span className="ranji-person-name">{member.name}</span>
      {member.id === 'P-03'
        ? <span className="ranji-person-check">Mohon dicek</span>
        : <span className="ranji-person-detail">{member.detail}</span>}
    </button>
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
  )
}

function RanjiPage() {
  const [members, setMembers] = useState(initialMembers)
  const [story, setStory] = useState(sampleStory)
  const [interviewee, setInterviewee] = useState('Nuraini')
  const [dialog, setDialog] = useState(null)
  const [saved, setSaved] = useState(false)
  const [notice, setNotice] = useState('')
  const [showVoiceHelp, setShowVoiceHelp] = useState(false)
  const [zoom, setZoom] = useState(100)

  function saveMember(member) {
    setMembers((current) => {
      if (member.id) return current.map((item) => item.id === member.id ? member : item)
      const nextId = `P-${String(current.length + 1).padStart(2, '0')}`
      return [...current, { ...member, id: nextId }]
    })
    setDialog(null)
    setSaved(false)
  }

  function saveDraft() {
    setSaved(true)
    setNotice('Draf Ranji disimpan di tampilan ini. Periksa kembali relasi bersama keluarga sebelum digunakan.')
  }

  function printRanji() {
    window.print()
  }

  return (
    <main className="ranji-page">
      <div className="ranji-container">
        <header className="ranji-page-intro">
          <div>
            <p className="ranji-eyebrow">01 / Silsilah keluarga</p>
            <h1>Ranji kaum</h1>
            <p>Susun silsilah matrilineal dari cerita keluarga, lalu periksa kembali sebelum menyimpannya.</p>
            <div className="ranji-tags">
              <span>Kaum Chaniago</span>
              <span>Nagari Koto Gadang</span>
            </div>
          </div>
          <span className="ranji-session-tag">Data contoh · sesi ini</span>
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
                }} value={story} />
              </label>
              <p className="ranji-hint">Contoh cerita · dapat diedit</p>
              <button className="ranji-voice-button" onClick={() => setShowVoiceHelp(true)} type="button">
                <Mic2 aria-hidden="true" size={10} /> Rekam suara
              </button>
              <label className="ranji-field ranji-interviewee">
                <span>Nama narasumber (opsional)</span>
                <input onChange={(event) => setInterviewee(event.target.value)} value={interviewee} />
              </label>
              <button className="ranji-action-button ranji-primary-button ranji-submit-button" onClick={() => {
                setNotice('Cerita contoh siap ditinjau. Hasil di bawah adalah data demo, bukan hasil pemrosesan AI.')
              }} type="button">
                Susun Ranji <ArrowRight aria-hidden="true" size={10} />
              </button>
            </section>

            <article className="ranji-panel ranji-findings-panel">
              <div className="ranji-panel-title-row">
                <div>
                  <p className="ranji-eyebrow">02 / Tinjau hasil simulasi</p>
                  <h2>Temuan dari cerita</h2>
                </div>
                <span className="ranji-ai-badge">Data simulasi</span>
              </div>
              <p className="ranji-section-description">
                Periksa detail bersama keluarga. Hasil ini belum terverifikasi.
              </p>
              <div className="ranji-stats">
                <div>
                  <strong>{members.length}</strong>
                  <span>Anggota keluarga</span>
                </div>
                <div>
                  <strong>{sampleAssets.length}</strong>
                  <span>Aset disebut</span>
                </div>
              </div>
              <ul className="ranji-member-list">
                {members.map((member) => (
                  <li key={member.id}>
                    <span>{member.name}</span>
                    <span>{member.relation} · {member.id}</span>
                  </li>
                ))}
              </ul>
              <p className="ranji-lineage">Suku: Chaniago · Garis keturunan: ibu</p>
            </article>
          </div>

          <div className="ranji-right-stack">
            <section className="ranji-panel ranji-tree-panel">
              <div className="ranji-tree-heading">
                <span className="ranji-tree-icon"><GitBranch aria-hidden="true" size={13} /></span>
                <div>
                  <h2>Pohon Ranji</h2>
                  <p>3 generasi · garis ibu</p>
                </div>
                <span className="ranji-matrilineal">Matrilineal</span>
              </div>

              <div aria-label="Pohon ranji contoh" className="ranji-tree-canvas">
                <div className="ranji-tree-toolbar">
                  <span>Garis ibu · Kaum Chaniago</span>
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
                <div className="ranji-tree-stage">
                  <div className="ranji-tree-fit">
                    <div className="ranji-tree-diagram" style={{ transform: `scale(${zoom / 100})` }}>
                      <svg aria-hidden="true" className="ranji-tree-connectors" preserveAspectRatio="none" viewBox="0 0 400 190">
                        <path d="M200 45v22M132 67h136M132 67v19M268 67v19M132 111v25" />
                      </svg>
                      {members[0] && <PersonCard className="ranji-node-grandmother" member={members[0]} onSelect={setDialog} />}
                      {members[1] && <PersonCard className="ranji-node-mother" member={members[1]} onSelect={setDialog} />}
                      {members[2] && <PersonCard className="ranji-node-mamak" member={members[2]} onSelect={setDialog} />}
                      {members[3] && <PersonCard className="ranji-node-nisa" member={members[3]} onSelect={setDialog} />}
                    </div>
                  </div>
                </div>
              </div>
              <p className="ranji-tree-hint">Klik anggota untuk meninjau detail pohon keluarga.</p>

              {members.length > 4 && (
                <div className="ranji-extra-members">
                  {members.slice(4).map((member) => <PersonCard key={member.id} member={member} onSelect={setDialog} />)}
                </div>
              )}

              <div className="ranji-tree-edit-actions">
                <button className="ranji-action-button ranji-outline-button" onClick={() => setDialog({})} type="button">
                  <Plus aria-hidden="true" size={9} /> Tambah Anggota
                </button>
                <button className="ranji-action-button ranji-outline-button" onClick={() => setDialog(members[0])} type="button">
                  Edit Ranji
                </button>
              </div>
              <div className="ranji-tree-save-actions">
                <button className="ranji-action-button ranji-primary-button" onClick={saveDraft} type="button">
                  <Save aria-hidden="true" size={9} /> {saved ? 'Ranji Tersimpan' : 'Simpan Ranji'}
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
                {sampleAssets.map((asset) => (
                  <Link aria-label={`Lihat ${asset.name} di Harato Saya`} className="ranji-asset-row" key={asset.id} to="/harato">
                    <span>{asset.name}</span>
                    <span>{asset.id}</span>
                  </Link>
                ))}
              </div>
              <p className="ranji-assets-hint">Asal, klasifikasi, dan relasi perlu ditinjau bersama keluarga.</p>
              <Link className="ranji-action-button ranji-primary-button ranji-assets-link" to="/harato">
                Cek Harato <ArrowRight aria-hidden="true" size={10} />
              </Link>
            </section>
          </div>
        </div>

        {notice && (
          <p aria-live="polite" className="ranji-notice">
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
  )
}

export default RanjiPage
