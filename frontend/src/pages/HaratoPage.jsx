import { useState } from 'react'
import { ArrowRight, BookOpenText, Check, ChevronDown, House, Map, Sparkles, Waves, X } from 'lucide-react'
import { Link } from 'react-router-dom'

const assets = [
  {
    id: 'A-01',
    type: 'Sawah',
    name: 'Sawah Kaum di Banda Gadang',
    origin: 'Siti Rahmah · P-01',
    classification: 'Pusako Tinggi',
    classificationTone: 'high',
    confidence: 'Tinggi',
    confidenceTone: 'high',
    prompts: [
      ['Dari siapa aset berasal', 'Siti Rahmah · P-01'],
      ['Turun dari garis keluarga siapa', 'Garis ibu · Chaniago'],
      ['Apakah dibeli atau diwariskan', 'Diwariskan'],
      ['Sudah berapa generasi dikuasai', '3 generasi'],
    ],
    note: 'Menurut cerita keluarga, sawah ini dikelola bersama oleh kaum.',
    explanation: 'Cerita keluarga menyebut sawah diwariskan melalui garis ibu selama tiga generasi dan dikelola bersama oleh kaum. Ini indikasi untuk ditinjau, bukan penetapan status adat.',
    conditions: [
      ['Maik tabuju di ateh rumah', 'Biaya penyelenggaraan pemakaman anggota kaum.', 'Tidak'],
      ['Rumah gadang katirisan', 'Perbaikan rumah gadang yang rusak atau bocor.', 'Ya'],
      ['Gadih gadang indak balaki', 'Biaya pernikahan perempuan dewasa dalam kaum.', 'Tidak'],
      ['Mananggakan gala pusako', 'Biaya pengangkatan gelar pusaka kaum.', 'Tidak'],
    ],
    reference: '[1]',
  },
  {
    id: 'A-02',
    type: 'Bangunan',
    name: 'Rumah Gadang Kaum',
    origin: 'Nuraini · P-02',
    classification: 'Perlu Tanya Mamak',
    classificationTone: 'ask',
    confidence: 'Rendah',
    confidenceTone: 'low',
    prompts: [
      ['Dari siapa aset berasal', 'Nuraini · P-02'],
      ['Turun dari garis keluarga siapa', 'Belum tercatat'],
      ['Apakah dibeli atau diwariskan', 'Belum diketahui'],
      ['Sudah berapa generasi dikuasai', 'Belum diketahui'],
    ],
    note: 'Narasumber menyebut rumah gadang sebagai milik kaum. Garis keluarga, cara perolehan, dan jumlah generasi belum tercatat.',
    explanation: 'Informasi yang tersedia belum cukup untuk mengelompokkan aset. Tanyakan riwayat rumah kepada anggota kaum dan ninik mamak, lalu catat keterangan yang terkonfirmasi.',
    conditions: [],
    reference: '[2]',
  },
  {
    id: 'A-03',
    type: 'Tanah',
    name: 'Tanah Pusaka di Lurah',
    origin: 'Idris Dt. Rajo Nan Sati · P-03',
    classification: 'Pusako Rendah',
    classificationTone: 'low',
    confidence: 'Sedang',
    confidenceTone: 'medium',
    prompts: [
      ['Dari siapa aset berasal', 'Idris Dt. Rajo Nan Sati · P-03'],
      ['Turun dari garis keluarga siapa', 'Belum terkonfirmasi'],
      ['Apakah dibeli atau diwariskan', 'Disebut sebagai hasil pencarian'],
      ['Sudah berapa generasi dikuasai', 'Belum tercatat'],
    ],
    note: 'Catatan awal menyebut pembelian dengan penghasilan keluarga. Asal-usul dan pewarisan perlu ditelusuri lagi.',
    explanation: 'Data awal mengarah pada harta hasil pencarian, tetapi keterangan ini belum diverifikasi. Catat sumber cerita dan periksa riwayatnya bersama keluarga.',
    conditions: [],
    reference: '[2]',
  },
]

const references = [
  { id: '[1]', title: 'Pusako tinggi dan gadai', source: 'Khairuddin dkk. · El-Usrah: Jurnal Hukum Keluarga · hlm. 564' },
  { id: '[2]', title: 'Asal-usul pusako randah', source: "Halimatussa'diyah dkk. · HTS Teologiese Studies · 80(1), 2024" },
]

