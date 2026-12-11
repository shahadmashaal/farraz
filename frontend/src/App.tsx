import { ArrowUpRight, Camera, CircleHelp, Clock3, Globe2, HandHeart, LogOut, MapPin, ScanLine, ShieldCheck, Sofa, UploadCloud } from "lucide-react";
import { Services, Marketplace } from "./Community";
import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { api, setToken, getToken } from "./api";
import { t, statusLabel, Lang } from "./i18n";

type Result = {
  recommendation_id: number; outcome_type: string; label: string; confidence: number;
  category_en?: string; category_ar?: string; recommendation_en: string; recommendation_ar: string;
  explanation_en: string; explanation_ar: string; image_id: number; created_at?: string;
  source?: { publisher: string; title: string; url: string; last_verified_date: string } | null;
  scope?: string | null; acceptance_status?: string | null; reason_code?: string;
};

function Stars({ value, onChange }: { value: number; onChange: (n: number) => void }) {
  return <div className="stars">{[1, 2, 3, 4, 5].map(n =>
    <button type="button" key={n} className={"star" + (n <= value ? " on" : "")}
      aria-label={`${n} / 5`} aria-pressed={value === n} onClick={() => onChange(n)}>★</button>)}</div>;
}

function ResultCard({ lang, r, onFeedback }: { lang: Lang; r: Result; onFeedback?: () => void }) {
  const [trace, setTrace] = useState<any[] | null>(null);
  const [rating, setRating] = useState(0);
  const [comment, setComment] = useState("");
  const [sent, setSent] = useState(false);
  const [traceBusy, setTraceBusy] = useState(false);
  const [feedbackBusy, setFeedbackBusy] = useState(false);
  const [traceError, setTraceError] = useState(false);
  const [feedbackError, setFeedbackError] = useState(false);
  const [copyStatus, setCopyStatus] = useState<"copied" | "error" | null>(null);
  const L = (en?: string | null, ar?: string | null) => (lang === "ar" ? (ar || en || "") : (en || ar || ""));
  const recommendation = L(r.recommendation_en, r.recommendation_ar);
  const badgeClass = r.outcome_type;
  const toggleTrace = async () => {
    if (trace) { setTrace(null); return; }
    setTraceBusy(true);
    setTraceError(false);
    try { setTrace(await api.trace(r.recommendation_id)); }
    catch { setTraceError(true); }
    finally { setTraceBusy(false); }
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(recommendation); setCopyStatus("copied"); }
    catch { setCopyStatus("error"); }
  };
  const submitFeedback = async () => {
    if (!rating || feedbackBusy) return;
    setFeedbackBusy(true);
    setFeedbackError(false);
    try { await api.feedback(r.recommendation_id, rating, comment); setSent(true); onFeedback?.(); }
    catch { setFeedbackError(true); }
    finally { setFeedbackBusy(false); }
  };
  const badgeText = r.outcome_type === "verified" ? t(lang, "verifiedBadge")
    : r.outcome_type === "fallback_a" ? t(lang, "fallbackA")
    : r.outcome_type === "fallback_b" ? t(lang, "fallbackB") : t(lang, "fallbackC");
  return (
    <div className="card result-card">
      <div className="result-head">
        <span className={`badge ${badgeClass}`}>{r.outcome_type === "verified" ? "✓" : "⚠"} {badgeText}</span>
        {r.scope && <span className={"pill" + (r.scope === "local" ? " local" : "")}>{r.scope === "local" ? t(lang, "scopeLocal") : t(lang, "scopeGeneral")}</span>}
      </div>
      {r.outcome_type !== "fallback_a" && <>
        <div className="section">
          <h3>{t(lang, "category")}</h3>
          <div className="catname">{L(r.category_en, r.category_ar)}</div>
          {r.acceptance_status && <div className="small">{statusLabel(lang, r.acceptance_status)}</div>}
          <h3 style={{ marginTop: 12 }}>{t(lang, "confidence")}</h3>
          <div className="confbar"><div style={{ width: `${Math.round(r.confidence * 100)}%` }} /></div>
          <div className="confnum">{Math.round(r.confidence * 1000) / 10}%</div>
        </div>
      </>}
      <div className="section recommendation">
        <h3>{t(lang, "recommendation")}</h3>
        <p>{recommendation}</p>
        {recommendation && <button className="btn secondary compact" onClick={copy}>{t(lang, "copyRecommendation")}</button>}
        {copyStatus && <span className="copy-status small" role="status">{t(lang, copyStatus)}</span>}
      </div>
      {(r.explanation_en || r.explanation_ar) && <div className="section">
        <h3>{t(lang, "explanation")}</h3>
        <p className="small">{L(r.explanation_en, r.explanation_ar)}</p>
      </div>}
      {r.source && <div className="section">
        <h3>{t(lang, "source")}</h3>
        <div className="small">{r.source.publisher} — {r.source.title}</div>
        <a className="srclink small" href={r.source.url} target="_blank" rel="noreferrer">{r.source.url}</a>
        <div className="small">{t(lang, "verifiedOn")}: {r.source.last_verified_date}</div>
      </div>}
      <div className="section">
        <button className="btn secondary trace-toggle" aria-expanded={!!trace} disabled={traceBusy} onClick={toggleTrace}>
          {t(lang, traceBusy ? "loading" : "agentTrace")} <span aria-hidden="true">{trace ? "−" : "+"}</span>
        </button>
        {traceError && <p className="err" role="alert">{t(lang, "error")}</p>}
        {trace && <div className="trace">{trace.map((x, i) =>
          <div key={i} className="trace-item">
            <span className="agent">{x.agent}</span>
            <span className="decision">{x.decision}</span>
            <span className="small">{x.detail}</span>
          </div>)}</div>}
      </div>
      {onFeedback && <div className="section">
        <h3>{t(lang, "feedbackQ")}</h3>
        {sent ? <p className="small">{t(lang, "feedbackSent")}</p> : <>
          <Stars value={rating} onChange={setRating} />
          <textarea aria-label={t(lang, "comment")} placeholder={t(lang, "comment")} rows={2} value={comment} onChange={e => setComment(e.target.value)} />
          {feedbackError && <p className="err" role="alert">{t(lang, "error")}</p>}
          <button className="btn" disabled={!rating || feedbackBusy} onClick={submitFeedback}>{t(lang, feedbackBusy ? "loading" : "sendFeedback")}</button>
        </>}
      </div>}
    </div>
  );
}

