const BASE = "/api";

let token = localStorage.getItem("farraz_token") || "";

export function setToken(t: string) {
  token = t;
  if (t) localStorage.setItem("farraz_token", t);
  else localStorage.removeItem("farraz_token");
}
export function getToken() { return token; }

async function req(path: string, opts: RequestInit = {}) {
  const headers: any = { ...(opts.headers || {}) };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(BASE + path, { ...opts, headers });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try { msg = (await res.json()).detail || msg; } catch {}
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  register: (email: string, password: string, name: string) =>
    req("/auth/register", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, password, display_name: name }) }),
  login: (email: string, password: string) =>
    req("/auth/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, password }) }),
  config: () => req("/config"),
  classify: (file: File, regionId?: number) => {
    const fd = new FormData();
    fd.append("file", file);
    if (regionId) fd.append("region_id", String(regionId));
    return req("/classify", { method: "POST", body: fd });
  },
  history: () => req("/history"),
  trace: (id: number) => req(`/trace/${id}`),
  feedback: (recommendation_id: number, rating: number, comment: string) =>
    req("/feedback", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ recommendation_id, rating, comment }) }),
  adminOverview: () => req("/admin/overview"),
  adminRules: () => req("/admin/rules"),
  adminCategories: () => req("/admin/categories"),
  adminRegions: () => req("/admin/regions"),
  adminSources: () => req("/admin/sources"),
  adminFlags: () => req("/admin/flags"),
  toggleRule: (id: number) => req(`/admin/rules/${id}/toggle`, { method: "PUT" }),
  toggleCategory: (id: number) => req(`/admin/categories/${id}/toggle`, { method: "PUT" }),
  addRule: (body: any) => req("/admin/rules", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  addCategory: (body: any) => req("/admin/categories", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  addRegion: (body: any) => req("/admin/regions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  addSource: (body: any) => req("/admin/sources", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
};

export const communityApi = {
  units: () => req("/community/units"),
  requests: () => req("/community/requests"),
  addRequest: (body: object) => communityWrite("/community/requests", "POST", body),
  updateRequest: (id: number, status: string) => communityWrite(`/community/requests/${id}`, "PATCH", { status }),
  saveUnit: (body: object, id: number | null) => id === null
    ? communityWrite("/community/units", "POST", body) : communityWrite(`/community/units/${id}`, "PUT", body),
  listings: () => req("/community/listings"),
  addListing: (body: object) => communityWrite("/community/listings", "POST", body),
  closeListing: (id: number) => req(`/community/listings/${id}/close`, { method: "PATCH" }),
};

function communityWrite(path: string, method: string, body: object) {
  return req(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}
