import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, FileText, LoaderCircle, MessageCircle, Plus, RefreshCw, Save, Trash2, Users, X } from 'lucide-react'
import { apiRequest } from '../services/apiClient'
import { TranslatedUi } from '../i18n/LanguageContext'

const meetingStatuses = [
  { value: 'draft', label: 'Draf' },
  { value: 'berlangsung', label: 'Berlangsung' },
  { value: 'selesai', label: 'Selesai' },
]

const emptyMeetingForm = {
  judul: '',
  deskripsi: '',
  status: 'draft',
  hasil: '',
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

  return {
    id: meeting.id,
    judul: meeting.judul,
    deskripsi: meeting.deskripsi ?? '',
    status: meeting.status,
    hasil: meeting.hasil ?? '',
  }
}

function getStatusLabel(status) {
  return meetingStatuses.find((item) => item.value === status)?.label ?? status
}

function MusyawarahPage() {
  const [meetings, setMeetings] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [selectedMeeting, setSelectedMeeting] = useState(null)
  const [meetingForm, setMeetingForm] = useState(emptyMeetingForm)
  const [createForm, setCreateForm] = useState({ judul: '', deskripsi: '' })
  const [listLoading, setListLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [creating, setCreating] = useState(false)
  const [listError, setListError] = useState('')
  const [detailError, setDetailError] = useState('')
  const [notice, setNotice] = useState('')
  const [noticeType, setNoticeType] = useState('success')
  const [detailReloadToken, setDetailReloadToken] = useState(0)
  const [isCreateOpen, setIsCreateOpen] = useState(false)

  const refreshMeetings = useCallback(async ({ preferredId = null, showNotice = false } = {}) => {
    setListLoading(true)
    setListError('')

    try {
      const response = await apiRequest('/musyawarah/')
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
        setNotice('Daftar musyawarah berhasil dimuat ulang dari backend.')
        setNoticeType('success')
      }
      return true
    } catch (error) {
      setListError(error instanceof Error ? error.message : 'Daftar musyawarah gagal dimuat.')
      return false
    } finally {
      setListLoading(false)
    }
  }, [])

  useEffect(() => {
    refreshMeetings()
  }, [refreshMeetings])

  useEffect(() => {
    if (selectedId == null) {
      setSelectedMeeting(null)
      setMeetingForm(emptyMeetingForm)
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
        setSelectedMeeting(detail)
        setMeetingForm({
          judul: detail.judul,
          deskripsi: detail.deskripsi,
          status: detail.status,
          hasil: detail.hasil,
        })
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
  }, [selectedId, detailReloadToken])

  function showError(message) {
    setNotice(message)
    setNoticeType('error')
  }

  async function createMeeting(event) {
    event.preventDefault()
    if (!createForm.judul.trim()) {
      showError('Judul musyawarah wajib diisi.')
      return
    }

    setCreating(true)
    setNotice('')

    try {
      const createdMeeting = mapMeeting(await apiRequest('/musyawarah/', {
        method: 'POST',
        body: JSON.stringify({
          judul: createForm.judul.trim(),
          deskripsi: createForm.deskripsi.trim() || null,
        }),
      }))

      setMeetings((current) => [
        createdMeeting,
        ...current.filter((meeting) => meeting.id !== createdMeeting.id),
      ])
      setSelectedId(createdMeeting.id)
      setSelectedMeeting(createdMeeting)
      setMeetingForm({
        judul: createdMeeting.judul,
        deskripsi: createdMeeting.deskripsi,
        status: createdMeeting.status,
        hasil: createdMeeting.hasil,
      })
      setCreateForm({ judul: '', deskripsi: '' })
      setIsCreateOpen(false)
      setNotice('Musyawarah berhasil dibuat dan disimpan ke backend.')
      setNoticeType('success')
      await refreshMeetings({ preferredId: createdMeeting.id })
    } catch (error) {
      showError(error instanceof Error ? error.message : 'Musyawarah gagal dibuat.')
    } finally {
      setCreating(false)
    }
  }

  async function updateMeeting(event) {
    event.preventDefault()
    if (selectedId == null) return
    if (!meetingForm.judul.trim()) {
      showError('Judul musyawarah wajib diisi.')
      return
    }

    setSaving(true)
    setNotice('')
    try {
      const updatedMeeting = mapMeeting(await apiRequest(`/musyawarah/${selectedId}`, {
        method: 'PUT',
        body: JSON.stringify({
          judul: meetingForm.judul.trim(),
          deskripsi: meetingForm.deskripsi.trim() || null,
          status: meetingForm.status,
          hasil: meetingForm.hasil.trim() || null,
        }),
      }))

      setSelectedMeeting(updatedMeeting)
      setMeetings((current) => current.map((meeting) => (
        meeting.id === updatedMeeting.id ? updatedMeeting : meeting
      )))
      setMeetingForm({
        judul: updatedMeeting.judul,
        deskripsi: updatedMeeting.deskripsi,
        status: updatedMeeting.status,
        hasil: updatedMeeting.hasil,
      })
      setNotice('Perubahan musyawarah berhasil disimpan ke backend.')
      setNoticeType('success')
    } catch (error) {
      showError(error instanceof Error ? error.message : 'Perubahan musyawarah gagal disimpan.')
    } finally {
      setSaving(false)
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

  const activeMeeting = selectedMeeting?.id === selectedId
    ? selectedMeeting
    : meetings.find((meeting) => meeting.id === selectedId) ?? null

  return (
    <TranslatedUi>
    <main className="meeting-page">
      <div className="meeting-container">
        <header className="meeting-intro">
          <div className="meeting-eyebrow-row">
            <p className="meeting-eyebrow">04 / Musyawarah kaum</p>
            <span>{activeMeeting ? `Sesi #${activeMeeting.id}` : 'Belum ada sesi'}</span>
          </div>
          <h1>Ruang Musyawarah</h1>
          <p>Kelola sesi musyawarah kaum dan catat hasil pembahasannya.</p>
        </header>

        <section className="meeting-scenario-card">
          <span className="meeting-scenario-icon"><Users aria-hidden="true" size={14} /></span>
          <div className="meeting-scenario-copy">
            <p className="meeting-eyebrow">Sesi terpilih</p>
            <h2>{activeMeeting?.judul ?? 'Belum ada musyawarah'}</h2>
            <p>
              {activeMeeting
                ? `ID ${activeMeeting.id} · ${getStatusLabel(activeMeeting.status)}`
                : 'Buat sesi baru atau muat daftar dari backend.'}
            </p>
          </div>
          <div className="meeting-header-actions">
            <button
              className="meeting-outline-button"
              disabled={listLoading}
              onClick={() => refreshMeetings({ showNotice: true })}
              type="button"
            >
              <RefreshCw aria-hidden="true" className={listLoading ? 'meeting-spinner' : ''} size={13} />
              Muat ulang
            </button>
            <button className="meeting-submit-button" onClick={() => setIsCreateOpen(true)} type="button">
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
                <span>Daftar musyawarah gagal dimuat: {listError}</span>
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
                    <span>{meeting.deskripsi || 'Belum ada deskripsi.'}</span>
                  </span>
                  <span className={`meeting-status meeting-status-${meeting.status}`}>
                    {getStatusLabel(meeting.status)}
                  </span>
                </button>
              ))}
            </div>
          </section>

          <aside className="meeting-sidebar">
            <section aria-live="polite" className="meeting-panel meeting-detail-panel">
              <div className="meeting-sidebar-heading">
                <span className="meeting-sidebar-icon"><FileText aria-hidden="true" size={14} /></span>
                <div>
                  <h2>Detail musyawarah</h2>
                  <p>{activeMeeting ? `Sesi #${activeMeeting.id}` : 'Pilih sesi dari daftar'}</p>
                </div>
              </div>

              {detailLoading && (
                <p className="meeting-state">
                  <LoaderCircle aria-hidden="true" className="meeting-spinner" size={16} />
                  Memuat detail musyawarah...
                </p>
              )}
              {detailError && (
                <p aria-live="assertive" className="meeting-error">
                  <AlertCircle aria-hidden="true" size={15} />
                  <span>Detail musyawarah gagal dimuat: {detailError}</span>
                  <button onClick={() => setDetailReloadToken((current) => current + 1)} type="button">Coba lagi</button>
                </p>
              )}
              {!detailLoading && !detailError && !activeMeeting && (
                <p className="meeting-state">Detail sesi akan tampil setelah musyawarah dipilih.</p>
              )}
              {activeMeeting && !detailLoading && !detailError && (
                <form className="meeting-edit-form" onSubmit={updateMeeting}>
                  <label className="meeting-field">
                    <span>Judul</span>
                    <input
                      onChange={(event) => setMeetingForm((current) => ({ ...current, judul: event.target.value }))}
                      required
                      value={meetingForm.judul}
                    />
                  </label>
                  <label className="meeting-field">
                    <span>Deskripsi</span>
                    <textarea
                      onChange={(event) => setMeetingForm((current) => ({ ...current, deskripsi: event.target.value }))}
                      rows={3}
                      value={meetingForm.deskripsi}
                    />
                  </label>
                  <label className="meeting-field">
                    <span>Status</span>
                    <select
                      onChange={(event) => setMeetingForm((current) => ({ ...current, status: event.target.value }))}
                      value={meetingForm.status}
                    >
                      {meetingStatuses.map((status) => (
                        <option key={status.value} value={status.value}>{status.label}</option>
                      ))}
                    </select>
                  </label>
                  <label className="meeting-field">
                    <span>Hasil musyawarah</span>
                    <textarea
                      onChange={(event) => setMeetingForm((current) => ({ ...current, hasil: event.target.value }))}
                      placeholder={meetingForm.status === 'selesai' ? 'Wajib diisi untuk status selesai.' : 'Belum ada hasil.'}
                      required={meetingForm.status === 'selesai'}
                      rows={4}
                      value={meetingForm.hasil}
                    />
                    {meetingForm.status === 'selesai' && (
                      <small>Backend mewajibkan hasil ketika status musyawarah selesai.</small>
                    )}
                  </label>
                  <div className="meeting-form-actions">
                    <button className="meeting-submit-button" disabled={saving || deleting} type="submit">
                      {saving
                        ? <LoaderCircle aria-hidden="true" className="meeting-spinner" size={14} />
                        : <Save aria-hidden="true" size={14} />}
                      {saving ? 'Menyimpan...' : 'Simpan perubahan'}
                    </button>
                    <button
                      className="meeting-delete-button"
                      disabled={saving || deleting}
                      onClick={deleteMeeting}
                      type="button"
                    >
                      {deleting
                        ? <LoaderCircle aria-hidden="true" className="meeting-spinner" size={14} />
                        : <Trash2 aria-hidden="true" size={14} />}
                      {deleting ? 'Menghapus...' : 'Hapus'}
                    </button>
                  </div>
                </form>
              )}
            </section>

            <section className="meeting-panel meeting-capability-note">
              <p className="meeting-eyebrow">Tanggapan</p>
              <h2><MessageCircle aria-hidden="true" size={16} /> Komentar belum tersedia</h2>
              <p>Backend saat ini belum menyediakan endpoint komentar atau balasan. Hasil pembahasan dapat dicatat pada kolom hasil musyawarah.</p>
            </section>
          </aside>
        </div>

        <aside className="meeting-adat-note">
          <strong><MessageCircle aria-hidden="true" size={14} /> Adat Salingka Nagari</strong>
          <span>Catatan digital membantu dokumentasi, tetapi tidak menggantikan musyawarah kaum atau keputusan adat yang sebenarnya.</span>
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
                <p className="eyebrow">Sesi baru</p>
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
                <span>Judul</span>
                <input
                  autoFocus
                  onChange={(event) => setCreateForm((current) => ({ ...current, judul: event.target.value }))}
                  required
                  value={createForm.judul}
                />
              </label>
              <label className="meeting-field">
                <span>Deskripsi</span>
                <textarea
                  onChange={(event) => setCreateForm((current) => ({ ...current, deskripsi: event.target.value }))}
                  rows={4}
                  value={createForm.deskripsi}
                />
              </label>
              <p className="meeting-create-hint">Sesi baru dibuat dengan status draf.</p>
              <div className="meeting-form-actions">
                <button className="meeting-submit-button" disabled={creating} type="submit">
                  {creating
                    ? <LoaderCircle aria-hidden="true" className="meeting-spinner" size={14} />
                    : <Plus aria-hidden="true" size={14} />}
                  {creating ? 'Membuat...' : 'Buat sesi'}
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
