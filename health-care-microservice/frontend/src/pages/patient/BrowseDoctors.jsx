import { useState, useEffect } from 'react';
import { FiSearch, FiX, FiClock, FiCalendar } from 'react-icons/fi';
import { toast } from 'react-toastify';
import { useAuth } from '../../context/AuthContext';
import { doctorApi, appointmentApi } from '../../services/api';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

function BrowseDoctors() {
  const { user } = useAuth();
  const [doctors, setDoctors] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [showBook, setShowBook] = useState(null);
  const [bookDate, setBookDate] = useState('');
  const [slots, setSlots] = useState([]);
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [selectedSlot, setSelectedSlot] = useState('');
  const [reason, setReason] = useState('');
  const [saving, setSaving] = useState(false);
  const [showDetail, setShowDetail] = useState(null);
  const [availability, setAvailability] = useState(null);

  useEffect(() => { loadDoctors(); }, []);

  async function loadDoctors() {
    try { setDoctors(await doctorApi.getAll()); } catch { toast.error('Failed to load doctors'); }
    finally { setLoading(false); }
  }

  async function loadSlots(doctorId, date) {
    setLoadingSlots(true);
    try {
      const data = await doctorApi.getAvailability(doctorId, date);
      setSlots(data.slots || []);
    } catch { setSlots([]); }
    finally { setLoadingSlots(false); }
  }

  function openBook(doctor) {
    setShowBook(doctor);
    setBookDate('');
    setSlots([]);
    setSelectedSlot('');
    setReason('');
  }

  async function viewAvailability(doctor) {
    setShowDetail(doctor);
    setAvailability(null);
    try { setAvailability(await doctorApi.getAvailability(doctor.id)); } catch { }
  }

  useEffect(() => {
    if (showBook && bookDate) loadSlots(showBook.id, bookDate);
  }, [bookDate]);

  async function handleBook(e) {
    e.preventDefault();
    if (!selectedSlot) return;
    setSaving(true);
    try {
      await appointmentApi.create({
        patient_id: user.id,
        doctor_id: showBook.id,
        appointment_time: selectedSlot,
        reason,
      });
      toast.success('Appointment booked successfully!');
      setShowBook(null);
    } catch (err) { toast.error(err.message); }
    finally { setSaving(false); }
  }

  const filtered = doctors.filter(d => {
    const t = search.toLowerCase();
    return d.full_name.toLowerCase().includes(t) || d.specialization.toLowerCase().includes(t);
  });

  if (loading) return <div className="loading-container"><div className="spinner"></div></div>;

  return (
    <div className="fade-in">
      <div className="page-header">
        <h1>Browse Doctors</h1>
        <p>Find a doctor and book an appointment</p>
      </div>

      <div className="filter-row" style={{ marginBottom: 20 }}>
        <div className="search-bar" style={{ flex: 1, maxWidth: 400 }}>
          <FiSearch className="search-icon" />
          <input placeholder="Search by name or specialization..." value={search} onChange={e => setSearch(e.target.value)} />
        </div>
      </div>

      <div className="doctor-cards-grid">
        {filtered.map(d => (
          <div key={d.id} className="doctor-card card">
            <div className="doctor-card-header">
              <div className="doctor-avatar">{d.full_name[0]}</div>
              <div>
                <h3>{d.full_name}</h3>
                <p className="doctor-spec">{d.specialization}</p>
              </div>
            </div>
            <div className="doctor-card-details">
              <div className="doctor-detail-row"><span>Experience:</span> <strong>{d.years_experience} years</strong></div>
              <div className="doctor-detail-row"><span>Phone:</span> <strong>{d.phone}</strong></div>
              <div className="doctor-detail-row"><span>Status:</span> <span className={`badge badge-${d.status}`}>{d.status.replace('_', ' ')}</span></div>
            </div>
            <div className="doctor-card-actions">
              <button className="btn btn-secondary btn-sm" onClick={() => viewAvailability(d)}><FiClock /> Availability</button>
              {d.status === 'available' && (
                <button className="btn btn-primary btn-sm" onClick={() => openBook(d)}><FiCalendar /> Book</button>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Availability modal */}
      {showDetail && (
        <div className="modal-overlay" onClick={() => setShowDetail(null)}>
          <div className="modal" onClick={e => e.stopPropagation()} style={{ maxWidth: 600 }}>
            <div className="modal-header">
              <h2>{showDetail.full_name} - Availability</h2>
              <button className="modal-close" onClick={() => setShowDetail(null)}><FiX /></button>
            </div>
            <div className="modal-body">
              {showDetail.working_schedules?.length > 0 && (
                <div style={{ marginBottom: 20 }}>
                  <h3 style={{ fontSize: '0.95rem', fontWeight: 600, marginBottom: 10, color: 'var(--text-secondary)' }}>Working Schedule</h3>
                  <div className="schedule-list">
                    {showDetail.working_schedules.map((s, i) => (
                      <div key={i} className="schedule-item">
                        <span className="schedule-day">{DAYS[s.day_of_week]}</span>
                        <span className="schedule-time">{s.start_time} - {s.end_time}</span>
                        <span className="schedule-slot">{s.slot_minutes}min</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {!availability ? (
                <div className="loading-container" style={{ padding: 20 }}><div className="spinner"></div></div>
              ) : availability.availability ? (
                <div className="availability-section">
                  <h3>Next 7 Days</h3>
                  {availability.availability.map((day, i) => (
                    <div key={i} className="date-slot-group">
                      <div className="date-label">{new Date(day.date).toLocaleDateString('vi-VN', { weekday: 'long', day: '2-digit', month: '2-digit' })}</div>
                      {day.slots.length === 0 ? (
                        <p style={{ color: 'var(--text-muted)', fontSize: '0.82rem', marginLeft: 8 }}>No slots</p>
                      ) : (
                        <div className="slots-grid">
                          {day.slots.map((s, j) => (
                            <span key={j} className="slot-chip">{new Date(s).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })}</span>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p style={{ color: 'var(--text-muted)' }}>No availability data.</p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Book modal */}
      {showBook && (
        <div className="modal-overlay" onClick={() => setShowBook(null)}>
          <div className="modal" onClick={e => e.stopPropagation()} style={{ maxWidth: 550 }}>
            <div className="modal-header">
              <h2>Book with {showBook.full_name}</h2>
              <button className="modal-close" onClick={() => setShowBook(null)}><FiX /></button>
            </div>
            <form onSubmit={handleBook}>
              <div className="modal-body">
                <p style={{ color: 'var(--text-secondary)', marginBottom: 16 }}>{showBook.specialization} - {showBook.years_experience} years experience</p>
                <div className="form-group">
                  <label className="form-label">Select Date *</label>
                  <input className="form-input" type="date" required value={bookDate} min={new Date().toISOString().split('T')[0]}
                    onChange={e => { setBookDate(e.target.value); setSelectedSlot(''); }} />
                </div>
                {bookDate && (
                  <div className="form-group">
                    <label className="form-label">Select Time Slot *</label>
                    {loadingSlots ? <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Loading...</p>
                      : slots.length === 0 ? <p style={{ color: 'var(--warning)', fontSize: '0.85rem' }}>No slots available on this date.</p>
                      : (
                        <div className="slots-grid">
                          {slots.map((s, i) => (
                            <span key={i} className={`slot-chip ${selectedSlot === s ? 'selected' : ''}`} onClick={() => setSelectedSlot(s)}>
                              {new Date(s).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })}
                            </span>
                          ))}
                        </div>
                      )}
                  </div>
                )}
                <div className="form-group">
                  <label className="form-label">Reason for Visit</label>
                  <input className="form-input" value={reason} onChange={e => setReason(e.target.value)} placeholder="Brief description..." />
                </div>
              </div>
              <div className="modal-footer">
                <button type="button" className="btn btn-secondary" onClick={() => setShowBook(null)}>Cancel</button>
                <button type="submit" className="btn btn-primary" disabled={saving || !selectedSlot}>{saving ? 'Booking...' : 'Confirm Booking'}</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default BrowseDoctors;
