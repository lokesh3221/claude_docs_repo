import { useState } from 'react';
import { generateSessionId, MIN_SESSION_ID_LENGTH } from '@/utils';
import { getSessionFields } from '@/config/env';

const SessionModal = ({ open, onClose, onStart }) => {
  const fields = getSessionFields();
  const [values, setValues] = useState({});
  const [sessionId, setSessionId] = useState('');
  const [error, setError] = useState('');

  const handleFieldChange = (key) => (e) => {
    setValues((prev) => ({ ...prev, [key]: e.target.value }));
  };

  const handleStart = () => {
    const trimmed = {};
    for (const field of fields) {
      const raw = values[field.key] ?? '';
      trimmed[field.key] = field.key === 'account_id' ? raw.trim().toUpperCase() : raw.trim();
    }

    const hasRequired = fields.some((f) => f.required && trimmed[f.key]);
    const hasAny = fields.some((f) => trimmed[f.key]);
    if (!hasAny && !hasRequired) {
      setError('Please fill in at least one customer identifier.');
      return;
    }
    for (const field of fields) {
      if (field.required && !trimmed[field.key]) {
        setError(`Please enter ${field.label}.`);
        return;
      }
    }

    const trimmedSid = sessionId.trim();
    if (trimmedSid && trimmedSid.length < MIN_SESSION_ID_LENGTH) {
      setError(`Session ID must be at least ${MIN_SESSION_ID_LENGTH} characters.`);
      return;
    }
    setError('');
    const sid = trimmedSid || generateSessionId();
    onStart({ context: trimmed, sessionId: sid, mobile: trimmed.mobile_number || trimmed.mobile || '', referenceId: trimmed.account_id || trimmed.reference_id || '' });
    setValues({});
    setSessionId('');
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') handleStart();
  };

  const handleOverlayClick = (e) => { if (e.target === e.currentTarget) onClose(); };

  if (!open) return null;

  return (
    <div
      data-testid="session-modal-overlay"
      className="fixed inset-0 z-[3000] flex items-center justify-center bg-black/45 backdrop-blur-[3px] transition-opacity"
      onClick={handleOverlayClick}
    >
      <div className="bg-bg-main dark:bg-dark-main rounded-[16px] px-7 pt-7 pb-6 w-[380px] max-w-[calc(100vw-32px)] shadow-md border border-bd dark:border-dark-bd animate-[fadeIn_.22s_ease_both]">
        <div className="flex items-center gap-2.5 mb-[18px]">
          <div className="w-9 h-9 rounded-[10px] bg-pr-gradient flex items-center justify-center text-[17px] shrink-0 shadow-[0_4px_12px_rgba(124,92,252,.4)]">
            AI
          </div>
          <div>
            <h3 className="text-[15px] font-bold text-tx dark:text-dark-tx">New Chat Session</h3>
            <p className="text-[11px] text-tx-2 dark:text-dark-tx2 mt-px">Enter customer details to begin</p>
          </div>
        </div>

        {fields.map((field) => (
          <div className="mb-3" key={field.key}>
            <label className="block text-[11px] font-semibold text-tx-2 dark:text-dark-tx2 mb-1.5 tracking-wide">
              {field.label}{field.required ? <span className="text-pr ml-0.5">*</span> : null}
            </label>
            <input
              data-testid={`session-${field.key}`}
              value={values[field.key] || ''}
              onChange={handleFieldChange(field.key)}
              onKeyDown={handleKeyDown}
              placeholder={field.placeholder || ''}
              className="w-full px-3 py-[9px] rounded-sm border border-bd dark:border-dark-bd bg-bg-input dark:bg-dark-input font-mono text-xs text-tx dark:text-dark-tx outline-none transition-[border-color,box-shadow] focus:border-pr focus:shadow-[0_0_0_3px_rgba(124,92,252,.1)] placeholder:text-mu dark:placeholder:text-dark-mu placeholder:text-[11px]"
            />
          </div>
        ))}

        <div className="mb-3">
          <label className="block text-[11px] font-semibold text-tx-2 dark:text-dark-tx2 mb-1.5 tracking-wide">
            Session ID <span className="text-mu font-normal">(optional)</span>
          </label>
          <input
            data-testid="session-id"
            value={sessionId}
            onChange={(e) => setSessionId(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Auto-generated if blank"
            className="w-full px-3 py-[9px] rounded-sm border border-bd dark:border-dark-bd bg-bg-input dark:bg-dark-input font-mono text-xs text-tx dark:text-dark-tx outline-none transition-[border-color,box-shadow] focus:border-pr focus:shadow-[0_0_0_3px_rgba(124,92,252,.1)] placeholder:text-mu dark:placeholder:text-dark-mu placeholder:text-[11px]"
          />
        </div>

        {error && <p className="text-[11px] text-dn mb-3">{error}</p>}

        <div className="flex gap-2.5 mt-1">
          <button type="button" onClick={onClose} className="flex-1 h-[36px] rounded-sm border border-bd dark:border-dark-bd text-xs font-semibold text-tx-2 dark:text-dark-tx2 hover:border-pr/40 transition-colors">
            Cancel
          </button>
          <button type="button" onClick={handleStart} data-testid="session-start" className="flex-1 h-[36px] rounded-sm bg-pr-gradient text-white text-xs font-bold shadow-[0_4px_14px_rgba(124,92,252,.35)] hover:opacity-90 transition-opacity">
            Start Chat
          </button>
        </div>
      </div>
    </div>
  );
};

export default SessionModal;
