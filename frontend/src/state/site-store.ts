import { create } from 'zustand';

type SiteState = {
  selectedSiteId: string | null;
  selectSite: (siteId: string | null) => void;
};

export const useSiteStore = create<SiteState>((set) => ({
  selectedSiteId: null,
  selectSite: (selectedSiteId) => set({ selectedSiteId }),
}));
