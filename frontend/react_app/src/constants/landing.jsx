export const MODULE_CARDS = [
  {
    to: '/ticket',
    tag: 'Module 01',
    title: 'Ticket Classification',
    description:
      'Automatically categorise incoming support tickets using ML — route them to the right team instantly.',
    status: 'Live',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="w-[22px] h-[22px]">
        <path d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2" />
        <rect x="9" y="3" width="6" height="4" rx="2" />
        <path d="M9 12h6M9 16h4" />
        <circle cx="19" cy="19" r="3" fill="currentColor" stroke="none" opacity=".2" />
        <path d="M17.5 19l1 1 2-2" strokeWidth="1.6" />
      </svg>
    ),
  },
  {
    to: '/chat',
    tag: 'Module 02',
    title: 'Support Chatbot',
    description:
      'AI-powered conversational assistant for real-time customer support, ticket creation and case resolution.',
    status: 'Live',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="w-[22px] h-[22px]">
        <path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z" />
        <circle cx="9" cy="11" r="1" fill="currentColor" stroke="none" />
        <circle cx="12" cy="11" r="1" fill="currentColor" stroke="none" />
        <circle cx="15" cy="11" r="1" fill="currentColor" stroke="none" />
      </svg>
    ),
  },
];
