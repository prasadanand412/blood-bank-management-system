// API base URL. Local dev defaults to the FastAPI server; deployments
// (e.g. Vercel) set VITE_API_V1_BASE_URL=/api/v1 for same-origin calls.
export const API_V1_BASE = (
  import.meta.env.VITE_API_V1_BASE_URL || "http://127.0.0.1:8000/api/v1"
).replace(/\/$/, "")
