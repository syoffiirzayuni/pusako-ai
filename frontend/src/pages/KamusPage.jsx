import { useMemo, useState } from 'react'
import { ArrowRight, ArrowUpRight, Search, X } from 'lucide-react'

const terms = [
  {
    name: 'Ganggam Bauntuak',
    category: 'Pusaka',
    minang: 'Hak mamakai harato kaum nan alah dibagi untuak digarap.',
    indonesia: 'Hak mengusahakan bagian pusaka kaum tanpa memindahkan kepemilikannya.',
    example: '“Sawah ko diganggam bauntuak dek keluarga kami.”',
    source: 'A.A. Navis [3]',
    referenceIds: ['[3]'],
    explanation: 'Istilah ini merujuk pada hak mengusahakan bagian pusaka kaum. Penerapan dan batas haknya dapat berbeda menurut nagari.',
  },
  {
    name: 'Kemenakan',
    category: 'Kekerabatan',
    minang: 'Anak dari saudaro padusi dalam hubungan jo mamak.',
    indonesia: 'Anak dari saudara perempuan seseorang; dalam adat matrilineal, hubungan ini terkait dengan mamak.',
    example: '“Kemenakan datang menemui mamak di rumah gadang.”',
    source: 'A.A. Navis [3]',
    referenceIds: ['[3]'],
    explanation: 'Kemenakan adalah anak dari saudara perempuan seseorang. Hubungan dan peran dalam kaum perlu dipahami menurut konteks setempat.',
  },
  {
    name: 'Mamak',
    category: 'Kekerabatan',
    minang: 'Saudaro laki-laki dari mandeh.',
    indonesia: 'Saudara laki-laki ibu; dalam adat, perannya dapat berkaitan dengan tanggung jawab terhadap kemenakan dan kaum.',
    example: '“Mamak mengajak kemenakan membicarakan riwayat pusaka.”',
    source: 'A.A. Navis [3]',
    referenceIds: ['[3]'],
    explanation: 'Mamak adalah saudara laki-laki ibu. Peran dan tanggung jawab adatnya tidak selalu sama di setiap nagari.',
  },
  {
    name: 'Pagang Gadai',
    category: 'Pusaka',
    minang: 'Harato nan dipagang dek pihak lain salamo gadai.',
    indonesia: 'Penguasaan sementara atas harta berdasarkan kesepakatan gadai; riwayat dan ketentuan perlu ditanyakan kepada pemangku adat.',
    example: '“Riwayat pagang gadai itu dibicarakan dalam kaum.”',
    source: 'Khairuddin dkk. [1]',
    referenceIds: ['[1]'],
    explanation: 'Pagang gadai berkaitan dengan penguasaan sementara berdasarkan kesepakatan. Jangan gunakan ringkasan ini sebagai dasar keputusan atau transaksi.',
  },
  {
    name: 'Pusako Rendah',
    category: 'Pusaka',
    minang: 'Harato hasil pancarian nan asalnyo dapek ditelusuri.',
    indonesia: 'Harta perolehan yang asal-usul dan pewarisannya perlu ditelusuri dalam keluarga.',
    example: '“Asal pusako randah ko dicatat dari cerita keluarga.”',
    source: 'Halimatussa’diyah dkk. [2]',
    referenceIds: ['[2]'],
    explanation: 'Istilah ini digunakan untuk membahas harta hasil pencarian. Penetapan status dan pewarisan harus dilihat bersama bukti dan konteks nagari.',
  },
  {
    name: 'Pusako Tinggi',
    category: 'Pusaka',
    minang: 'Harato pusako kaum nan turun-tamurun dari garis mandeh.',
    indonesia: 'Harta pusaka kaum yang diwariskan antargenerasi melalui garis keturunan ibu.',
    example: '“Sawah kaum ko pusako tinggi nan dipaliharo basamo.”',
    source: 'Rujukan klasifikasi [1]',
    referenceIds: ['[1]'],
    explanation: 'Pusako tinggi merujuk pada pusaka kaum yang diwariskan melalui garis ibu. Contoh atau penetapan status perlu diperiksa menurut adat setempat.',
  },
  {
    name: 'Sako',
    category: 'Gelar adat',
    minang: 'Gala adat nan diwariskan dalam kaum.',
    indonesia: 'Warisan gelar adat, bukan benda atau tanah.',
    example: '“Sako diwariskan dalam kaum menurut adat nan berlaku.”',
    source: 'A.A. Navis [3]',
    referenceIds: ['[3]'],
    explanation: 'Sako adalah warisan gelar adat. Tata cara dan tanggung jawab yang menyertainya mengikuti ketentuan kaum dan nagari.',
  },
]