function ConfidenceTag({ asset }) {
  return (
    <span className={`harato-confidence harato-confidence-${asset.confidenceTone}`}>AI: {asset.confidence}</span>
  )
}

const assetIcons = {
  Sawah: Waves,
  Bangunan: House,
  Tanah: Map,
}

function HaratoPage() {
  const [selectedId, setSelectedId] = useState('A-01')
  const [conditionAnswers, setConditionAnswers] = useState(() => Object.fromEntries(
    assets.map((asset) => [asset.id, asset.conditions.map(([, , answer]) => answer)]),
  ))
  const [showReferences, setShowReferences] = useState(false)
  const [showAssistant, setShowAssistant] = useState(false)
  const [assistantQuestion, setAssistantQuestion] = useState('')
  const [assistantAnswer, setAssistantAnswer] = useState('')
  const [notice, setNotice] = useState('')
  const selected = assets.find((asset) => asset.id === selectedId) ?? assets[0]
  const selectedConditionAnswers = conditionAnswers[selected.id] ?? []
  const fulfilledConditions = selectedConditionAnswers.filter((answer) => answer === 'Ya').length
  const assistantSuggestions = selected.id === 'A-01'
    ? ['Apakah kondisi atap bocor cukup untuk menggadai sawah?', 'Berapa nilai gadainya?']
    : [`Apa yang perlu ditanyakan tentang ${selected.name.toLocaleLowerCase('id')}?`, 'Siapa yang perlu dilibatkan?']

  function askAssistant(event) {
    event.preventDefault()
    if (!assistantQuestion.trim()) return
    setAssistantAnswer(/nilai|harga/i.test(assistantQuestion) ? 'insufficient' : 'example')
  }

  return (
    <main className="harato-page">
      <div className="harato-container">
        <header className="harato-intro">
          <p className="harato-eyebrow">02 / Asal-usul aset</p>
          <h1>Harato Saya</h1>
          <p>Telusuri asal-usul harta kaum sebelum menentukan langkah selanjutnya.</p>
        </header>

        <div className="harato-kaum-banner">
          <span>Kaum Chaniago · Nagari Koto Gadang</span>
          <Link className="harato-ranji-link" to="/ranji">
            Lihat Ranji <ArrowRight aria-hidden="true" size={9} />
          </Link>
        </div>

        <div className="harato-layout">
          <aside aria-label="Daftar aset" className="harato-assets">
            <div className="harato-assets-heading">
              <h2>Aset dari Ranji</h2>
              <span>{assets.length} ASET</span>
            </div>
            <div className="harato-assets-list">
              {assets.map((asset) => {
                const active = selectedId === asset.id
                const AssetIcon = assetIcons[asset.type]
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
                      <span className="harato-asset-id">{asset.id} · {asset.type}</span>
                      <span className="harato-asset-name">{asset.name}</span>
                      <span className="harato-asset-origin">Asal: {asset.origin}</span>
                      <span className="harato-asset-tags">
                        <span className={`harato-classification-tag harato-classification-${asset.classificationTone}`}>{asset.classification}</span>
                        <ConfidenceTag asset={asset} />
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
              <div className="harato-detail-heading">
                <div>
                  <p className="harato-eyebrow">{selected.id} / {selected.type}</p>
                  <h2>{selected.name}</h2>
                </div>
                <span className="harato-draft-tag">Draf · Belum terverifikasi</span>
              </div>

              <div className="harato-supporting">
                <h3>Pertanyaan pendukung</h3>
                <div className="harato-prompts">
                  {selected.prompts.map(([question, answer]) => (
                    <div className="harato-prompt" key={question}>
                      <span>{question}</span>
                      <span className="harato-prompt-value">
                        {answer}
                        <ChevronDown aria-hidden="true" size={9} />
                      </span>
                    </div>
                  ))}
                </div>
                <div className="harato-additional">
                  <span>Informasi tambahan</span>
                  <p>{selected.note}</p>
                </div>
                <button className="harato-update-button" onClick={() => {
                  setNotice('Perbarui klasifikasi belum mengirim data ke AI. Tinjau catatan ini bersama keluarga.')
                }} type="button">
                  <Sparkles aria-hidden="true" size={9} /> Perbarui klasifikasi
                </button>
                {notice && <p aria-live="polite" className="harato-notice">{notice}</p>}
              </div>
            </section>

            <section className="harato-classification-panel">
              <p className="harato-classification-eyebrow"><Sparkles aria-hidden="true" size={9} /> Indikasi klasifikasi AI · Simulasi</p>
              <h2>{selected.classification}</h2>
              <span className="harato-confidence-callout">Keyakinan AI {selected.confidence}</span>
              <p>{selected.explanation} {selected.reference}</p>
              <button className="harato-source-button" onClick={() => setShowReferences(true)} type="button">
                <BookOpenText aria-hidden="true" size={9} /> {selected.reference} Baca kutipan asli <ArrowRight aria-hidden="true" size={8} />
              </button>
            </section>

            <section className="harato-panel harato-conditions-panel">
              <div className="harato-conditions-heading">
                <div>
                  <p className="harato-eyebrow">Khusus indikasi pusako tinggi</p>
                  <h2>Cek Syarat Gadai</h2>
                </div>
                {selected.conditions.length > 0 && (
                  <span className="harato-condition-count">Terpenuhi: {fulfilledConditions} dari {selected.conditions.length}</span>
                )}
              </div>
              <p className="harato-conditions-description">
                Cek alasan ini sebagai bahan musyawarah, bukan daftar syarat yang semuanya harus dipenuhi. {selected.reference}
              </p>
              {selected.conditions.length > 0 ? (
                <ul className="harato-condition-list">
                  {selected.conditions.map(([condition, explanation], index) => {
                    const answer = selectedConditionAnswers[index] ?? 'Tidak'
                    return (
                    <li key={condition}>
                      <button
                        aria-pressed={answer === 'Ya'}
                        className="harato-condition-toggle"
                        onClick={() => setConditionAnswers((current) => ({
                          ...current,
                          [selected.id]: current[selected.id].map((currentAnswer, answerIndex) => (
                            answerIndex === index ? (currentAnswer === 'Ya' ? 'Tidak' : 'Ya') : currentAnswer
                          )),
                        }))}
                        type="button"
                      >
                        <span className={`harato-condition-check${answer === 'Ya' ? ' harato-condition-yes' : ''}`}>
                          {answer === 'Ya' ? <Check aria-hidden="true" size={9} /> : '–'}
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
              ) : (
                <p className="harato-condition-empty">Belum ada keterangan untuk meninjau konteks ini. Diskusikan bersama keluarga dan ninik mamak.</p>
              )}
              <div className="harato-adat-note">
                <strong>Adat Salingka Nagari</strong>
                <span>Ketuk tiap kondisi untuk mencatat Ya atau Tidak. Perubahan hanya berlaku di sesi ini; musyawarahkan alasannya dengan kaum dan konfirmasikan kepada ninik mamak/KAN. Ini bukan persetujuan gadai.</span>
              </div>
            </section>

            <div className="harato-actions">
              <Link className="harato-discuss-button" to="/musyawarah">
                <ArrowRight aria-hidden="true" size={10} /> Bahas di Ruang Musyawarah
              </Link>
              <button className="harato-ask-button" onClick={() => setShowAssistant(true)} type="button">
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
            <p className="eyebrow">Rujukan / {selected.reference}</p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-ink" id="reference-dialog-title">Rujukan klasifikasi</h2>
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
      {showAssistant && (
        <div className="modal-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setShowAssistant(false)
        }}>
          <section aria-labelledby="asset-assistant-title" aria-modal="true" className="modal-panel" role="dialog">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="eyebrow">Asisten adat / Konteks {selected.id}</p>
                <h2 className="mt-2 font-display text-2xl font-semibold text-ink" id="asset-assistant-title">Tanya AI tentang aset ini</h2>
                <p className="mt-1 text-[10px] text-stone-500">{selected.name} · Kaum Chaniago</p>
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
                    : selected.explanation}
                </p>
                <p className="mt-2 text-[10px] text-stone-500">
                  {assistantAnswer === 'insufficient' ? 'Tidak ada angka atau saran transaksi yang dapat disimpulkan.' : `Rujukan terkait: ${selected.reference}`}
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
  )
}

export default HaratoPage
