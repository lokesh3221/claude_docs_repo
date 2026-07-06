import { useState } from 'react';
import { TopBar, ThemeToggle, Footer, ErrorMessage, LoadingOverlay, MeshGradient, GridOverlay } from '@/components';
import { useClassifyTicket } from '@/network';
import { useAuth } from '@/contexts/AuthContext';
import { MESH_GRADIENT_FULL } from '@/utils';
import { TICKET_MAX_CHARS, TICKET_WARN_THRESHOLD } from '@/constants';
import { getBrandName } from '@/config/env';
import ResultDisplay from './ResultDisplay';
import TicketEmptyState from './TicketEmptyState';

const TicketPage = () => {
  const [description, setDescription] = useState('');
  const { getIdToken } = useAuth();
  const { mutate, isPending, isError, error, data, reset } = useClassifyTicket({ getIdToken });

  const charCount = description.length;
  const pct = charCount / TICKET_MAX_CHARS;
  const isOverLimit = pct > 1;
  const isWarning = pct > TICKET_WARN_THRESHOLD && pct <= 1;
  const canSubmit = description.trim().length > 0 && !isOverLimit && !isPending;

  const handleSubmit = () => {
    if (!canSubmit) return;
    mutate(description);
  };

  const handleClear = () => {
    setDescription('');
    reset();
  };

  const handleDescriptionChange = (e) => setDescription(e.target.value);

  const counterClass = isOverLimit
    ? 'text-dn'
    : isWarning
      ? 'text-wn'
      : 'text-mu dark:text-dark-mu';

  return (
    <div className="h-screen flex flex-col overflow-hidden bg-bg dark:bg-dark-bg transition-colors duration-200">
      <TopBar
        title={getBrandName()}
        subtitle="Ticket Classification"
        backTo="/"
        centerLabel="Ticket Classification"
        centerTag="Module 01"
        actions={
          <>
            <div className="flex items-center gap-1.5 text-[11px] font-semibold text-pr px-2.5 py-[3px] rounded-full border border-pr/20 bg-pr-soft whitespace-nowrap">
              <span className="w-[6px] h-[6px] rounded-full bg-pr animate-pulse" />
              AI Powered
            </div>
            <ThemeToggle />
          </>
        }
      />

      <div className="flex-1 grid grid-cols-2 relative z-[1] min-h-0 overflow-hidden">
        <MeshGradient gradient={MESH_GRADIENT_FULL} />
        <GridOverlay />

        <div className="relative z-[1] pr-8 pl-10 py-9 flex flex-col justify-center border-r border-bd bg-white/[.18] backdrop-blur-sm dark:bg-dark-bg/[.22] dark:border-dark-bd overflow-y-auto">

          <div className="mb-7">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-pr-soft border border-pr/20 text-[10px] font-semibold text-pr uppercase tracking-[.5px] mb-3">
              <span className="w-[5px] h-[5px] rounded-full bg-pr" />
              Raise a Ticket
            </div>
            <h1 className="text-2xl font-bold text-tx dark:text-dark-tx tracking-[-0.6px] leading-[1.2] mb-[7px]">
              Describe Your <em className="not-italic text-pr bg-clip-text ">Issue</em>
            </h1>
            <p className="text-[13px] text-tx-2 dark:text-dark-tx2 leading-[1.6]">
              Our AI will instantly classify and route your ticket to the right support team.
            </p>
          </div>

          <label className="block text-[10px] font-bold text-mu dark:text-dark-mu uppercase tracking-[.8px] mb-2">
            Issue Description <em className="not-italic text-pr ml-0.5">*</em>
          </label>
          <textarea
            value={description}
            onChange={handleDescriptionChange}
            placeholder="Describe your issue in detail — e.g. 'I'm unable to log in to my account. The page shows an error after entering my credentials and OTP is not arriving...'"
            disabled={isPending}
            rows={7}
            className="w-full px-4 py-3.5 font-sans text-[13.5px] text-tx dark:text-dark-tx bg-white/45 dark:bg-[rgba(26,29,46,.4)] border-[1.5px] border-white/50 dark:border-white/[.08] rounded-[12px] resize-none h-[168px] outline-none leading-[1.65] placeholder:text-mu dark:placeholder:text-dark-mu transition-[border-color,box-shadow,background] duration-150 focus:border-pr focus:shadow-[0_0_0_3px_rgba(124,92,252,.15)] focus:bg-white/65 dark:focus:bg-[rgba(26,29,46,.6)] disabled:opacity-50"
          />

          <div className="flex justify-between items-center mt-1.5 mb-4">
            <span className="text-[11.5px] text-mu dark:text-dark-mu">Be as specific as possible for accurate classification.</span>
            <span data-testid="char-counter" className={`font-mono text-[11px] ${counterClass}`}>
              {charCount} / {TICKET_MAX_CHARS}
            </span>
          </div>

          {isError && (
            <div className="mb-3">
              <ErrorMessage message={error?.message || 'Failed to classify. Please try again.'} />
            </div>
          )}

          <button
            onClick={handleSubmit}
            disabled={!canSubmit}
            className="w-full py-3.5 font-sans text-sm font-bold text-white rounded-[12px] bg-pr-gradient flex items-center justify-center gap-2 shadow-[0_4px_18px_rgba(124,92,252,.35)] tracking-[.01em] transition-all duration-150 hover:opacity-90 hover:shadow-[0_8px_28px_rgba(124,92,252,.35)] hover:-translate-y-0.5 active:translate-y-0 disabled:opacity-45 disabled:cursor-not-allowed disabled:transform-none disabled:shadow-none"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" className="w-[15px] h-[15px]">
              <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
            </svg>
            Classify &amp; Submit
          </button>

          {(description || data) && (
            <button
              onClick={handleClear}
              className="w-full mt-2 py-2.5 text-[13px] font-medium text-tx-2 dark:text-dark-tx2 bg-transparent border border-bd dark:border-dark-bd rounded-[12px] cursor-pointer transition-all hover:bg-pr-soft hover:border-pr hover:text-pr"
            >
              Clear
            </button>
          )}
        </div>

        <div className="relative z-[1] pl-8 pr-10 py-9 flex flex-col justify-center bg-white/[.08] backdrop-blur-[2px] dark:bg-dark-bg/[.08] overflow-y-auto">
          {data ? (
            <ResultDisplay data={data} />
          ) : (
            <TicketEmptyState />
          )}
        </div>
      </div>

      <LoadingOverlay
        visible={isPending}
        title="Classifying your ticket"
        subtitle="AI is analysing your issue"
        icon="🎫"
      />

      <Footer bordered />
    </div>
  );
};

export default TicketPage;
