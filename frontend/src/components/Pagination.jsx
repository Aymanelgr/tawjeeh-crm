export default function Pagination({ page, pageSize, total, onPageChange }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const start = total ? ((page - 1) * pageSize) + 1 : 0;
  const end = Math.min(total, page * pageSize);
  return (
    <nav className="pagination" aria-label="Pagination">
      <span>{start}–{end} / {total}</span>
      <div>
        <button className="button button-secondary" type="button" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>←</button>
        <strong>{page} / {pages}</strong>
        <button className="button button-secondary" type="button" disabled={page >= pages} onClick={() => onPageChange(page + 1)}>→</button>
      </div>
    </nav>
  );
}
