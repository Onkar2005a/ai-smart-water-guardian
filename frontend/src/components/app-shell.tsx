import {loadBadge} from '../api/badge';
import {
  Bell, History, ChevronDown, Droplets, Factory, Cpu,
  House, LogOut, Menu, Moon, PanelLeftClose, Search, Settings2, Sparkles, Sun, Waves, X,
} from 'lucide-react';
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import '../styles/customer.css';
import { Brand } from './brand';
import { useAuthStore } from '../state/auth-store';
import { useUiStore } from '../state/ui-store';
import { useToast } from './toast-provider';
import { waterGuardianApi } from '../api/water-guardian';
import { useSiteStore } from '../state/site-store';

export const navigation = [
  { label: 'Home', path: '/overview', icon: House },
  { label: 'Water Quality', path: '/monitoring', icon: Droplets },
  { label: 'Purification', path: '/purification', icon: Waves },
  { label: 'Smart Insights', path: '/predictions', icon: Sparkles },
  { label: 'My Devices', path: '/devices', icon: Cpu },
  { label: 'History', path: '/reports', icon: History },
];
const searchable = [...navigation, {label:'Notifications',path:'/alerts'}, {label:'Settings',path:'/settings'}];

function initials(name: string): string {
  return name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]?.toUpperCase() || '').join('') || 'WG';
}