function AuthView({ lang, onAuth }: { lang: Lang; onAuth: (role: string, name: string) => void }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    setErr("");
    setBusy(true);
    try {
      const r = mode === "login" ? await api.login(email.trim(), password) : await api.register(email.trim(), password, name);
      setToken(r.token);
      onAuth(r.role, r.name);
    } catch (e: any) { setErr(e.message || t(lang, "error")); }
    finally { setBusy(false); }
  };
  return <main className="page auth-page">
    <section className="auth-hero">
      <div className="hero-art" aria-hidden="true" />
      <div className="hero-text">
        <h1>{t(lang, "heroTitle")}</h1>
        <p>{t(lang, "heroCopy")}</p>
      </div>
    </section>
    <form className="card auth-card" onSubmit={submit}>
      <img className="logo auth-form-logo" src="/farraz-mark.png" width={48} height={48} alt="" />
      <h2>{t(lang, mode === "login" ? "login" : "register")}</h2>
      {mode === "register" && <><label htmlFor="auth-name">{t(lang, "name")}</label><input id="auth-name" autoComplete="name" value={name} onChange={e => setName(e.target.value)} /></>}
      <label htmlFor="auth-email">{t(lang, "email")}</label>
      <input id="auth-email" type="email" dir="ltr" autoComplete="username" required value={email} onChange={e => setEmail(e.target.value)} />
      <label htmlFor="auth-password">{t(lang, "password")}</label>
      <div className="password-field">
        <input id="auth-password" type={showPassword ? "text" : "password"} autoComplete={mode === "login" ? "current-password" : "new-password"} required value={password} onChange={e => setPassword(e.target.value)} />
        <button type="button" className="link" aria-controls="auth-password" onClick={() => setShowPassword(!showPassword)}>{t(lang, showPassword ? "hidePassword" : "showPassword")}</button>
      </div>
      {err && <div className="err" role="alert">{err}</div>}
      <button className="btn" type="submit" disabled={busy}>{t(lang, busy ? "loading" : mode === "login" ? "login" : "register")}</button>
      <button type="button" className="link" disabled={busy} onClick={() => { setMode(mode === "login" ? "register" : "login"); setErr(""); setShowPassword(false); }}>
        {t(lang, mode === "login" ? "needAccount" : "haveAccount")}
      </button>
    </form>
  </main>;
}

