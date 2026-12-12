import { Link } from 'react-router-dom';

export function Brand({ compact = false, light = false }: { compact?: boolean; light?: boolean }) {
  return (
    <Link className={`brand${light ? ' brand--light' : ''}${compact ? ' brand--compact' : ''}`} to="/" aria-label="AI Smart Water Guardian home">
      <img className="brand__mark" src="/brand/logo-mark.png" alt="" width="48" height="48" />
      {!compact && <span className="brand__name">AI Smart<br />Water Guardian</span>}
    </Link>
  );
}
