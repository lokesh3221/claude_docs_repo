const esc = (s: string) =>
  String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');

export const mdToHtml = (text: string): string => {
  if (!text) return '';
  let t = esc(text);
  t = t.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
  t = t.replace(/\*(.+?)\*/g, '<em>$1</em>');
  t = t.replace(/^#{1,3} (.+)$/gm, '<strong>$1</strong>');
  t = t.replace(/^- (.+)$/gm, '• $1');
  t = t.replace(/\s+(\d+)\.\s+/g, '<br>$1. ');
  t = t.replace(/\n/g, '<br>');
  return t;
};
