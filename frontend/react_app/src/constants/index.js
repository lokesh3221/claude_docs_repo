// Chat — empty state cards
export const EMPTY_CARDS = [
  { title: 'Feature / Issue Query', text: 'I have a query regarding a feature or issue', desc: "Ask about any app feature or report an issue you're facing." },
  { title: 'App Complaint', text: 'I have a complaint about the mobile app', desc: 'Share a concern or complaint about the mobile app.' },
  { title: 'Share Feedback', text: "I'd like to share feedback about the app", desc: 'No issues — just feedback to help us improve the app.' },
  { title: 'Check Ticket Status', text: "I'd like to check the status of my open ticket", desc: 'Get an update on a previously created open support ticket.' },
];

// Chat — suggestion chips
export const SUGGESTIONS = [
  'Feature or issue query',
  'App complaint or concern',
  'Share app feedback',
  'Close my case',
  'Resolution not satisfactory',
  'Check open ticket status',
];

// Ticket — form limits
export const TICKET_MAX_CHARS = 1000;
export const TICKET_WARN_THRESHOLD = 0.85;

// Ticket — empty state hints
export const TICKET_HINTS = [
  { icon: '1', text: 'AI analyses your description in real-time' },
  { icon: '2', text: 'Identifies service type and primary category' },
  { icon: '3', text: 'Routes to the right support team instantly' },
];