export function AppShell() {
  const {pathname}=useLocation();
  const [offline,setOffline]=useState(!navigator.onLine);
  useLayoutEffect(()=>{
    document.scrollingElement?.scrollTo?.({top:0,behavior:'instant'});
  },[pathname]);
  useEffect(()=>{
    const update=()=>setOffline(!navigator.onLine);
    window.addEventListener('offline',update);
    window.addEventListener('online',update);
    return ()=>{window.removeEventListener('offline',update);window.removeEventListener('online',update);};
  },[]);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [search, setSearch] = useState('');
  const opener = useRef<HTMLButtonElement | null>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const user = useAuthStore((state) => state.user);
  const refreshUser = useAuthStore((state) => state.refreshUser);
  const [accountOpen, setAccountOpen] = useState(false);
  const accountRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    function closeOutside(e: Event) {
      if (!(e.target instanceof Node)) return;
      if (!accountRef.current?.contains(e.target)) setAccountOpen(false);
      if (!searchInputRef.current?.parentElement?.contains(e.target)) setSearch('');
    }
    function escape(e: KeyboardEvent) {
      if (e.key === 'Escape' && accountOpen) {
        setAccountOpen(false);
        accountRef.current?.querySelector('button')?.focus();
      }
    }
    document.addEventListener('pointerdown',closeOutside);
    document.addEventListener('focusin',closeOutside);
    document.addEventListener('keydown',escape);
    return () => {
      document.removeEventListener('pointerdown',closeOutside);
      document.removeEventListener('focusin',closeOutside);
      document.removeEventListener('keydown',escape);
    };
  }, [accountOpen]);
  const signOut = useAuthStore((state) => state.signOut);
  const navigate = useNavigate();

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
  const badge=useQuery({queryKey:['show-unread',user?.id],queryFn:loadBadge,enabled:!!user?.id,staleTime:300000});
  const unreadCount = badge.data===false?0:notifications.data?.length ?? 0;
  useEffect(() => {
    if (!sites.isSuccess) return;
    if (selectedSiteId && sites.data.some((site) => site.id === selectedSiteId)) return;
    selectSite(sites.data[0]?.id || null);
  }, [sites.data, sites.isSuccess, selectedSiteId, selectSite]);
  useEffect(() => {
    if (sites.isSuccess) void refreshUser().catch(() => undefined);
  }, [sites.dataUpdatedAt, sites.isSuccess, refreshUser]);
  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 1024px)');
    const close = () => { if (desktop.matches) setMobileOpen(false); };
    desktop.addEventListener('change', close);
    return () => desktop.removeEventListener('change', close);
  }, []);
  useEffect(() => {
    const handleShortcut = (event: KeyboardEvent) => {
      if (searchInputRef.current?.offsetWidth && (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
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
        requestAnimationFrame(() => (opener.current ?? menuButtonRef.current)?.focus());
      }
    };
    window.addEventListener('keydown', handleEscape);
    return () => window.removeEventListener('keydown', handleEscape);
  }, [mobileOpen]);

  function closeMobileMenu() {
    setMobileOpen(false);
    requestAnimationFrame(() => (opener.current ?? menuButtonRef.current)?.focus());
  }
  const results = useMemo(() => {
    const query = search.trim().toLowerCase();
    return query ? searchable.filter((item) => item.label.toLowerCase().includes(query)) : [];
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
        <div key={path} className={index === 4 ? 'sidebar__group sidebar__group--after' : 'sidebar__group'}>
          <NavLink
            className={({ isActive }) => `nav-item${isActive ? ' nav-item--active' : ''}`}
            aria-label={label}
            to={path}
            onClick={() => { if (mobileOpen) closeMobileMenu(); }}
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
        <svg className="tide" viewBox="0 0 260 150" aria-hidden="true">
          {Array.from({length:32},(_,i)=><path key={i} d={`M-5 ${35+i*2.3} C80 ${65+i*.6} 124 ${142-i*2.6} 268 ${81-i*1.8}`} />)}
        </svg>
        <div className="sidebar__bottom">
          <NavStatusLabel usageType={selectedSite?.site_type} />
        </div>
      </aside>
      {mobileOpen && <button type="button" className="sidebar__scrim" aria-label="Close navigation" onClick={closeMobileMenu} />}

      <div className="main-column" inert={mobileOpen}>
        <a className="skip-link" href="#main-content">Skip to main content</a>
        <header className="topbar">
          <div className="topbar__leading">
            <button ref={menuButtonRef} type="button" className="icon-button topbar__menu" aria-label={mobileOpen ? 'Close navigation' : 'Open navigation'} aria-controls="primary-navigation" aria-expanded={mobileOpen} onClick={e=>{opener.current=e.currentTarget;setMobileOpen(open=>!open);}}>
              {mobileOpen ? <X size={21} /> : <Menu size={21} />}
            </button>
            <button type="button" className="icon-button topbar__collapse" aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} onClick={toggleSidebar}>
              <PanelLeftClose size={19} />
            </button>
            <div className="topbar-search">
              <Search size={18} aria-hidden="true" />
              <input ref={searchInputRef} aria-label="Search sections" placeholder="Search Water Guardian" value={search} onChange={(event) => setSearch(event.target.value)} onKeyDown={(event) => {
                if (event.key === 'Escape') setSearch('');
                if (event.key === 'Enter' && results[0]) { navigate(results[0].path); setSearch(''); }
              }} />
              <span className="search-shortcut" aria-hidden="true">Ctrl K</span>
              {search.trim() && !results.length && <div className="search-results search-empty" role="status">No matching pages</div>}
              {results.length > 0 && (
              <div className="search-results" aria-label="Matching sections">
                  {results.map((item) => <Link key={item.path} to={item.path} onClick={() => setSearch('')}>{item.label}</Link>)}
                </div>
              )}
            </div>
          </div>
          <label className="topbar-site-picker">
            <span className="sr-only">Active site</span>
            {selectedSite?.site_type==='industrial'? <Factory size={17} aria-hidden />:<House size={17} aria-hidden />}
            <select
              aria-label="Active site"
              value={selectedSiteId || ''}
              onChange={(event) => selectSite(event.target.value || null)}
              disabled={!sites.data?.length}
            >
              {sites.data?.length ? sites.data.map((site) => (
                <option key={site.id} value={site.id}>{site.name}</option>
              )) : <option value="">{sites.isLoading ? 'Loading sites…' : 'No site assigned'}</option>}
            </select>
          </label>
          <div className="topbar__actions">
            <button type="button" className="icon-button topbar__theme" aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`} onClick={toggleTheme}>
              {theme === 'light' ? <Moon size={18} /> : <Sun size={18} />}
            </button>
            <Link className="icon-button topbar__notifications" aria-label={unreadCount ? `Notifications, ${unreadCount} unread notifications` : 'Notifications'} to="/alerts"><Bell size={19} />{Boolean(unreadCount) && <span className="notification-badge">{unreadCount}</span>}</Link>
            <span className="topbar__divider" aria-hidden="true" />
            <div className="account" ref={accountRef}>
            <button type="button" className="user-chip" aria-label="Account menu" aria-expanded={accountOpen} onClick={()=>setAccountOpen(!accountOpen)}>
              <span className="user-chip__avatar" aria-hidden="true">{initials(user?.display_name || '')}</span>
              <span className="user-chip__text"><strong>{user?.display_name || 'Account'}</strong><small>{user?.global_roles.includes('admin') ? 'System administrator' : selectedRole || (selectedSite ? 'No site role' : 'No site access')}</small></span>
              <ChevronDown size={15} aria-hidden />
            </button>
            {accountOpen && <div className="account-options">
              {user?.global_roles.includes('admin') && <Link to="/technical" onClick={()=>setAccountOpen(false)}><Settings2 size={18}/>Administration</Link>}
              <Link to="/settings" onClick={()=>setAccountOpen(false)}><Settings2 size={18}/>Account settings</Link>
              <button type="button" onClick={()=>void handleSignOut()}><LogOut size={18}/>Sign out</button>
            </div>}
            </div>
          </div>
        </header>
        <main id="main-content" className="main-content" tabIndex={-1}>
          {offline&&<p role="status" className="connection-warning">You’re offline. Saved readings may be out of date. We’ll check again when you reconnect.</p>}
          <Outlet key={selectedSiteId} />
        </main>
        <nav className="quick-nav" aria-label="Quick navigation">
          {navigation.slice(0,3).map(({path,label,icon:Icon})=><NavLink key={path} to={path}><Icon size={20}/>{label}</NavLink>)}
          <button type="button" onClick={e=>{opener.current=e.currentTarget;setMobileOpen(true);}} aria-expanded={mobileOpen} aria-controls="primary-navigation"><Menu size={20}/>More</button>
        </nav>
        <footer className="app-footer"><span>AI Smart Water Guardian</span><span>Sensor readings alone cannot confirm drinking water safety.</span></footer>
      </div>
    </div>
  );
}

export function NavStatusLabel({ usageType }: { usageType?: 'domestic' | 'industrial' }) {
  const Icon = usageType === 'industrial' ? Factory : Droplets;
  const label = usageType === 'industrial' ? 'Industrial site' : usageType === 'domestic' ? 'Home monitoring' : 'Workspace';
  return <span className="nav-status"><Icon size={15} aria-hidden="true" />{label}</span>;
}
