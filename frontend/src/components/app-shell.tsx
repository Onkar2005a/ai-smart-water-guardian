import {
  Activity, Bell, ChartNoAxesColumnIncreasing, CircleHelp, Droplets, Factory, FlaskConical,
  House, LogOut, Menu, Moon, PanelLeftClose, Search, Settings2, Sparkles, Sun, Waves, X,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { Button } from './ui/primitives';
import { Brand } from './brand';
import { useAuthStore } from '../state/auth-store';
import { useUiStore } from '../state/ui-store';
import { useToast } from './toast-provider';
import { waterGuardianApi } from '../api/water-guardian';
import { useSiteStore } from '../state/site-store';

const navigation = [
  { label: 'Overview', path: '/overview', icon: House },
  { label: 'Live monitoring', path: '/monitoring', icon: Activity },
  { label: 'AI predictions', path: '/predictions', icon: Sparkles },
  { label: 'Purification', path: '/purification', icon: FlaskConical },
  { label: 'Reports', path: '/reports', icon: ChartNoAxesColumnIncreasing },
  { label: 'Alerts', path: '/alerts', icon: Bell },
  { label: 'Devices', path: '/devices', icon: Waves },
  { label: 'Settings', path: '/settings', icon: Settings2 },
];

function initials(name: string): string {
  return name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]?.toUpperCase() || '').join('') || 'WG';
}

