import { AnimatePresence, motion } from 'framer-motion';
import { ArrowLeft, ArrowRight, Building2, Check, CircleUserRound, Cpu, House, MapPin, Waves } from 'lucide-react';
import { useMemo, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '../api/client';
import { Brand } from '../components/brand';
import { Button, TextField } from '../components/ui/primitives';
import { useAuthStore } from '../state/auth-store';
import type { OnboardingPreference } from '../types';

type UsageType = OnboardingPreference['usage_type'];
type ConnectionMode = OnboardingPreference['connection_mode'];

const steps = ['Choose your workspace', 'Set up your site', 'Choose a connection'];

export function OnboardingPage() {
  const existing = useAuthStore((state) => state.onboarding);
  const user = useAuthStore((state) => state.user);
  const completeOnboarding = useAuthStore((state) => state.completeOnboarding);
  const [step, setStep] = useState(0);
  const [usageType, setUsageType] = useState<UsageType | null>(existing?.usage_type || null);
  const [siteName, setSiteName] = useState(existing?.site_draft.name || '');
  const [timezone, setTimezone] = useState(existing?.site_draft.timezone_name || Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC');
  const [connectionMode, setConnectionMode] = useState<ConnectionMode | null>(existing?.connection_mode || null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const firstName = useMemo(() => user?.display_name.trim().split(/\s+/)[0] || 'there', [user?.display_name]);

  function goNext(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    if (step === 0 && !usageType) {
      setError('Choose a workspace type to continue.');
      return;
    }
    if (step === 1 && !siteName.trim()) {
      setError('Enter a name for your site setup draft.');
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
    const preference: OnboardingPreference = {
      schema_version: 1,
      completed: true,
      usage_type: usageType,
      connection_mode: connectionMode,
      site_draft: { name: siteName.trim(), timezone_name: timezone.trim() || 'UTC' },
      completed_at: new Date().toISOString(),
    };
    try {
      await completeOnboarding(preference);
      navigate('/overview', { replace: true });
    } catch (reason) {
      setError(reason instanceof ApiError && reason.status === 401
        ? 'Your session expired. Sign in again to save your setup.'
        : 'Your setup could not be saved. Check your connection and try again.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="onboarding-page">
      <header className="onboarding-header">
        <Brand />
        <div className="onboarding-header__account"><CircleUserRound size={17} aria-hidden="true" /><span>{user?.display_name || 'Your account'}</span></div>
      </header>
      <section className="onboarding-main" aria-labelledby="onboarding-title">
        <div className="onboarding-intro">
          <span className="onboarding-intro__mark"><Waves size={20} aria-hidden="true" /></span>
          <p className="auth-eyebrow">Your first visit</p>
          <h1 id="onboarding-title">Welcome, {firstName}.</h1>
          <p>We’ll shape your workspace around how you monitor water.</p>
        </div>

        <ol className="onboarding-steps" aria-label="Setup progress">
          {steps.map((label, index) => (
            <li key={label} className={index < step ? 'onboarding-steps__item onboarding-steps__item--complete' : index === step ? 'onboarding-steps__item onboarding-steps__item--current' : 'onboarding-steps__item'} aria-current={index === step ? 'step' : undefined}>
              <span className="onboarding-steps__number">{index < step ? <Check size={15} aria-hidden="true" /> : index + 1}</span>
              <span className="onboarding-steps__label">{label}</span>
            </li>
          ))}
        </ol>

        <form className="onboarding-form" onSubmit={goNext}>
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={step}
              className="onboarding-stage"
              initial={{ opacity: 0, x: 12 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -9 }}
              transition={{ duration: 0.18 }}
            >
              {step === 0 && (
                <>
                  <h2>Which kind of water system will you monitor?</h2>
                  <p className="onboarding-stage__intro">This choice personalizes the workspace. It does not change your account permissions.</p>
                  <div className="choice-grid">
                    <button className={`choice-card${usageType === 'domestic' ? ' choice-card--selected' : ''}`} type="button" aria-pressed={usageType === 'domestic'} onClick={() => setUsageType('domestic')}>
                      <span className="choice-card__icon"><House size={22} aria-hidden="true" /></span>
                      <span className="choice-card__copy"><strong>Domestic</strong><small>Home water quality and purification</small></span>
                      {usageType === 'domestic' && <Check size={19} className="choice-card__check" aria-hidden="true" />}
                    </button>
                    <button className={`choice-card${usageType === 'industrial' ? ' choice-card--selected' : ''}`} type="button" aria-pressed={usageType === 'industrial'} onClick={() => setUsageType('industrial')}>
                      <span className="choice-card__icon"><Building2 size={22} aria-hidden="true" /></span>
                      <span className="choice-card__copy"><strong>Industrial</strong><small>Industrial water monitoring and treatment</small></span>
                      {usageType === 'industrial' && <Check size={19} className="choice-card__check" aria-hidden="true" />}
                    </button>
                  </div>
                </>
              )}
              {step === 1 && (
                <>
                  <h2>Give your site a name.</h2>
                  <p className="onboarding-stage__intro">Save a site setup draft and its time zone. An administrator must provision site access before devices or readings can be connected.</p>
                  <TextField label="Site name" name="site_name" autoComplete="organization" maxLength={160} value={siteName} onChange={(event) => setSiteName(event.target.value)} placeholder={usageType === 'industrial' ? 'Industrial site name' : 'Home water system'} required />
                  <div className="onboarding-timezone">
                    <MapPin size={18} aria-hidden="true" />
                    <TextField label="Time zone" name="timezone" autoComplete="off" value={timezone} onChange={(event) => setTimezone(event.target.value)} placeholder="e.g. Asia/Kolkata" required />
                  </div>
                </>
              )}
              {step === 2 && (
                <>
                  <h2>How would you like to explore?</h2>
                  <p className="onboarding-stage__intro">Choose how you expect to connect. This does not provision a device or create readings.</p>
                  <div className="choice-grid choice-grid--connections">
                    <button className={`choice-card${connectionMode === 'hardware' ? ' choice-card--selected' : ''}`} type="button" aria-pressed={connectionMode === 'hardware'} onClick={() => setConnectionMode('hardware')}>
                      <span className="choice-card__icon"><Cpu size={22} aria-hidden="true" /></span>
                      <span className="choice-card__copy"><strong>Connect an ESP32</strong><small>Device enrollment is available after site access is provisioned.</small></span>
                      {connectionMode === 'hardware' && <Check size={19} className="choice-card__check" aria-hidden="true" />}
                    </button>
                    <button className={`choice-card${connectionMode === 'simulation' ? ' choice-card--selected' : ''}`} type="button" aria-pressed={connectionMode === 'simulation'} onClick={() => setConnectionMode('simulation')}>
                      <span className="choice-card__icon"><Waves size={22} aria-hidden="true" /></span>
                      <span className="choice-card__copy"><strong>Explore in simulation mode</strong><small>Clearly labelled mode; no sample readings are generated.</small></span>
                      {connectionMode === 'simulation' && <Check size={19} className="choice-card__check" aria-hidden="true" />}
                    </button>
                  </div>
                </>
              )}
            </motion.div>
          </AnimatePresence>

          {error && <p className="form-error onboarding-form__error" role="alert">{error}</p>}
          <div className="onboarding-form__actions">
            {step > 0 ? <Button variant="secondary" type="button" onClick={() => { setError(''); setStep((current) => current - 1); }}><ArrowLeft size={16} aria-hidden="true" />Back</Button> : <span />}
            <Button type="submit" busy={busy}>
              <span>{step === 2 ? 'Save and enter workspace' : 'Continue'}</span>{step === 2 ? <Check size={17} aria-hidden="true" /> : <ArrowRight size={17} aria-hidden="true" />}
            </Button>
          </div>
        </form>
        <p className="onboarding-note">Your preference is private to your account. Usage type does not grant administrator access.</p>
      </section>
      <div className="onboarding-art" aria-hidden="true" />
    </main>
  );
}