function ClassifyView({ lang, config, navigate }: { lang: Lang; config: any; navigate: (view: string) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [regionId, setRegionId] = useState<number | undefined>();
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Result | null>(null);
  const [err, setErr] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);
  const camRef = useRef<HTMLInputElement>(null);
  const resultRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!file) { setPreview(""); return; }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  useEffect(() => {
    if (result) resultRef.current?.focus();
  }, [result]);
  const pick = (f?: File) => {
    if (!f || busy) return;
    setErr("");
    if (!["image/jpeg", "image/png", "image/webp"].includes(f.type)) { setErr(t(lang, "invalidImage")); return; }
    if (f.size > 10 * 1024 * 1024) { setErr(t(lang, "largeImage")); return; }
    setFile(f);
    setResult(null);
  };
  const go = async () => {
    if (!file || busy) return;
    setBusy(true);
    setErr("");
    try { setResult(await api.classify(file, regionId)); }
    catch (e: any) { setErr(e.message || t(lang, "error")); }
    finally { setBusy(false); }
  };
  const handleInput = (event: React.ChangeEvent<HTMLInputElement>) => {
    pick(event.currentTarget.files?.[0]);
    event.currentTarget.value = "";
  };
  return <main className="page workspace">
    <section className="workspace-heading classify-hero">
      <div className="classify-art" aria-hidden="true" />
      <div className="classify-intro">
        <div className="hero-icon" aria-hidden="true"><ScanLine size={26} strokeWidth={1.65} /></div>
        <h1>{t(lang, "uploadTitle")}</h1>
        <p>{lang === "ar" ? "تعرّف على نوع النفايات واعرف كيف تفرزها وفق إرشادات إعادة التدوير." : "Identify waste and learn how to sort it with recycling guidance."}</p>
      </div>
    </section>
    <div className="classify-grid">
    <div className="card upload-card">
      <div className="upload-heading">
        <span className="feature-icon" aria-hidden="true"><Camera size={23} strokeWidth={1.7} /></span>
        <div><h2>{lang === "ar" ? "إضافة صورة" : "Add a photo"}</h2><p className="small">{t(lang, "uploadHint")}</p></div>
      </div>
      <button type="button" className={"dropzone" + (busy ? " scanning" : "")} disabled={busy} onClick={() => fileRef.current?.click()}
        onDragOver={e => { e.preventDefault(); e.currentTarget.classList.add("over"); }}
        onDragLeave={e => e.currentTarget.classList.remove("over")}
        onDrop={e => { e.preventDefault(); e.currentTarget.classList.remove("over"); pick(e.dataTransfer.files?.[0]); }}>
        {file && preview ? <img className="preview" src={preview} alt={t(lang, "uploadPreview")} /> : <span className="upload-icon" aria-hidden="true"><UploadCloud size={32} strokeWidth={1.55} /></span>}
        <strong>{t(lang, "chooseImage")}</strong>
        <span className="small">{file ? file.name : t(lang, "dragImage")}</span>
        {!file && <span className="file-formats">{t(lang, "fileFormats")}</span>}
      </button>
      <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={handleInput} />
      <input ref={camRef} type="file" accept="image/*" capture="environment" hidden onChange={handleInput} />
      <div className="filerow">
        <button className="btn secondary compact" disabled={busy} onClick={() => camRef.current?.click()}><Camera size={17} aria-hidden="true" />{t(lang, "takePhoto")}</button>
        {file && <button className="link" disabled={busy} onClick={() => { setFile(null); setResult(null); setErr(""); }}>{t(lang, "removeImage")}</button>}
      </div>
      <label htmlFor="region">{t(lang, "region")}</label>
      <select id="region" disabled={busy} value={regionId ?? ""} onChange={e => { setRegionId(e.target.value ? Number(e.target.value) : undefined); setResult(null); }}>
        <option value="">{t(lang, "general")}</option>
        {config.regions.map((r: any) => <option key={r.id} value={r.id}>{lang === "ar" ? r.ar : r.en}</option>)}
      </select>
      {err && <div className="err" role="alert">{err}</div>}
      <button className="btn classify-button" disabled={!file || busy} onClick={go}>
        {busy && <span className="spinner" aria-hidden="true" />}
        {t(lang, busy ? "classifying" : "classifyBtn")}
      </button>
      {busy && <span className="visually-hidden" role="status">{t(lang, "classifying")}</span>}
    </div>
    <aside className="classify-aside">
      <section className="card tips-card">
        <span className="feature-icon" aria-hidden="true"><CircleHelp size={22} strokeWidth={1.7} /></span>
        <h2>{lang === "ar" ? "لصورة أوضح" : "For a clearer photo"}</h2>
        <ul>{(lang === "ar"
          ? ["ضع قطعة واحدة في إطار الصورة.", "استخدم إضاءة جيدة وخلفية بسيطة.", "أظهر المادة بوضوح وتجنب الانعكاس."]
          : ["Keep one item in the frame.", "Use good light and a plain background.", "Show the material clearly and avoid glare."]).map(tip => <li key={tip}>{tip}</li>)}</ul>
      </section>
      <button className="card shortcut-card" onClick={() => navigate("services")}>
        <span className="feature-icon" aria-hidden="true"><HandHeart size={22} strokeWidth={1.7} /></span>
        <span><strong>{lang === "ar" ? "الخدمات البيئية" : "Environmental services"}</strong><small>{lang === "ar" ? "طلبات الجمع وبلاغات التسرب" : "Pickup requests and spill reports"}</small></span>
        <ArrowUpRight size={18} className="shortcut-arrow" aria-hidden="true" />
      </button>
      <button className="card shortcut-card" onClick={() => navigate("market")}>
        <span className="feature-icon" aria-hidden="true"><Sofa size={22} strokeWidth={1.7} /></span>
        <span><strong>{lang === "ar" ? "سوق المستعمل" : "Secondhand marketplace"}</strong><small>{lang === "ar" ? "أثاث وأدوات للبيع أو التبرع" : "Furniture and goods for sale or donation"}</small></span>
        <ArrowUpRight size={18} className="shortcut-arrow" aria-hidden="true" />
      </button>
    </aside>
    </div>
    {result && <div ref={resultRef} className="result-anchor" tabIndex={-1}><ResultCard key={result.recommendation_id} lang={lang} r={result} onFeedback={() => {}} /></div>}
  </main>;
}

