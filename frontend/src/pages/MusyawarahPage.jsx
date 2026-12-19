import { useState } from 'react'
import { ArrowRight, Check, ChevronDown, FileText, MessageCircle, Users, X } from 'lucide-react'
import { Link } from 'react-router-dom'

const roles = [
  {
    name: 'Mamak',
    person: 'Idris Dt. Rajo Nan Sati',
    message: 'Sebelum membicarakan gadai, pastikan dulu asal-usul sawah ini dan siapa saja anggota kaum yang perlu didengar.',
  },
  {
    name: 'Bundo Kanduang',
    person: 'Nuraini',
    message: 'Sepengetahuan saya, sawah ini turun dari Nenek Siti Rahmah. Riwayatnya perlu kita cocokkan dengan cerita keluarga.',
  },
  {
    name: 'Kemenakan',
    person: 'Nisa',
    message: 'Kalau begitu, saya usul kita menghubungi anggota kaum yang belum hadir sebelum membahas langkah berikutnya.',
  },
]

const scenarios = [
  {
    id: 'M-01',
    title: 'Kaum berencana menggadai sawah',
    asset: 'Sawah Kaum di Banda Gadang',
    assetId: 'A-01',
    source: 'Siti Rahmah · P-01',
  },
  {
    id: 'M-02',
    title: 'Pengelolaan rumah gadang',
    asset: 'Rumah Gadang Kaum',
    assetId: 'A-02',
    source: 'Nuraini · P-02',
  },
]

function MeetingAvatar({ role }) {
  const roleClass = role.name.toLowerCase().replace(/\s+/g, '-')

  return (
    <span aria-hidden="true" className={`meeting-avatar meeting-avatar-${roleClass}`}>
      <svg fill="none" viewBox="0 0 36 36" xmlns="http://www.w3.org/2000/svg">
        <circle cx="18" cy="18" fill="currentColor" r="18" />
        <path d="M3 36c1.1-7.5 6-11.2 15-11.2S31.9 28.5 33 36H3Z" fill="#6F5541" />
        {role.name === 'Mamak' ? (
          <path d="M9 14c.2-7.3 3.2-11 9-11s8.8 3.7 9 11c-2.7-2.4-5.6-3.5-9-3.5S11.7 11.6 9 14Z" fill="#45332D" />
        ) : (
          <path d="M7 17C6 8.3 10.1 3 18 3s12 5.3 11 14l-2.2 10.2-8.8-4.1-8.8 4.1L7 17Z" fill={role.name === 'Bundo Kanduang' ? '#9D4451' : '#557765'} />
        )}
        <ellipse cx="18" cy="17" fill="#D99D76" rx="7.5" ry="9.2" />
        <path d="M13.2 16.3h.1m9.4 0h.1" stroke="#382A25" strokeLinecap="round" strokeWidth="1.3" />
        <path d="M15.5 21c1.5 1.1 3.5 1.1 5 0" stroke="#8E5145" strokeLinecap="round" strokeWidth="1.1" />
        {role.name === 'Mamak' && <path d="M14 20c1.1-1 2.4-1.1 4-.5 1.6-.6 2.9-.5 4 .5-1.1 1-2.4 1.3-4 1.3s-2.9-.3-4-1.3Z" fill="#45332D" />}
      </svg>
    </span>
  )
}

