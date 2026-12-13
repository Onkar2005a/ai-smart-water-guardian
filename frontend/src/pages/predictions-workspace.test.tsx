import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { vi, test, expect, beforeEach } from 'vitest';
import { PredictionsWorkspace } from './predictions-workspace';
import { waterGuardianApi } from '../api/water-guardian';
vi.mock('../hooks/use-site-data', () => ({ useActiveSite: () => ({ siteId: 'fixture-site', site: { site_type: 'domestic' } }) }));
vi.mock('../api/water-guardian', () => ({ waterGuardianApi: { models: vi.fn(), predictions: vi.fn(), readings: vi.fn(), assessment: vi.fn() } }));
vi.mock('recharts', () => ({ ResponsiveContainer: () => null, Bar: () => null, BarChart: () => null, CartesianGrid: () => null, Tooltip: () => null, XAxis: () => null, YAxis: () => null, Line: () => null, LineChart: () => null }));
function view() { const client = new QueryClient({ defaultOptions: { queries: { retry: false } } }); return render(<MemoryRouter><QueryClientProvider client={client}><PredictionsWorkspace /></QueryClientProvider></MemoryRouter>); }
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(waterGuardianApi.models).mockResolvedValue({ items: [], comparison: [], experimental_enabled: false, note: 'Historical evaluation only' });
  vi.mocked(waterGuardianApi.predictions).mockResolvedValue({ items: [], inference: { status: 'model_unavailable', message: 'Unavailable', model_name: null, model_version: null } });
  vi.mocked(waterGuardianApi.readings).mockResolvedValue({ items: [], next_cursor: null });
});
test('keeps trained-but-inactive status and empty forecast history truthful', async () => {
  view();
  expect(await screen.findByText('Trained models · inference unavailable')).toBeInTheDocument();
  expect(await screen.findByText('No authorized forecasts recorded')).toBeInTheDocument();
  expect(await screen.findByText('Insufficient data')).toBeInTheDocument();
  expect(screen.getByText(/Statistical novelty would not confirm contamination/)).toBeInTheDocument();
});
test('renders registry failure without invented metrics', async () => {
  vi.mocked(waterGuardianApi.models).mockRejectedValue(new Error('fixture connection failure'));
  view();
  expect(await screen.findByText('Model registry unavailable')).toBeInTheDocument();
  expect(screen.queryByRole('table', { name: 'Actual historical forecast metrics' })).not.toBeInTheDocument();
});
test('shows historical metrics and experimental licensing blockers from API', async () => {
  vi.mocked(waterGuardianApi.models).mockResolvedValue({ items: [{ name: 'fixture_model', version: 'fixture-v1', algorithm: 'fixture', status: 'experimental', task: 'forecast', feature_schema: 'fixture-schema', features: ['current'], checksum: 'fixture-checksum', trained_at: '2026-12-13T00:00:00Z', dataset: { name: 'Software fixture only', source: 'https://example.org', license: 'Unconfirmed fixture rights', checksum: 'fixture' }, supported_conditions: 'Fixture only', limitations: ['No safety claim'], available: false, blockers: ['dataset_reuse_unconfirmed'] }], experimental_enabled: false, note: 'Fixture only', comparison: [{ target: 'feature_ph', algorithm: 'fixture_model', split: 'test', n: '10', mae: '0.1234', rmse: '0.2', r2: '-0.1' }] });
  view();
  expect(await screen.findByText('0.1234')).toBeInTheDocument();
  expect(screen.getByText('experimental')).toBeInTheDocument();
  expect(screen.getByText('dataset reuse unconfirmed')).toBeInTheDocument();
});