function HistoryView({ lang }: { lang: Lang }) {
  const [items, setItems] = useState<Result[] | null>(null);
  const [open, setOpen] = useState<Result | null>(null);
  const [query, setQuery] = useState("");
  const [error, setError] = useState(false);
  useEffect(() => { api.history().then(setItems).catch(() => setError(true)); }, []);
  const search = query.trim().toLowerCase();
  const matches = items?.filter(r => [r.category_ar, r.category_en, r.label, r.created_at?.slice(0, 10)]
    .some(value => value?.toLowerCase().includes(search)));
  if (open) return <main className="page">
    <button className="btn secondary history-back" onClick={() => setOpen(null)}>{t(lang, "backToHistory")}</button>
    <ResultCard lang={lang} r={open} />
  </main>;
  return <main className="page">
    <section className="workspace-heading"><h1>{t(lang, "history")}</h1></section>
    <div className="card">
      {!!items?.length && <>
        <label htmlFor="history-search">{t(lang, "searchHistory")}</label>
        <input className="history-search" id="history-search" type="search" value={query} onChange={e => setQuery(e.target.value)} />
      </>}
      {error && <p className="err" role="alert">{t(lang, "error")}</p>}
      {!items && !error && <p role="status">{t(lang, "loading")}</p>}
      {items && !items.length && <p className="hint">{t(lang, "noHistory")}</p>}
      {!!items?.length && !matches?.length && <p className="hint" role="status">{t(lang, "noMatches")}</p>}
      {matches?.map(r => <button type="button" key={r.recommendation_id} className="hist-item" onClick={() => setOpen(r)}>
        <img alt="" loading="lazy" src={`/api/images/${r.image_id}?t=${getToken()}`} onError={e => (e.currentTarget.style.visibility = "hidden")} />
        <span className="grow">
          <b>{lang === "ar" ? (r.category_ar || r.label) : (r.category_en || r.label)}</b>
          <span className="small history-date">{Math.round(r.confidence * 100)}% · {r.created_at?.slice(0, 10)}</span>
        </span>
        <span className={`badge ${r.outcome_type}`}>{t(lang, r.outcome_type === "verified" ? "verifiedBadge" : r.outcome_type === "fallback_a" ? "fallbackA" : r.outcome_type === "fallback_b" ? "fallbackB" : "fallbackC")}</span>
      </button>)}
    </div>
  </main>;
}

