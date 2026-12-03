/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_PROXY?: string;
  readonly VITE_PUBLIC_WEB_URL?: string;
  readonly VITE_SALON_PHONE?: string;
  readonly VITE_SALON_ADDRESS?: string;
  readonly VITE_SALON_MAP_URL?: string;
  readonly VITE_SALON_HOURS?: string;
  readonly VITE_CURRENCY?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

interface NetworkInformation extends EventTarget {
  readonly saveData?: boolean;
  readonly effectiveType?: string;
}

interface Navigator {
  readonly connection?: NetworkInformation;
}