const references = [
  { id: '[1]', title: 'Pusako tinggi dan gadai', source: 'Khairuddin dkk. · El-Usrah: Jurnal Hukum Keluarga · hlm. 564' },
  { id: '[2]', title: 'Asal-usul pusako randah', source: "Halimatussa'diyah dkk. · HTS Teologiese Studies · 80(1), 2024" },
  { id: '[3]', title: 'Alam Terkembang Jadi Guru', source: 'A.A. Navis · Adat dan Kebudayaan Minangkabau · 1984' },
]

const categories = ['Semua', 'Pusaka', 'Kekerabatan', 'Gelar']

function KamusPage() {
  const [category, setCategory] = useState('Semua')
  const [query, setQuery] = useState('')
  const [selectedName, setSelectedName] = useState('Pusako Tinggi')
  const [dialog, setDialog] = useState('')

  const visibleTerms = useMemo(() => {
    const normalizedQuery = query.trim().toLocaleLowerCase('id')
    return terms.filter((term) => {
      const matchesCategory = category === 'Semua'
        || (category === 'Gelar' ? term.category === 'Gelar adat' : term.category === category)
      const matchesQuery = !normalizedQuery
        || `${term.name} ${term.category} ${term.minang} ${term.indonesia}`.toLocaleLowerCase('id').includes(normalizedQuery)
      return matchesCategory && matchesQuery
    })
  }, [category, query])
  const selected = terms.find((term) => term.name === selectedName) ?? terms[0]

  function setCategoryAndTerm(nextCategory) {
    setCategory(nextCategory)
    if (nextCategory === 'Pusaka') setSelectedName('Pusako Tinggi')
    if (nextCategory === 'Kekerabatan') setSelectedName('Kemenakan')
    if (nextCategory === 'Gelar') setSelectedName('Sako')
  }

  function updateQuery(nextQuery) {
    setQuery(nextQuery)
    const normalizedQuery = nextQuery.trim().toLocaleLowerCase('id')
    const matchingTerms = terms.filter((term) => {
      const matchesCategory = category === 'Semua'
        || (category === 'Gelar' ? term.category === 'Gelar adat' : term.category === category)
      const matchesQuery = !normalizedQuery
        || `${term.name} ${term.category} ${term.minang} ${term.indonesia}`.toLocaleLowerCase('id').includes(normalizedQuery)
      return matchesCategory && matchesQuery
    })
    if (matchingTerms.length && !matchingTerms.some((term) => term.name === selectedName)) {
      setSelectedName(matchingTerms[0].name)
    }
  }

  return (
    <main className="kamus-page">
      <div className="kamus-container">
        <header className="kamus-intro">
          <p className="kamus-eyebrow">04 / Rujukan adat</p>
          <h1>Kamus Adat</h1>
          <p>Kenali istilah Minangkabau dalam dua bahasa, dengan contoh dan rujukan yang bisa ditelusuri.</p>
        </header>

        <div className="kamus-layout">
          <section aria-label="Pencarian dan daftar istilah adat" className="kamus-list-panel">
            <label className="kamus-search">
              <span className="sr-only">Cari istilah adat</span>
              <Search aria-hidden="true" size={9} />
              <input onChange={(event) => updateQuery(event.target.value)} placeholder="Cari istilah adat..." value={query} />
            </label>
            <div aria-label="Filter kategori istilah" className="kamus-categories">
              {categories.map((item) => (
                <button aria-pressed={category === item} key={item} onClick={() => setCategoryAndTerm(item)} type="button">
                  {item}
                </button>
              ))}
            </div>
            <div aria-label="Daftar istilah" className="kamus-term-list">
              {visibleTerms.map((term) => (
                <button
                  aria-pressed={selected.name === term.name}
                  className={`kamus-term${selected.name === term.name ? ' kamus-term-active' : ''}`}
                  key={term.name}
                  onClick={() => setSelectedName(term.name)}
                  type="button"
                >
                  <span>
                    <span className="kamus-term-name">{term.name}</span>
                    <span className="kamus-term-category">{term.category}</span>
                  </span>
                  {selected.name === term.name
                    ? <span aria-hidden="true" className="kamus-term-current" />
                    : <ArrowRight aria-hidden="true" size={9} />}
                </button>
              ))}
              {!visibleTerms.length && (
                <p className="kamus-empty">Tidak ada istilah yang cocok. Coba kata atau kategori lain.</p>
              )}
            </div>
          </section>

          <article aria-live="polite" className="kamus-detail">
            <div className="kamus-detail-heading">
              <p>{selected.category} / {String(terms.indexOf(selected) + 1).padStart(2, '0')}</p>
              <h2>{selected.name}</h2>
            </div>
            <dl className="kamus-translations">
              <div>
                <dt>Bahasa Minang</dt>
                <dd>{selected.minang}</dd>
              </div>
              <div>
                <dt>Bahasa Indonesia</dt>
                <dd>{selected.indonesia}</dd>
              </div>
              <div className="kamus-example">
                <dt>Contoh penggunaan</dt>
                <dd>{selected.example}</dd>
              </div>
            </dl>
            <div className="kamus-references">
              <p>Referensi sumber</p>
              <button className="kamus-reference-button" onClick={() => setDialog('reference')} type="button">
                {selected.referenceIds[0]} Buka rujukan <ArrowUpRight aria-hidden="true" size={8} />
              </button>
            </div>
            <button className="kamus-ai-button" onClick={() => setDialog('ai')} type="button">
              Jelaskan dengan AI <ArrowRight aria-hidden="true" size={9} />
            </button>
          </article>
        </div>

        <aside className="kamus-adat-note">
          <strong>Adat Salingka Nagari</strong>
          <span>Makna dan praktik dapat berbeda menurut nagari. Gunakan rujukan sebagai titik awal, bukan keputusan adat.</span>
        </aside>
      </div>

      {dialog && (
        <div className="modal-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setDialog('')
        }}>
          <section aria-labelledby="dictionary-dialog-title" aria-modal="true" className="modal-panel" role="dialog">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="eyebrow">{dialog === 'ai' ? 'Demo / Kamus Adat' : 'Catatan sumber'}</p>
                <h2 className="mt-2 font-display text-2xl font-semibold text-ink" id="dictionary-dialog-title">
                  {dialog === 'ai' ? 'Tanya AI' : 'Rujukan adat'}
                </h2>
              </div>
              <button aria-label="Tutup" className="rounded-full border border-stone-300 p-2 text-stone-600" onClick={() => setDialog('')} type="button">
                <X size={17} />
              </button>
            </div>
            {dialog === 'ai' ? (
              <>
                <div className="mt-4 border border-[#e6d9c9] bg-[#f9f3e9] p-3">
                  <p className="eyebrow">Pertanyaan</p>
                  <p className="mt-1 text-xs text-stone-700">Apa arti {selected.name}?</p>
                </div>
                <div className="mt-3 border border-[#e6d9c9] p-3">
                  <p className="eyebrow">Jawaban contoh</p>
                  <p className="mt-1 text-xs leading-6 text-stone-700">{selected.explanation}</p>
                  <p className="mt-2 text-[10px] text-stone-500">Rujukan terkait: {selected.source}</p>
                </div>
                <p className="mt-3 text-[10px] leading-5 text-stone-500">
                  Ini jawaban contoh dari prototype; tidak ada permintaan AI yang dikirim.
                </p>
              </>
            ) : (
              <>
                <p className="mt-3 text-xs leading-6 text-stone-600">
                  Rujukan yang ditautkan pada entri <strong>{selected.name}</strong>:
                </p>
                <div className="mt-3 divide-y divide-[#e6d9c9]">
                  {references.filter((reference) => selected.referenceIds.includes(reference.id)).map((reference) => (
                    <article className="py-3" key={reference.id}>
                      <p className="text-[10px] font-semibold text-maroon">{reference.id} · {reference.title}</p>
                      <p className="mt-1 text-xs leading-5 text-stone-600">{reference.source}</p>
                      <p className="mt-1 text-[10px] leading-5 text-stone-500">Telusuri sumber lengkap bersama pemangku adat.</p>
                    </article>
                  ))}
                </div>
              </>
            )}
            <div className="mt-5 flex justify-end">
              <button className="button button-outline" onClick={() => setDialog('')} type="button">Tutup</button>
            </div>
          </section>
        </div>
      )}
    </main>
  )
}

export default KamusPage