function AdminView({ lang }: { lang: Lang }) {
  const [tab, setTab] = useState("overview");
  const [ov, setOv] = useState<any>(null);
  const [rowsByTab, setRowsByTab] = useState<Record<string, any[]>>({});
  const rows = rowsByTab[tab] ?? [];
  const [cfg, setCfg] = useState<any>(null);
  const [form, setForm] = useState<any>({});
  const load = (tb: string) => {
    setTab(tb);
    if (tb === "overview") api.adminOverview().then(setOv);
    const fetchRows = {
      rules: api.adminRules, categories: api.adminCategories, regions: api.adminRegions,
      sources: api.adminSources, flags: api.adminFlags,
    }[tb];
    fetchRows?.().then(nextRows => setRowsByTab(previous => ({ ...previous, [tb]: nextRows })));
  };
  useEffect(() => { api.config().then(setCfg); load("overview"); }, []);
  const F = (k: string, label: string, type = "text") =>
    <><label>{label}</label><input type={type} value={form[k] ?? ""} onChange={e => setForm({ ...form, [k]: e.target.value })} /></>;
  const today = new Date().toISOString().slice(0, 10);
  return <div className="page"><div className="card">
    <h2>{t(lang, "admin")}</h2>
    <div style={{ display: "flex", gap: 8, flexWrap: "wrap", margin: "12px 0" }}>
      {["overview", "rules", "categories", "regions", "sources", "flags"].map(tb =>
        <button key={tb} className={"navbtn" + (tab === tb ? " active" : "")}
          style={{ background: tab === tb ? "var(--saudi-green)" : "#eef4f0", color: tab === tb ? "#fff" : "var(--saudi-green-dark)", border: "none" }}
          onClick={() => load(tb)}>{t(lang, tb as any)}</button>)}
    </div>
    {tab === "overview" && ov && <div className="stats">
      {[["users", ov.users], ["images", ov.images], ["recommendations", ov.recommendations],
        ["verified", ov.verified], ["fallbackA", ov.fallback_a], ["fallbackB", ov.fallback_b],
        ["fallbackC", ov.fallback_c], ["flags", ov.flagged]].map(([l, n]) =>
        <div key={String(l)} className="stat"><div className="n">{n}</div><div className="l">{l}</div></div>)}
    </div>}
    {tab === "rules" && <>
      <table><thead><tr><th>#</th><th>{t(lang, "categories")}</th><th>{t(lang, "regions")}</th><th>scope</th><th>status</th><th>{t(lang, "verifiedOn")}</th><th></th></tr></thead>
        <tbody>{rows.map((r: any) => <tr key={r.rule_id}>
          <td>{r.rule_id}</td><td>{lang === "ar" ? r.category_ar : r.category}</td><td>{r.region || "—"}</td>
          <td><span className={"pill" + (r.scope_level === "local" ? " local" : "")}>{r.scope_level}</span></td>
          <td>{statusLabel(lang, r.acceptance_status)}</td><td>{r.last_verified_date}</td>
          <td><button className={"pill" + (r.active ? "" : " off")} style={{ cursor: "pointer", border: "none" }}
            onClick={async () => { await api.toggleRule(r.rule_id); load("rules"); }}>{r.active ? t(lang, "active") : t(lang, "inactive")}</button></td>
        </tr>)}</tbody></table>
      <h3 style={{ marginTop: 18 }}>{t(lang, "addRule")}</h3>
      <label>{t(lang, "categories")}</label>
      <select onChange={e => setForm({ ...form, category_id: Number(e.target.value) })}>
        <option value="">—</option>
        {cfg?.categories.map((c: any) => <option key={c.id} value={c.id}>{c.en}</option>)}
      </select>
      <label>{t(lang, "regions")}</label>
      <select onChange={e => setForm({ ...form, region_id: e.target.value ? Number(e.target.value) : null, scope_level: e.target.value ? "local" : "general" })}>
        <option value="">{t(lang, "general")}</option>
        {cfg?.regions.map((r: any) => <option key={r.id} value={r.id}>{r.en}</option>)}
      </select>
      <label>{t(lang, "sources")}</label>
      <select onChange={e => setForm({ ...form, source_id: Number(e.target.value) })}>
        <option value="">—</option>
        {(rows.length ? [] : [])}
        <SourceOptions />
      </select>
      <label>status</label>
      <select onChange={e => setForm({ ...form, acceptance_status: e.target.value })}>
        {["recyclable", "recyclable_with_prep", "check_locally", "not_recyclable", "compost"].map(s => <option key={s} value={s}>{s}</option>)}
      </select>
      {F("disposal_action_en", "Action (EN)")}{F("disposal_action_ar", "الإجراء (عربي)")}
      {F("preparation_en", "Preparation (EN)")}{F("preparation_ar", "التحضير (عربي)")}
      <button className="btn" onClick={async () => {
        await api.addRule({ scope_level: "general", preparation_en: "", preparation_ar: "", last_verified_date: today, ...form });
        setForm({}); load("rules");
      }}>{t(lang, "save")}</button>
    </>}
    {tab === "categories" && <>
      <table><thead><tr><th>#</th><th>key</th><th>EN</th><th>AR</th><th>supported</th><th></th></tr></thead>
        <tbody>{rows.map((c: any) => <tr key={c.category_id}>
          <td>{c.category_id}</td><td>{c.category_key}</td><td>{c.name_en}</td><td>{c.name_ar}</td>
          <td>{c.is_supported ? "✓" : "—"}</td>
          <td><button className={"pill" + (c.active ? "" : " off")} style={{ cursor: "pointer", border: "none" }}
            onClick={async () => { await api.toggleCategory(c.category_id); load("categories"); }}>{c.active ? t(lang, "active") : t(lang, "inactive")}</button></td>
        </tr>)}</tbody></table>
      <h3 style={{ marginTop: 18 }}>{t(lang, "addCategory")}</h3>
      {F("category_key", "key")}{F("name_en", "Name (EN)")}{F("name_ar", "الاسم (عربي)")}
      <button className="btn" onClick={async () => { await api.addCategory({ is_supported: false, ...form }); setForm({}); load("categories"); }}>{t(lang, "save")}</button>
    </>}
    {tab === "regions" && <>
      <table><thead><tr><th>#</th><th>EN</th><th>AR</th><th>country</th></tr></thead>
        <tbody>{rows.map((r: any) => <tr key={r.region_id}><td>{r.region_id}</td><td>{r.region_name}</td><td>{r.region_name_ar}</td><td>{r.country}</td></tr>)}</tbody></table>
      <h3 style={{ marginTop: 18 }}>{t(lang, "addRegion")}</h3>
      {F("region_name", "Name (EN)")}{F("region_name_ar", "الاسم (عربي)")}{F("country", "Country")}
      <button className="btn" onClick={async () => { await api.addRegion({ country: "Saudi Arabia", ...form }); setForm({}); load("regions"); }}>{t(lang, "save")}</button>
    </>}
    {tab === "sources" && <>
      <table><thead><tr><th>#</th><th>publisher</th><th>title</th><th>url</th><th>{t(lang, "verifiedOn")}</th></tr></thead>
        <tbody>{rows.map((s: any) => <tr key={s.source_id}><td>{s.source_id}</td><td>{s.publisher}</td><td>{s.title}</td>
          <td><a className="srclink" href={s.url} target="_blank" rel="noreferrer">{s.url.slice(0, 40)}…</a></td><td>{s.last_verified_date}</td></tr>)}</tbody></table>
      <h3 style={{ marginTop: 18 }}>{t(lang, "addSource")}</h3>
      {F("publisher", "Publisher")}{F("title", "Title")}{F("url", "URL")}
      <button className="btn" onClick={async () => { await api.addSource({ last_verified_date: today, ...form }); setForm({}); load("sources"); }}>{t(lang, "save")}</button>
    </>}
    {tab === "flags" && <>
      {!rows.length && <p className="hint">—</p>}
      {rows.map((r: any) => <div key={r.recommendation_id} className="hist-item">
        <div className="grow"><b>#{r.recommendation_id}</b> — {r.label} ({Math.round(r.confidence * 100)}%)
          <div className="small">{r.reason_code}</div></div>
        <span className="badge fallback_c">⚠</span>
      </div>)}
    </>}
  </div></div>;
}

