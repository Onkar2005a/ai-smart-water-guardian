import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { ArrowLeft, ArrowRight, Building2, Check, Cpu, Factory, House, Waves } from 'lucide-react';
import { useMemo, useState, type FormEvent } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '../api/client';
import { waterGuardianApi } from '../api/water-guardian';
import { Brand } from '../components/brand';
import { useToast } from '../components/toast-provider';
import { Button, TextField } from '../components/ui/primitives';
import { useAuthStore } from '../state/auth-store';
import { useSiteStore } from '../state/site-store';
import type { OnboardingPreference } from '../types';

type UsageType = OnboardingPreference['usage_type'];
type ConnectionMode = OnboardingPreference['connection_mode'];

const steps = ['Workspace', 'Site setup', 'Connection'];

export function OnboardingPage() {
  const existing = useAuthStore((state) => state.onboarding);
  const user = useAuthStore((state) => state.user);
  const completeOnboarding = useAuthStore((state) => state.completeOnboarding);
  const refreshUser = useAuthStore((state) => state.refreshUser);
  const [step, setStep] = useState(0);
  const [usageType, setUsageType] = useState<UsageType | null>(existing?.usage_type || null);
  const [siteName, setSiteName] = useState(existing?.site_draft.name || '');
  const [timezone, setTimezone] = useState(existing?.site_draft.timezone_name || Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC');
  const [connectionMode, setConnectionMode] = useState<ConnectionMode | null>(existing?.connection_mode || null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const selectSite = useSiteStore((state) => state.selectSite);
  const { pushToast } = useToast();
  const firstName = useMemo(() => user?.display_name.trim().split(/\s+/)[0] || 'there', [user?.display_name]);
  const reduceMotion = useReducedMotion();

  function goNext(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    if (step === 0 && !usageType) {
      setError('Choose a workspace type to continue.');
      return;
    }
    if (step === 1 && !siteName.trim()) {
      setError('Enter a name for the site.');
      return;
    }
    if (step < 2) setStep((current) => current + 1);
    else void finish();
  }

  async function finish() {
    if (!usageType || !connectionMode || !siteName.trim()) {
      setError('Complete each step before continuing.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      let siteId: string | undefined;
      let provisioningStatus: OnboardingPreference['provisioning_status'];
      const siteDraft = { name: siteName.trim(), timezone_name: timezone.trim() || 'UTC' };
      if (usageType === 'domestic') {
        const site = await waterGuardianApi.createDomesticSite({ ...siteDraft, connection_mode: connectionMode });
        siteId = site.id;
        provisioningStatus = 'approved';
      } else {
        const request = await waterGuardianApi.requestIndustrialSite({ ...siteDraft, connection_mode: connectionMode });
        siteId = request.approved_site_id || undefined;
        provisioningStatus = request.status;
      }
      const preference: OnboardingPreference = {
        schema_version: 1,
        completed: true,
        usage_type: usageType,
        connection_mode: connectionMode,
        site_draft: siteDraft,
        completed_at: new Date().toISOString(),
        ...(siteId ? { site_id: siteId } : {}),
        ...(provisioningStatus ? { provisioning_status: provisioningStatus } : {}),
      };
      await completeOnboarding(preference);
      if (siteId) selectSite(siteId);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['sites'] }),
        queryClient.invalidateQueries({ queryKey: ['my-provisioning-requests'] }),
        refreshUser(),
      ]);
      pushToast({
        kind: 'success',
        title: usageType === 'domestic' ? 'Your site is ready' : 'Industrial site request sent',
        description: usageType === 'domestic'
          ? connectionMode === 'hardware' ? 'Continue to Devices to register your ESP32 and configure sensors.' : 'No readings are generated until a labelled simulator or device submits them.'
          : 'A system administrator must approve the request before the site and its data become available.',
      });
      navigate(usageType === 'domestic' && connectionMode === 'hardware' ? '/devices' : '/overview', { replace: true });
    } catch (cause) {
      const code = cause instanceof ApiError ? cause.code : '';
      if (code === 'industrial_site_request_pending') {
        setError('You already have an industrial site request awaiting administrator review. Open your Overview to check its status.');
      } else {
        setError(cause instanceof ApiError ? cause.message : 'The site setup could not be completed. Check your connection and try again.');
      }
      setBusy(false);
      return;
    }
    setBusy(false);
  }

  return (
    <main className="onboarding-page">
      <header className="onboarding-header"><Brand /><span className="onboarding-header__account">For {firstName} <span className="user-chip__avatar" aria-hidden="true">{firstName[0]?.toUpperCase()}</span></span></header>
      <section className="onboarding-main" aria-labelledby="onboarding-title">
        <div className="onboarding-intro">
          <span className="onboarding-intro__mark"><Waves size={20} aria-hidden="true" /></span>
          <p className="auth-eyebrow">YOUR WATER WORKSPACE</p>
          <h1 id="onboarding-title">A clear start, built around your site.</h1>
          <p>Choose an experience, connect an authorized site, and keep observed data separate from model output.</p>
        </div>
        <ol className="onboarding-steps" aria-label="Setup progress">
          {steps.map((label, index) => (
            <li key={label} className={`onboarding-steps__item${index === step ? ' onboarding-steps__item--current' : ''}${index < step ? ' onboarding-steps__item--complete' : ''}`} aria-current={index === step ? 'step' : undefined}>
              <span className="onboarding-steps__number">{index < step ? <Check size={15} aria-hidden="true" /> : index + 1}</span><span>{label}</span>
            </li>
          ))}
        </ol>
        <form className="onboarding-form" onSubmit={goNext}>
          <AnimatePresence mode="wait" initial={false}>
            <motion.div key={step} className="onboarding-step" initial={reduceMotion ? false : { opacity: 0, y: 7 }} animate={{ opacity: 1, y: 0 }} exit={reduceMotion ? undefined : { opacity: 0, y: -5 }} transition={{ duration: reduceMotion ? 0.01 : 0.18 }}>
              {step === 0 && (
                <>
                  <div className="onboarding-step__heading"><h2>How will you use Water Guardian?</h2><p>This choice customizes the workspace. It does not grant a system or site role.</p></div>
                  <div className="choice-grid">
                    <button className={`choice-card${usageType === 'domestic' ? ' choice-card--selected' : ''}`} type="button" aria-pressed={usageType === 'domestic'} onClick={() => setUsageType('domestic')}>
                      <span className="choice-card__icon"><House size={22} aria-hidden="true" /></span><span className="choice-card__copy"><strong>Domestic</strong><small>Home water monitoring and purification records.</small></span>{usageType === 'domestic' && <Check size={19} className="choice-card__check" aria-hidden="true" />}
                    </button>
                    <button className={`choice-card${usageType === 'industrial' ? ' choice-card--selected' : ''}`} type="button" aria-pressed={usageType === 'industrial'} onClick={() => setUsageType('industrial')}>
                      <span className="choice-card__icon"><Factory size={22} aria-hidden="true" /></span><span className="choice-card__copy"><strong>Industrial</strong><small>Multi-device operations, trends and alerts.</small></span>{usageType === 'industrial' && <Check size={19} className="choice-card__check" aria-hidden="true" />}
                    </button>
                  </div>
                </>
              )}
              {step === 1 && (
                <>
                  <div className="onboarding-step__heading"><h2>{usageType === 'industrial' ? 'Request an industrial site' : 'Create your domestic site'}</h2><p>{usageType === 'industrial' ? 'An administrator reviews industrial site requests before assigning site-scoped ownership.' : 'Your account will become owner of this site only. No global administrator role is created.'}</p></div>
                  <TextField label="Site name" autoComplete="organization" value={siteName} onChange={(event) => setSiteName(event.target.value)} placeholder={usageType === 'industrial' ? 'e.g. North process building' : 'e.g. Home'} />
                  <TextField label="Time zone" hint="Use an IANA time zone, such as Asia/Kolkata or UTC." value={timezone} onChange={(event) => setTimezone(event.target.value)} placeholder="Asia/Kolkata" />
                  {usageType === 'industrial' && <p className="provenance-note"><Building2 size={16} aria-hidden="true" />The request creates no site access until an administrator approves it.</p>}
                </>
              )}
              {step === 2 && (
                <>
                  <div className="onboarding-step__heading"><h2>Choose a connection path</h2><p>Neither option creates measurements. Readings appear after an authorized source submits them.</p></div>
                  <div className="choice-grid choice-grid--stacked">
                    <button className={`choice-card${connectionMode === 'hardware' ? ' choice-card--selected' : ''}`} type="button" aria-pressed={connectionMode === 'hardware'} onClick={() => setConnectionMode('hardware')}>
                      <span className="choice-card__icon"><Cpu size={22} aria-hidden="true" /></span><span className="choice-card__copy"><strong>Connect an ESP32</strong><small>{usageType === 'industrial' ? 'Available after site approval.' : 'Next, register a device and configure its sensors.'} Physical actuator control stays disabled.</small></span>{connectionMode === 'hardware' && <Check size={19} className="choice-card__check" aria-hidden="true" />}
                    </button>
                    <button className={`choice-card${connectionMode === 'simulation' ? ' choice-card--selected' : ''}`} type="button" aria-pressed={connectionMode === 'simulation'} onClick={() => setConnectionMode('simulation')}>
                      <span className="choice-card__icon"><Waves size={22} aria-hidden="true" /></span><span className="choice-card__copy"><strong>Explore in simulation mode</strong><small>Simulation provenance is labelled separately. No sample sensor history is generated automatically.</small></span>{connectionMode === 'simulation' && <Check size={19} className="choice-card__check" aria-hidden="true" />}
                    </button>
                  </div>
                </>
              )}
            </motion.div>
          </AnimatePresence>

          {error && <p className="form-error onboarding-form__error" role="alert">{error}</p>}
          <div className="onboarding-form__actions">
            {step > 0 ? <Button variant="secondary" type="button" disabled={busy} onClick={() => { setError(''); setStep((current) => current - 1); }}><ArrowLeft size={16} aria-hidden="true" />Back</Button> : <span />}
            <Button type="submit" busy={busy}>
              <span>{step < 2 ? 'Continue' : usageType === 'industrial' ? 'Request site approval' : connectionMode === 'hardware' ? 'Create site and add device' : 'Create site and enter'}</span>{step === 2 ? <Check size={17} aria-hidden="true" /> : <ArrowRight size={17} aria-hidden="true" />}
            </Button>
          </div>
        </form>
        <p className="onboarding-note">Only the administrator bootstrap process can grant a global admin role. Site ownership from this flow is restricted to the site created here.</p>
      </section>
      <div className="onboarding-art" aria-hidden="true" />
    </main>
  );
}
