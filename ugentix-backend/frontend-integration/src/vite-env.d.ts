/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_AUTH_MODE?: 'mock' | 'real';
  readonly VITE_DATA_MODE?: 'mock' | 'real';
}
interface ImportMeta { readonly env: ImportMetaEnv }