function MusyawarahPage() {
  const [scenario, setScenario] = useState(scenarios[0])
  const [currentRole, setCurrentRole] = useState(roles[2])
  const [opinion, setOpinion] = useState('')
  const [messages, setMessages] = useState([])
  const [activeDialog, setActiveDialog] = useState('')
  const [notice, setNotice] = useState('')
  const scenarioRoles = scenario.id === 'M-02'
    ? roles.map((role) => ({
      ...role,
      message: role.message.replace(/sawah/gi, 'rumah gadang').replace(/gadai/gi, 'pengelolaan'),
    }))
    : roles
  const opinionSubject = scenario.id === 'M-01' ? 'sawah' : 'rumah gadang'
  const suggestedOpinions = [
    `Bagaimana jika kita mencatat riwayat ${opinionSubject} dulu?`,
    'Mari dengarkan anggota kaum yang belum hadir.',
  ]
  const scenarioPoints = scenario.id === 'M-01'
    ? [
      'Dengarkan dan minta persetujuan anggota kaum.',
      'Cocokkan asal-usul sawah dengan catatan Ranji.',
      'Konsultasikan ketentuan gadai dengan ninik mamak.',
    ]
    : [
      'Dengarkan pendapat anggota kaum yang terlibat.',
      'Cocokkan riwayat rumah gadang dengan catatan Ranji.',
      'Musyawarahkan pengelolaan bersama ninik mamak.',
    ]

  function submitOpinion(event) {
    event.preventDefault()
    if (!opinion.trim()) {
      setNotice('Tulis atau pilih contoh pendapat sebelum mengirim.')
      return
    }
    setMessages((current) => [...current, {
      id: `${Date.now()}-${current.length}`,
      role: currentRole,
      text: opinion.trim(),
    }])
    setOpinion('')
    setNotice('Pendapat ditambahkan ke simulasi lokal ini. Tidak ada sesi musyawarah yang dikirim.')
  }

  return (
    <main className="meeting-page">
      <div className="meeting-container">
        <header className="meeting-intro">
          <div className="meeting-eyebrow-row">
            <p className="meeting-eyebrow">04 / Simulasi adat</p>
            <span>Sesi {scenario.id}</span>
          </div>
          <h1>Ruang Musyawarah</h1>
          <p>Latih cara menyampaikan pendapat dan rangkum hal yang perlu dibawa ke musyawarah kaum.</p>
        </header>

        <section className="meeting-scenario-card">
          <span className="meeting-scenario-icon"><Users aria-hidden="true" size={14} /></span>
          <div className="meeting-scenario-copy">
            <p className="meeting-eyebrow">Skenario aktif</p>
            <h2>{scenario.title}</h2>
            <p>{scenario.asset} · {scenario.assetId}</p>
          </div>
          <button className="meeting-outline-button meeting-change-scenario" onClick={() => setActiveDialog('scenario')} type="button">
            <span>Ganti skenario</span> <ChevronDown aria-hidden="true" size={9} />
          </button>
        </section>

        <div className="meeting-layout">
          <section className="meeting-panel meeting-discussion">
            <div className="meeting-discussion-heading">
              <div>
                <h2>Diskusi kaum</h2>
                <p>3 peran dari Ranji Chaniago</p>
              </div>
              <span className="meeting-simulation-badge">Simulasi AI</span>
            </div>

            <div className="meeting-conversation">
              {scenarioRoles.map((role) => (
                <article className={`meeting-message meeting-message-${role.name.toLowerCase().replace(/\s+/g, '-')}`} key={role.name}>
                  <MeetingAvatar role={role} />
                  <div className="meeting-message-body">
                    <p className="meeting-speaker"><strong>{role.name}</strong><span>{role.person}</span></p>
                    <p className="meeting-bubble">{role.message}</p>
                  </div>
                </article>
              ))}
              {messages.map((message) => (
                <article className={`meeting-message meeting-message-${message.role.name.toLowerCase().replace(/\s+/g, '-')}`} key={message.id}>
                  <MeetingAvatar role={message.role} />
                  <div className="meeting-message-body">
                    <p className="meeting-speaker"><strong>{message.role.name} · Anda</strong><span>{message.role.person}</span></p>
                    <p className="meeting-bubble">{message.text}</p>
                  </div>
                </article>
              ))}
            </div>

            <form className="meeting-opinion-form" onSubmit={submitOpinion}>
              <label className="meeting-role-field">
                <span>Peran Anda</span>
                <span className="meeting-role-select">
                  <select onChange={(event) => {
                    setCurrentRole(roles.find((role) => role.name === event.target.value) ?? roles[2])
                  }} value={currentRole.name}>
                    {roles.map((role) => <option key={role.name} value={role.name}>{role.name} · {role.person}</option>)}
                  </select>
                  <ChevronDown aria-hidden="true" size={9} />
                </span>
              </label>
              <div className="meeting-opinion-field">
                <textarea
                  aria-label="Pendapat"
                  onChange={(event) => {
                    setOpinion(event.target.value)
                    setNotice('')
                  }}
                  placeholder={suggestedOpinions[0]}
                  value={opinion}
                />
                <details className="meeting-suggestions">
                  <summary>Ketuk untuk memilih contoh pendapat</summary>
                  <div>
                    {suggestedOpinions.map((suggestion) => (
                      <button key={suggestion} onClick={(event) => {
                        setOpinion(suggestion)
                        setNotice('')
                        event.currentTarget.closest('details').open = false
                      }} type="button">
                        {suggestion}
                      </button>
                    ))}
                  </div>
                </details>
              </div>
              <div className="meeting-submit-row">
                {notice && <p aria-live="polite">{notice}</p>}
                <button className="meeting-submit-button" type="submit">
                  <ArrowRight aria-hidden="true" size={10} /> Kirim pendapat
                </button>
              </div>
            </form>
          </section>

          <aside className="meeting-sidebar">
            <section className="meeting-panel meeting-points">
              <div className="meeting-sidebar-heading">
                <span className="meeting-sidebar-icon"><Check aria-hidden="true" size={11} /></span>
                <div>
                  <h2>Poin penting</h2>
                  <p>Dicatat dari diskusi sesi ini</p>
                </div>
              </div>
              <ol>
                {scenarioPoints.map((point, index) => (
                  <li key={point}>
                    <span>0{index + 1}</span>
                    <p>{point}</p>
                  </li>
                ))}
              </ol>
              <button className="meeting-summary-button" onClick={() => setActiveDialog('summary')} type="button">
                <FileText aria-hidden="true" size={9} /> Ringkas Hasil
              </button>
            </section>

            <section className="meeting-panel meeting-harato-card">
              <p className="meeting-eyebrow">Terhubung ke Harato</p>
              <h2>{scenario.asset}</h2>
              <p>{scenario.assetId} · Asal dari {scenario.source}</p>
              <Link to="/harato">
                <ArrowRight aria-hidden="true" size={9} /> Lihat aset di Harato Saya
              </Link>
            </section>
          </aside>
        </div>

        <aside className="meeting-adat-note">
          <strong><MessageCircle aria-hidden="true" size={10} /> Adat Salingka Nagari</strong>
          <span>Simulasi AI adalah latihan, bukan pengganti musyawarah kaum atau keputusan adat yang sebenarnya.</span>
        </aside>
      </div>

      {activeDialog && (
        <div className="modal-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setActiveDialog('')
        }}>
          <section aria-labelledby="meeting-dialog-title" aria-modal="true" className="modal-panel" role="dialog">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="eyebrow">{activeDialog === 'scenario' ? 'Konteks sesi' : 'Dokumentasi kaum'}</p>
                <h2 className="mt-2 font-display text-2xl font-semibold text-ink" id="meeting-dialog-title">
                  {activeDialog === 'scenario' ? 'Pilih skenario' : 'Ringkasan musyawarah'}
                </h2>
              </div>
              <button aria-label="Tutup" className="rounded-full border border-stone-300 p-2 text-stone-600" onClick={() => setActiveDialog('')} type="button">
                <X size={17} />
              </button>
            </div>
            {activeDialog === 'scenario' ? (
              <>
                <p className="mt-2 text-xs leading-5 text-stone-600">Gunakan aset Harato Saya dan anggota Ranji Kaum Chaniago.</p>
                <div className="mt-4 space-y-2">
                  {scenarios.map((item) => (
                    <button className={`w-full border p-3 text-left ${scenario.id === item.id ? 'border-maroon bg-[#f9f3e9]' : 'border-[#e6d9c9] bg-white'}`} key={item.id} onClick={() => {
                      setScenario(item)
                      setMessages([])
                      setNotice('')
                      setActiveDialog('')
                    }} type="button">
                      <span className="text-[9px] font-semibold tracking-[.1em] text-stone-500">{item.id} · {item.assetId}</span>
                      <span className="mt-1 block text-sm font-medium text-ink">{item.title}</span>
                      <span className="mt-1 block text-[10px] text-stone-500">{item.asset}</span>
                    </button>
                  ))}
                </div>
              </>
            ) : (
              <>
                <p className="mt-2 text-xs text-stone-600">{scenario.asset} · {scenario.assetId}</p>
                <div className="mt-4 border border-[#e6d9c9] bg-[#f9f3e9] p-4">
                  <p className="eyebrow">Ringkasan diskusi</p>
                  <p className="mt-2 text-xs leading-6 text-stone-700">
                    Kaum membahas {scenario.title.toLocaleLowerCase('id')}. Peserta mengusulkan untuk memeriksa riwayat
                    aset dan mendengarkan anggota kaum yang belum hadir sebelum menentukan langkah
                    selanjutnya. {messages.length ? `${messages.length} pendapat latihan tercatat.` : ''}
                  </p>
                </div>
                <p className="mt-3 text-[10px] leading-5 text-stone-500">Contoh ringkasan sesi, bukan keputusan adat.</p>
              </>
            )}
            <div className="mt-5 flex justify-end">
              <button className="button button-outline" onClick={() => setActiveDialog('')} type="button">
                {activeDialog === 'summary' && messages.length ? <Check aria-hidden="true" size={14} /> : <X aria-hidden="true" size={14} />}
                Tutup
              </button>
            </div>
          </section>
        </div>
      )}
    </main>
  )
}

export default MusyawarahPage
