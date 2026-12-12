import type { LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';
import { CircleAlert, MapPin } from 'lucide-react';
import { Link } from 'react-router-dom';
import { EmptyState, Panel, Skeleton } from '../../components/ui/primitives';

export function PageHeading({ eyebrow, title, description, icon: Icon, action }: {
  eyebrow: string; title: string; description: string; icon: LucideIcon; action?: ReactNode;
}) {
  return (
    <header className="page-heading-premium">
      <div className="page-heading-premium__icon"><Icon size={21} strokeWidth={1.65} aria-hidden="true" /></div>
      <div><p className="eyebrow">{eyebrow}</p><h1>{title}</h1><p className="page-heading-premium__description">{description}</p></div>
      {action && <div className="page-heading-premium__action">{action}</div>}
    </header>
  );
}

export function NoSitePanel({ title = 'No site selected', description = 'A site membership is required before site records can be accessed.' }: { title?: string; description?: string }) {
  return (
    <Panel><EmptyState icon={MapPin} title={title} description={description} action={<Link className="text-link" to="/settings">Open site setup <span aria-hidden="true">→</span></Link>} /></Panel>
  );
}

export function LoadingPanel({ rows = 2 }: { rows?: number }) {
  return <div className="loading-stack" aria-label="Loading site data">{Array.from({ length: rows }, (_, index) => <Skeleton className={index === 0 ? 'skeleton--wide' : 'skeleton--row'} key={index} />)}</div>;
}

export function ApiErrorPanel({ title = 'This view is unavailable', description = 'The API did not return this site data. Check the connection and retry.' }: { title?: string; description?: string }) {
  return <Panel><EmptyState icon={CircleAlert} title={title} description={description} /></Panel>;
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return 'Not recorded';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Timestamp unavailable' : new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(date);
}

export function toIso(value: string): string | null {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date.toISOString();
}

export function SourceBadge({ source }: { source: string }) {
  const label = source === 'hardware' ? 'Hardware' : source === 'simulated' ? 'Simulated' : source === 'imported' ? 'Imported' : 'Manual';
  return <span className={`source-tag source-tag--${source}`}>{label}</span>;
}

export function ValueText({ value, unit, quality }: { value: string | number | null; unit?: string | null; quality: string }) {
  const parsed = value === null ? null : Number(value);
  const valid = quality === 'valid' && parsed !== null && Number.isFinite(parsed);
  return <>{valid ? `${new Intl.NumberFormat(undefined, { maximumFractionDigits: 3 }).format(parsed)}${unit ? ` ${unit}` : ''}` : quality === 'missing' ? 'Missing' : value === null ? '—' : `${quality.replace('_', ' ')}`}</>;
}