function SourceOptions() {
  const [srcs, setSrcs] = useState<any[]>([]);
  useEffect(() => { api.adminSources().then(setSrcs); }, []);
  return <>{srcs.map((s: any) => <option key={s.source_id} value={s.source_id}>{s.publisher}</option>)}</>;
}

function App() {
  const [lang, setLang] = useState<Lang>((localStorage.getItem("farraz_lang") as Lang) || "ar");
  const [auth, setAuth] = useState<{ role: string; name: string } | null>(null);
  const [view, setView] = useState("classify");
  const [config, setConfig] = useState<any>(null);
  useEffect(() => {
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    document.documentElement.lang = lang;
    localStorage.setItem("farraz_lang", lang);
  }, [lang]);
  useEffect(() => {
    api.config().then(setConfig).catch(() => {});
    if (getToken()) fetch("/api/me", { headers: { Authorization: `Bearer ${getToken()}` } })
      .then(r => r.ok ? r.json() : Promise.reject()).then(u => setAuth({ role: u.role, name: u.name })).catch(() => setToken(""));
  }, []);
  const languageButton = <button className="langbtn" onClick={() => setLang(lang === "ar" ? "en" : "ar")}><Globe2 size={17} aria-hidden="true" />{lang === "ar" ? "EN" : "عربي"}</button>;
  const brand = <div className="brand-lockup"><img className="logo" src="/farraz-mark.png" width={44} height={44} alt="" /><span className="brand">{t(lang, "appName")}</span></div>;
  if (!auth) return <div className="auth-shell">
    <header className="topbar">{brand}{languageButton}</header>
    <AuthView lang={lang} onAuth={(role, name) => setAuth({ role, name })} />
  </div>;

  const navigation = [
    { id: "classify", label: lang === "ar" ? "التصنيف" : "Classification", Icon: ScanLine },
    { id: "history", label: t(lang, "history"), Icon: Clock3 },
    { id: "services", label: lang === "ar" ? "الخدمات البيئية" : "Services", Icon: MapPin },
    { id: "market", label: lang === "ar" ? "سوق المستعمل" : "Marketplace", Icon: Sofa },
    ...(auth.role === "admin" ? [{ id: "admin", label: t(lang, "admin"), Icon: ShieldCheck }] : []),
  ];
  const navigate = (next: string) => {
    if (next === view) return;
    setView(next);
    window.scrollTo(0, 0);
  };
  const active = navigation.find(item => item.id === view);
  return <div className="app-shell">
    <aside className="sidebar">
      {brand}
      <nav className="app-nav" aria-label={lang === "ar" ? "التنقل الرئيسي" : "Main navigation"}>
        {navigation.map(({ id, label, Icon }) => <button key={id} className="side-link" aria-current={view === id ? "page" : undefined} onClick={() => navigate(id)}>
          <Icon size={20} strokeWidth={1.75} aria-hidden="true" /><span>{label}</span>
        </button>)}
      </nav>
    </aside>
    <div className="app-content">
      <header className="topbar app-topbar">
        <div className="topbar-title">{active?.label}</div>
        <div className="topbar-actions">
          {languageButton}
          <button className="langbtn sign-out" aria-label={t(lang, "logout")} title={t(lang, "logout")} onClick={() => { setToken(""); setAuth(null); setView("classify"); }}><LogOut size={18} aria-hidden="true" /></button>
        </div>
      </header>
      <div className="view-stage" key={view}>
        {view === "classify" && config && <ClassifyView lang={lang} config={config} navigate={navigate} />}
        {view === "history" && <HistoryView lang={lang} />}
        {view === "services" && <Services lang={lang} admin={auth.role === "admin"} />}
        {view === "market" && <Marketplace lang={lang} />}
        {view === "admin" && <AdminView lang={lang} />}
      </div>
    </div>
  </div>;
}

createRoot(document.getElementById("root")!).render(<App />);
