import { useState, useEffect } from 'react';
import { FiPlus, FiTrash2, FiSave } from 'react-icons/fi';
import { toast } from 'react-toastify';
import { useAuth } from '../../context/AuthContext';
import { doctorApi } from '../../services/api';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

function DoctorSchedule() {
  const { user, updateUser } = useAuth();
  const [schedules, setSchedules] = useState([]);
  const [saving, setSaving] = useState(false);
  const [availability, setAvailability] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => { load(); }, []);

  async function load() {
    try {
      const doc = await doctorApi.getById(user.id);
      setSchedules(doc.working_schedules.map(s => ({ ...s })));
      const avail = await doctorApi.getAvailability(user.id);
      setAvailability(avail);
    } catch { }
    finally { setLoading(false); }
  }

  function addSchedule() {
    setSchedules([...schedules, { day_of_week: 0, start_time: '08:00', end_time: '12:00', slot_minutes: 30, is_active: true }]);
  }

  function removeSchedule(idx) {
    setSchedules(schedules.filter((_, i) => i !== idx));
  }

  function updateScheduleField(idx, field, value) {
    const arr = [...schedules];
    arr[idx] = { ...arr[idx], [field]: value };
    setSchedules(arr);
  }

  async function handleSave() {
    setSaving(true);
    try {
      const updated = await doctorApi.update(user.id, { working_schedules: schedules });
      updateUser(updated);
      toast.success('Schedule saved');
      load();
    } catch (e) { toast.error(e.message); }
    finally { setSaving(false); }
  }

  if (loading) return <div className="loading-container"><div className="spinner"></div></div>;

  return (
    <div className="fade-in">
      <div className="page-header">
        <div className="page-header-actions">
          <div><h1>My Schedule</h1><p>Manage your working hours and slot configuration</p></div>
          <button className="btn btn-primary" onClick={handleSave} disabled={saving}><FiSave /> {saving ? 'Saving...' : 'Save Changes'}</button>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 24 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 600 }}>Working Schedules</h3>
          <button className="btn btn-sm btn-secondary" onClick={addSchedule}><FiPlus /> Add</button>
        </div>

        {schedules.length === 0 ? (
          <p style={{ color: 'var(--text-muted)' }}>No schedules. Add your working hours.</p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {schedules.map((s, idx) => (
              <div key={idx} className="schedule-item" style={{ flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
                <select className="form-select" style={{ width: 130, padding: '6px 10px', fontSize: '0.85rem' }}
                  value={s.day_of_week} onChange={e => updateScheduleField(idx, 'day_of_week', parseInt(e.target.value))}>
                  {DAYS.map((d, i) => <option key={i} value={i}>{d}</option>)}
                </select>
                <input type="time" className="form-input" style={{ width: 110, padding: '6px 10px', fontSize: '0.85rem' }}
                  value={s.start_time} onChange={e => updateScheduleField(idx, 'start_time', e.target.value)} />
                <span style={{ color: 'var(--text-muted)' }}>-</span>
                <input type="time" className="form-input" style={{ width: 110, padding: '6px 10px', fontSize: '0.85rem' }}
                  value={s.end_time} onChange={e => updateScheduleField(idx, 'end_time', e.target.value)} />
                <input type="number" className="form-input" style={{ width: 70, padding: '6px 10px', fontSize: '0.85rem' }}
                  value={s.slot_minutes} min={10} max={120} onChange={e => updateScheduleField(idx, 'slot_minutes', parseInt(e.target.value) || 30)} />
                <span style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>min</span>
                <label style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
                  <input type="checkbox" checked={s.is_active} onChange={e => updateScheduleField(idx, 'is_active', e.target.checked)} /> Active
                </label>
                <button className="btn btn-sm btn-danger btn-icon" onClick={() => removeSchedule(idx)}><FiTrash2 /></button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Preview availability */}
      {availability?.availability && (
        <div className="card">
          <h3 style={{ fontSize: '1rem', fontWeight: 600, marginBottom: 16 }}>Availability Preview (Next 7 Days)</h3>
          <div className="availability-section">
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
        </div>
      )}
    </div>
  );
}

export default DoctorSchedule;
