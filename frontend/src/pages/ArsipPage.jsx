import { useState } from 'react'
import { ArrowRight, BookOpenText, FileText, Printer, Trash2, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import BrandLogo from '../components/layout/BrandLogo'

const initialDocuments = [
  {
    id: 'ranji',
    type: 'Ranji',
    title: 'Ranji Kaum Chaniago',
    subtitle: '4 anggota · P-01–P-04',
    detail: 'Draf Ranji keluarga Kaum Chaniago, Nagari Koto Gadang. Hubungan belum terverifikasi.',
    route: '/ranji',
  },
  {
    id: 'A-01',
    type: 'Harato',
    title: 'Sawah Kaum di Banda Gadang',
    subtitle: 'A-01 · Indikasi Pusako Tinggi',
    detail: 'Asal dari Siti Rahmah · P-01. Klasifikasi adalah indikasi awal dari data demo.',
    route: '/harato',
  },
  {
    id: 'A-02',
    type: 'Harato',
    title: 'Rumah Gadang Kaum',
    subtitle: 'A-02 · Perlu tanya Mamak',
    detail: 'Catatan klasifikasi belum lengkap. Garis keluarga, cara perolehan, dan jumlah generasi perlu ditelusuri.',
    route: '/harato',
  },
  {
    id: 'A-03',
    type: 'Harato',
    title: 'Tanah Pusaka di Lurah',
    subtitle: 'A-03 · Lihat catatan klasifikasi',
    detail: 'Catatan awal menyebut pembelian dengan penghasilan keluarga. Informasi perlu dikonfirmasi.',
    route: '/harato',
  },
  {
    id: 'ref-A01',
    type: 'Referensi',
    title: 'Rujukan klasifikasi A-01',
    subtitle: 'Sumber adat · Terkait Sawah Kaum',
    detail: 'Rujukan pendukung untuk meninjau catatan klasifikasi Sawah Kaum di Banda Gadang.',
    route: '/harato',
  },
  {
    id: 'M-01',
    type: 'Musyawarah',
    title: 'Pembahasan gadai sawah',
    subtitle: 'M-01 · A-01 · Ringkasan simulasi',
    detail: 'Catatan latihan diskusi. Ini bukan keputusan adat atau hasil musyawarah kaum.',
    route: '/musyawarah',
  },
]

function ArchivePreview({ documents, removedSummary, compact = false }) {
  const sections = [
    { title: 'Ranji keluarga', items: documents.filter((document) => document.type === 'Ranji') },
    { title: 'Harta dan klasifikasi', items: documents.filter((document) => document.type === 'Harato') },
    ...(!removedSummary
      ? [{ title: 'Ringkasan musyawarah', items: documents.filter((document) => document.type === 'Musyawarah') }]
      : []),
    { title: 'Referensi dan catatan', items: documents.filter((document) => document.type === 'Referensi') },
  ]

  return (
    <article className={`archive-sheet${compact ? ' archive-sheet-compact' : ''}`}>
      <header className="archive-sheet-header">
        <p className="archive-sheet-brand">
          <BrandLogo className="archive-sheet-logo" />
          <span>ARSIP KAUM</span>
        </p>
        <h2>Kaum Chaniago</h2>
        <p>Nagari Koto Gadang · 18 Desember 2026</p>
      </header>
      <ol className="archive-sheet-outline">
        {sections.map((section, index) => (
          <li key={section.title}>
            <span className="archive-sheet-number">{String(index + 1).padStart(2, '0')}</span>
            <div>
              <p className="archive-sheet-section-title">{section.title}</p>
              {!compact && (
                <ul>
                  {section.items.length ? section.items.map((document) => (
                    <li key={document.id}>{document.title} <span>— {document.subtitle}</span></li>
                  )) : <li>Belum ada catatan pada sesi ini.</li>}
                </ul>
              )}
            </div>
          </li>
        ))}
      </ol>
      <footer className="archive-sheet-draft">DRAF · BUKAN KEPUTUSAN ADAT</footer>
    </article>
  )
}

function ArsipPage() {
  const [documents, setDocuments] = useState(initialDocuments)
  const [selectedId, setSelectedId] = useState('ranji')
  const [dialog, setDialog] = useState('')
  const [removedSummary, setRemovedSummary] = useState(false)
  const [notice, setNotice] = useState('')
  const selected = documents.find((document) => document.id === selectedId) ?? documents[0]

  function showDocument(documentId) {
    setSelectedId(documentId)
    setDialog('detail')
  }

  function removeSummary() {
    setDocuments((current) => current.filter((document) => document.id !== 'M-01'))
    setRemovedSummary(true)
    if (selectedId === 'M-01') setSelectedId('ranji')
    setDialog('')
    setNotice('Ringkasan M-01 dihapus dari arsip demo. Ranji dan catatan Harato tetap tersedia.')
  }

  return (
    <main className="archive-page">
      <div className="archive-container">
        <header className="archive-intro no-print">
          <p className="archive-eyebrow">05 / Dokumentasi sesi</p>
          <h1>Arsip Kaum</h1>
          <p className="archive-description">Satu arsip untuk ranji, catatan harato, rujukan, dan hasil musyawarah Kaum Chaniago.</p>
          <div className="archive-tags" aria-label="Informasi arsip">
            <span>Kaum Chaniago</span>
            <span>Koto Gadang</span>
            <span>Data demo</span>
          </div>
          <div className="archive-tags archive-status-tags" aria-label="Status arsip">
            <span>Ranji · Draf contoh</span>
            <span>Musyawarah · {removedSummary ? 'Ringkasan dihapus' : 'Belum diringkas'}</span>
          </div>
        </header>

        <div className="archive-grid">
          <section aria-label="Dokumen sesi" className="archive-documents no-print">
            <header className="archive-section-heading">
              <div>
                <h2>Dokumen sesi</h2>
                <p>18 Des 2026 · Contoh dokumentasi</p>
              </div>
              <span className="archive-count">{documents.length} catatan</span>
            </header>

            <div className="archive-document-list">
              {documents.map((document) => (
                <article className="archive-document" key={document.id}>
                  <div className="archive-document-copy">
                    <span className="archive-document-type">{document.type}</span>
                    <h3>{document.title}</h3>
                    <p>{document.subtitle}</p>
                  </div>
                  <button
                    aria-label={`Lihat detail: ${document.title}`}
                    className="archive-detail-button"
                    onClick={() => showDocument(document.id)}
                    type="button"
                  >
                    Lihat detail <ArrowRight aria-hidden="true" size={12} />
                  </button>
                </article>
              ))}
              {!documents.length && <p className="archive-empty">Belum ada dokumen pada sesi ini.</p>}
            </div>

            {documents.some((document) => document.id === 'M-01') && (
              <button className="archive-delete-button" onClick={() => setDialog('delete')} type="button">
                <Trash2 aria-hidden="true" size={12} /> Hapus ringkasan M-01
              </button>
            )}
            {notice && <p aria-live="polite" className="archive-notice">{notice}</p>}
          </section>

          <section aria-label="Pratinjau arsip" className="archive-preview-panel">
            <header className="archive-preview-heading">
              <div>
                <h2>Pratinjau paket PDF</h2>
                <p>A4 · Ringkasan satu sesi · Untuk ditinjau kaum</p>
              </div>
              <FileText aria-hidden="true" size={17} />
            </header>
            <ArchivePreview documents={documents} removedSummary={removedSummary} compact />
            <div className="archive-preview-actions no-print">
              <button className="archive-open-preview" onClick={() => setDialog('preview')} type="button">
                <BookOpenText aria-hidden="true" size={13} /> Buka pratinjau
              </button>
              <button className="archive-download-button" onClick={() => window.print()} type="button">
                <Printer aria-hidden="true" size={13} /> Unduh PDF
              </button>
            </div>
          </section>
        </div>

        <aside className="archive-disclaimer no-print">
          Arsip ini mendokumentasikan proses, bukan mengesahkan kepemilikan atau hasil musyawarah.
          <span>Data contoh tidak membutuhkan akun dan tersimpan hanya pada tampilan sesi ini.</span>
        </aside>
      </div>

      {dialog && (
        <div className="modal-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setDialog('')
        }}>
          <section aria-labelledby="archive-dialog-title" aria-modal="true" className="modal-panel" role="dialog">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="eyebrow">
                  {dialog === 'delete' ? 'Arsip Kaum / Konfirmasi' : dialog === 'detail' ? `${selected?.type ?? 'Dokumen'} / Detail` : 'Pratinjau A4 / Draf'}
                </p>
                <h2 className="mt-2 font-display text-2xl font-semibold text-ink" id="archive-dialog-title">
                  {dialog === 'delete' ? 'Hapus ringkasan?' : dialog === 'detail' ? selected?.title : 'Paket PDF'}
                </h2>
              </div>
              <button aria-label="Tutup" className="rounded-full border border-stone-300 p-2 text-stone-600" onClick={() => setDialog('')} type="button">
                <X size={17} />
              </button>
            </div>
            {dialog === 'delete' ? (
              <>
                <p className="mt-3 text-xs leading-6 text-stone-600">
                  Ringkasan M-01 akan dihapus dari arsip sesi demo. Ranji dan catatan Harato tetap tersedia.
                </p>
                <div className="mt-5 flex flex-wrap justify-end gap-2">
                  <button className="button button-outline" onClick={() => setDialog('')} type="button">Batal</button>
                  <button className="button button-primary" onClick={removeSummary} type="button">Ya, hapus</button>
                </div>
              </>
            ) : dialog === 'detail' ? (
              <>
                <p className="mt-3 text-xs leading-6 text-stone-600">{selected?.detail}</p>
                <div className="mt-5 flex flex-wrap justify-end gap-2">
                  <button className="button button-outline" onClick={() => setDialog('')} type="button">Tutup</button>
                  {selected?.route && (
                    <Link className="button button-primary" onClick={() => setDialog('')} to={selected.route}>
                      Lihat halaman <ArrowRight aria-hidden="true" size={13} />
                    </Link>
                  )}
                </div>
              </>
            ) : (
              <>
                <p className="mt-2 text-xs leading-5 text-stone-600">A4 · Ringkasan satu sesi · Untuk ditinjau kaum</p>
                <div className="mt-4 max-h-[58vh] overflow-auto bg-[#f9f3e9] p-3 sm:p-5">
                  <ArchivePreview documents={documents} removedSummary={removedSummary} />
                </div>
                <div className="mt-4 flex flex-wrap justify-end gap-2">
                  <button className="button button-outline" onClick={() => setDialog('')} type="button">Tutup</button>
                  <button className="button button-primary" onClick={() => window.print()} type="button">
                    <Printer aria-hidden="true" size={14} /> Unduh PDF
                  </button>
                </div>
              </>
            )}
          </section>
        </div>
      )}
    </main>
  )
}

export default ArsipPage
