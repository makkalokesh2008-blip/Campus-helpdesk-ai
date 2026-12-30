/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_AUTH_API_URL?: string
  readonly VITE_MODULE1_API_URL?: string
  readonly VITE_MODULE2_API_URL?: string
  readonly VITE_MODULE3_API_URL?: string
  readonly VITE_MODULE4_API_URL?: string
  readonly VITE_SHOW_DEMO_HINTS?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