export function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [search, setSearch] = useState('');
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const user = useAuthStore((state) => state.user);
  const refreshUser = useAuthStore((state) => state.refreshUser);
  const onboarding = useAuthStore((state) => state.onboarding);
  const signOut = useAuthStore((state) => state.signOut);
  const navigate = useNavigate();
  const location = useLocation();
  const { pushToast } = useToast();
  const theme = useUiStore((state) => state.theme);
  const toggleTheme = useUiStore((state) => state.toggleTheme);
  const collapsed = useUiStore((state) => state.sidebarCollapsed);
  const toggleSidebar = useUiStore((state) => state.toggleSidebar);
  const selectedSiteId = useSiteStore((state) => state.selectedSiteId);
  const selectSite = useSiteStore((state) => state.selectSite);
  const sites = useQuery({ queryKey: ['sites'], queryFn: waterGuardianApi.sites, staleTime: 30_000 });
  const selectedSite = sites.data?.find((site) => site.id === selectedSiteId) || null;
  const notifications = useQuery({
    queryKey: ['notifications', selectedSiteId, true],
    queryFn: () => waterGuardianApi.notifications(selectedSiteId || '', true),
    enabled: Boolean(selectedSiteId),
    refetchInterval: 60_000,
  });
  const selectedRole = user?.site_roles.find((membership) => membership.site_id === selectedSiteId)?.role_code;
  const unreadCount = notifications.data?.length ?? 0;
  useEffect(() => {
    if (!sites.isSuccess) return;
    if (selectedSiteId && sites.data.some((site) => site.id === selectedSiteId)) return;
    selectSite(sites.data[0]?.id || null);
  }, [sites.data, sites.isSuccess, selectedSiteId, selectSite]);
  useEffect(() => {
    if (sites.isSuccess) void refreshUser().catch(() => undefined);
  }, [sites.dataUpdatedAt, sites.isSuccess, refreshUser]);
  useEffect(() => { setMobileOpen(false); }, [location.pathname]);
  useEffect(() => {
    const handleShortcut = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener('keydown', handleShortcut);
    return () => window.removeEventListener('keydown', handleShortcut);
  }, []);
  useEffect(() => {
    if (!mobileOpen) return;
    document.querySelector<HTMLElement>('#primary-navigation a')?.focus();
    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setMobileOpen(false);
        requestAnimationFrame(() => menuButtonRef.current?.focus());
      }
    };
    window.addEventListener('keydown', handleEscape);
    return () => window.removeEventListener('keydown', handleEscape);
  }, [mobileOpen]);

  function closeMobileMenu() {
    setMobileOpen(false);
    requestAnimationFrame(() => menuButtonRef.current?.focus());
  }
  const results = useMemo(() => {
    const query = search.trim().toLowerCase();
    return query ? navigation.filter((item) => item.label.toLowerCase().includes(query)) : [];
  }, [search]);

  async function handleSignOut() {
    try {
      await signOut();
      navigate('/login', { replace: true });
    } catch {
      pushToast({ kind: 'error', title: 'Sign out could not be confirmed', description: 'Your local session has been cleared. Close this browser if it is shared.' });
      navigate('/login', { replace: true });
    }
  }

  const menu = (
    <nav className="sidebar__nav" id="primary-navigation" aria-label="Main navigation">
      {navigation.map(({ label, path, icon: Icon }, index) => (
        <div key={path} className={index === 5 ? 'sidebar__group sidebar__group--after' : 'sidebar__group'}>
          <NavLink
            className={({ isActive }) => `nav-item${isActive ? ' nav-item--active' : ''}`}
            to={path}
            onClick={closeMobileMenu}
            title={collapsed ? label : undefined}
          >
            <Icon size={20} strokeWidth={1.7} aria-hidden="true" />
            <span className="nav-item__label">{label}</span>
          </NavLink>
        </div>
      ))}
    </nav>
  );

  return (
    <div className={`app-frame${collapsed ? ' app-frame--collapsed' : ''}`}>
      <aside className={`sidebar${mobileOpen ? ' sidebar--open' : ''}${collapsed ? ' sidebar--collapsed' : ''}`} aria-label="Application sidebar">
        <div className="sidebar__top">
          <Brand compact={collapsed} light />
          {collapsed && <span className="sr-only">AI Smart Water Guardian</span>}
        </div>
        {menu}
        <div className="sidebar__bottom">
          <div className="sidebar__support"><CircleHelp size={17} aria-hidden="true" /><span>Water monitoring workspace</span></div>
          <NavStatusLabel usageType={onboarding?.usage_type} />
        </div>
      </aside>
      {mobileOpen && <button type="button" className="sidebar__scrim" aria-label="Close navigation" onClick={closeMobileMenu} />}

      <div className="main-column" inert={mobileOpen}>
        <a className="skip-link" href="#main-content">Skip to main content</a>
        <header className="topbar">
          <div className="topbar__leading">
            <button ref={menuButtonRef} type="button" className="icon-button topbar__menu" aria-label={mobileOpen ? 'Close navigation' : 'Open navigation'} aria-controls="primary-navigation" aria-expanded={mobileOpen} onClick={() => setMobileOpen((open) => !open)}>
              {mobileOpen ? <X size={21} /> : <Menu size={21} />}
            </button>
            <button type="button" className="icon-button topbar__collapse" aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} onClick={toggleSidebar}>
              <PanelLeftClose size={19} />
            </button>
            <div className="topbar-search">
              <Search size={18} aria-hidden="true" />
              <input ref={searchInputRef} aria-label="Search sections" placeholder="Search sections" value={search} onChange={(event) => setSearch(event.target.value)} onKeyDown={(event) => {
                if (event.key === 'Escape') setSearch('');
                if (event.key === 'Enter' && results[0]) { navigate(results[0].path); setSearch(''); }
              }} />
              <span className="search-shortcut" aria-hidden="true">Ctrl K</span>
              {results.length > 0 && (
              <div className="search-results" aria-label="Matching sections">
                  {results.map((item) => <Link key={item.path} to={item.path} onClick={() => setSearch('')}>{item.label}</Link>)}
                </div>
              )}
            </div>
          </div>
          <label className="topbar-site-picker">
            <span className="sr-only">Active site</span>
            <Factory size={15} aria-hidden="true" />
            <select
              aria-label="Active site"
              value={selectedSiteId || ''}
              onChange={(event) => selectSite(event.target.value || null)}
              disabled={!sites.data?.length}
            >
              {sites.data?.length ? sites.data.map((site) => (
                <option key={site.id} value={site.id}>{site.name} · {site.site_type === 'industrial' ? 'Industrial' : 'Domestic'}</option>
              )) : <option value="">{sites.isLoading ? 'Loading sites…' : 'No site assigned'}</option>}
            </select>
          </label>
          <div className="topbar__actions">
            <button type="button" className="icon-button topbar__theme" aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`} onClick={toggleTheme}>
              {theme === 'light' ? <Moon size={18} /> : <Sun size={18} />}
            </button>
            <Link className="icon-button topbar__notifications" aria-label={unreadCount ? `View alerts, ${unreadCount} unread notifications` : 'View alerts'} to="/alerts"><Bell size={19} />{Boolean(unreadCount) && <span className="notification-badge">{unreadCount}</span>}</Link>
            <span className="topbar__divider" aria-hidden="true" />
            <div className="user-chip">
              <span className="user-chip__avatar" aria-hidden="true">{initials(user?.display_name || '')}</span>
              <span className="user-chip__text"><strong>{user?.display_name || 'Account'}</strong><small>{user?.global_roles.includes('admin') ? 'System administrator' : selectedRole || (selectedSite ? 'No site role' : 'No site access')}</small></span>
            </div>
            <Button className="topbar__logout" variant="quiet" size="small" onClick={() => void handleSignOut()}><LogOut size={16} aria-hidden="true" /><span>Sign out</span></Button>
          </div>
        </header>
        <main id="main-content" className="main-content">
          <Outlet />
        </main>
        <footer className="app-footer"><span>AI Smart Water Guardian</span><span>Observations and records · No water-safety certification</span></footer>
      </div>
    </div>
  );
}

export function NavStatusLabel({ usageType }: { usageType?: 'domestic' | 'industrial' }) {
  const Icon = usageType === 'industrial' ? Factory : Droplets;
  const label = usageType === 'industrial' ? 'Industrial workspace' : usageType === 'domestic' ? 'Domestic workspace' : 'Workspace';
  return <span className="nav-status"><Icon size={15} aria-hidden="true" />{label}</span>;
}
