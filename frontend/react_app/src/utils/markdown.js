// simple md to html — escapes input first then converts bold/italic/br/lists

const esc = (s) => {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
};

export const mdToHtml = (text) => {
  if (!text) return '';
  let t = esc(text);
  t = t.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
  t = t.replace(/\*(.+?)\*/g, '<em>$1</em>');
  t = t.replace(/^- (.+)$/gm, '• $1');
  t = t.replace(/\s+(\d+)\.\s+/g, '<br>$1. ');
  t = t.replace(/\n/g, '<br>');
  return t;
}
