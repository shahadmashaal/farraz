import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";
import { Lang } from "./i18n";
import { communityApi as api } from "./api";

type Say = (ar: string, en: string) => string;
type Kind = "food" | "spill" | "collection";
type Point = { latitude: number; longitude: number };
type UnitInput = Point & { name: string; kind: "station" | "vehicle"; service: Kind; phone: string };
type Unit = UnitInput & { id: number; updated_at: string };
type RequestRow = Point & { id: number; kind: Kind; description: string; unit: Unit | null; status: string; food_route: string | null };
type Listing = { id: number; title: string; description: string; city: string; category: string; offer: string; contact: string | null; mine: boolean; status: string };

const unitBlank = { name: "", kind: "station", service: "spill", phone: "", latitude: "", longitude: "" };
const caption = (say: Say, kind: Kind) => ({
  food: say("فائض الطعام", "Surplus food"), spill: say("بلاغ تسرب كيميائي", "Chemical spill report"),
  collection: say("طلب سيارة بلدية", "Municipal pickup"),
}[kind]);

function distance(point: Point, unit: Unit) {
  const rad = Math.PI / 180;
  const latitude = Math.sin((unit.latitude - point.latitude) * rad / 2);
  const longitude = Math.sin((unit.longitude - point.longitude) * rad / 2);
  const a = latitude ** 2 + Math.cos(point.latitude * rad) * Math.cos(unit.latitude * rad) * longitude ** 2;
  return 12742 * Math.asin(Math.sqrt(Math.min(1, a)));
}

function ServiceMap({ units, point, onPoint, say }: { units: Unit[]; point: Point | null; onPoint: (point: Point) => void; say: Say }) {
  const element = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const group = useRef<L.LayerGroup | null>(null);
  const handler = useRef(onPoint);
  handler.current = onPoint;

  useEffect(() => {
    const instance = L.map(element.current!).setView([24.69, 46.72], 5);
    map.current = instance;
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(instance);
    group.current = L.layerGroup().addTo(instance);
    instance.on("click", event => handler.current({ latitude: event.latlng.lat, longitude: L.Util.wrapNum(event.latlng.lng, [-180, 180]) }));
    return () => { instance.remove(); map.current = null; group.current = null; };
  }, []);

  useEffect(() => {
    const markers = group.current!;
    const bounds = L.latLngBounds([]);
    markers.clearLayers();
    for (const unit of units) {
      const coordinates: L.LatLngTuple = [unit.latitude, unit.longitude];
      const label = document.createElement("span");
      label.textContent = unit.name;
      L.circleMarker(coordinates, {
        radius: 9, weight: 2, color: "#fff", fillOpacity: 1,
        fillColor: unit.kind === "vehicle" ? "#247b60" : "#b37a23",
      }).bindTooltip(label).addTo(markers);
      bounds.extend(coordinates);
    }
    if (point) {
      const coordinates: L.LatLngTuple = [point.latitude, point.longitude];
      const label = document.createElement("span");
      label.textContent = say("موقع الطلب", "Request location");
      L.circleMarker(coordinates, { radius: 9, weight: 2, color: "#fff", fillColor: "#2974cc", fillOpacity: 1 })
        .bindTooltip(label).addTo(markers);
      map.current?.setView(coordinates, Math.max(map.current.getZoom(), 12));
    } else if (bounds.isValid()) {
      map.current?.fitBounds(bounds, { padding: [24, 24], maxZoom: 12 });
    }
  }, [units, point, say]);

  return <div ref={element} className="service-map" aria-label={say("خريطة مواقع الخدمات البلدية", "Municipal services map")} />;
}

export function Services({ lang, admin }: { lang: Lang; admin: boolean }) {
  const say: Say = lang === "ar" ? arabic : english;
  const [kind, setKind] = useState<Kind>("food");
  const [units, setUnits] = useState<Unit[]>([]);
  const [rows, setRows] = useState<RequestRow[]>([]);
  const [point, setPoint] = useState<Point | null>(null);
  const [locating, setLocating] = useState(false);
  const [gpsError, setGpsError] = useState(false);
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState<RequestRow | null>(null);
  const [description, setDescription] = useState("");
  const [recipient, setRecipient] = useState("unknown");
  const [storage, setStorage] = useState(false);
  const [concern, setConcern] = useState(true);
  const [unitForm, setUnitForm] = useState(unitBlank);
  const [editing, setEditing] = useState<number | null>(null);
  const [manualLatitude, setManualLatitude] = useState("");
  const [manualLongitude, setManualLongitude] = useState("");

  useEffect(() => {
    api.units().then(setUnits).catch(() => setError(true));
    api.requests().then(setRows).catch(() => setError(true));
  }, []);

  const matching = eligibleUnits(units, kind);
  const nearest = point ? matching.reduce<Unit | undefined>((best, unit) =>
    !best || distance(point, unit) < distance(point, best) ? unit : best, undefined) : undefined;
  const held = kind === "food" && (concern || !storage || recipient === "unknown");
  const locate = () => {
    setGpsError(false);
    if (!navigator.geolocation) { setGpsError(true); return; }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => { setPoint({ latitude: coords.latitude, longitude: coords.longitude }); setLocating(false); },
      () => { setGpsError(true); setLocating(false); },
      { timeout: 12000, maximumAge: 0, enableHighAccuracy: true },
    );
  };
  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!point || busy) return;
    setBusy(true); setSaved(null); setError(false);
    try {
      const row = await api.addRequest({
        ...point, kind, description,
        food: kind === "food" ? { recipient, storage_known: storage, concern } : null,
      });
      setRows(previous => [row, ...previous]); setSaved(row); setDescription("");
    } catch { setError(true); }
    finally { setBusy(false); }
  };
  const saveUnit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy) return;
    setBusy(true); setError(false);
    const value = { ...unitForm, latitude: Number(unitForm.latitude), longitude: Number(unitForm.longitude) };
    try {
      const result = await api.saveUnit(value, editing);
      setUnits(previous => [...previous.filter(unit => unit.id !== result.id), result].sort((a, b) => a.id - b.id));
      setEditing(null); setUnitForm(unitBlank);
    } catch { setError(true); }
    finally { setBusy(false); }
  };
  const updateRequest = async (id: number, status: string) => {
    setError(false);
    try {
      const updated = await api.updateRequest(id, status);
      setRows(previous => previous.map(row => row.id === id ? updated : row));
    } catch { setError(true); }
  };
  const routeName = (route: string) => ({
    human_review: say("مراجعة جهة معتمدة للتبرع الغذائي", "Review by a food donation partner"),
    animal_review: say("مراجعة جهة مختصة بتغذية الحيوانات", "Review by an animal-feed specialist"),
    hold: say("موقوف عن التوزيع إلى حين مراجعة مختص", "Hold for specialist review"),
  })[route];
  const pointReady = manualLatitude.trim() !== "" && manualLongitude.trim() !== "" &&
    Math.abs(Number(manualLatitude)) <= 90 && Math.abs(Number(manualLongitude)) <= 180;

  return <main className="page community-page">
    <header className="workspace-heading"><h1>{say("الخدمات البيئية", "Environmental services")}</h1>
      <p>{say("سجّل طلبًا وحدد موقعه واعثر على بيانات التواصل المتاحة.", "Record a request, set its location, and find available contacts.")}</p>
    </header>
    <div className="community-tabs" role="group" aria-label={say("نوع الخدمة", "Service type")}>
      {(["food", "spill", "collection"] as const).map(item =>
        <button className={"navbtn" + (kind === item ? " active" : "")} aria-pressed={kind === item} type="button" key={item}
          disabled={busy} onClick={() => { setKind(item); setSaved(null); setDescription(""); }}>{caption(say, item)}</button>)}
    </div>
    {kind === "spill" && <section className="community-notice" aria-label={say("الطوارئ", "Emergency")}>
      <strong>{say("إذا كان هناك خطر فوري، اتصل بالطوارئ من مكان آمن.", "If there is immediate danger, call emergency services from a safe location.")}</strong>
      <p><a href="tel:911">911</a> {say("في الرياض ومكة والمدينة والشرقية، و", "in Riyadh, Makkah, Madinah and the Eastern Province, or")} <a href="tel:998">998</a> {say("في بقية المملكة.", "elsewhere in Saudi Arabia.")}</p>
      <a href="https://998.gov.sa/ar/Page/News/2701/" target="_blank" rel="noreferrer">{say("الدفاع المدني السعودي", "Saudi Civil Defense")}</a>
    </section>}
    {error && <p className="err" role="alert">{say("تعذر إكمال العملية. حاول مرة أخرى.", "Could not complete the action. Please try again.")}</p>}
    <div className="community-grid">
      <section className="card">
        <h2>{say("الموقع والجهات المختصة", "Location and service contacts")}</h2>
        <p className="hint">{say("تظهر آخر المواقع المسجلة. يمكنك الضغط على الخريطة لاختيار موقع الطلب.", "Showing last recorded locations. Click the map to choose the request location.")}</p>
        <ServiceMap units={units} point={point} onPoint={setPoint} say={say} />
        <button className="btn secondary compact" disabled={locating} onClick={locate}>{locating ? say("جارٍ تحديد الموقع…", "Locating…") : say("استخدم موقعي GPS", "Use my GPS location")}</button>
        {gpsError && <p className="err" role="alert">{say("تعذّر الوصول إلى الموقع. اختره على الخريطة أو أدخل الإحداثيات.", "Location unavailable. Use the map or enter coordinates.")}</p>}
        <details className="section">
          <summary>{say("إدخال الإحداثيات يدويًا", "Enter coordinates manually")}</summary>
          <div className="community-fields">
            <label>{say("خط العرض", "Latitude")}<input type="number" min="-90" max="90" step="any" value={manualLatitude} onChange={event => setManualLatitude(event.target.value)} /></label>
            <label>{say("خط الطول", "Longitude")}<input type="number" min="-180" max="180" step="any" value={manualLongitude} onChange={event => setManualLongitude(event.target.value)} /></label>
          </div>
          <button className="btn secondary compact" disabled={!pointReady} onClick={() => setPoint({ latitude: Number(manualLatitude), longitude: Number(manualLongitude) })}>{say("استخدم الإحداثيات", "Use coordinates")}</button>
        </details>
        {point && <p className="small" role="status"><bdi>{point.latitude.toFixed(5)}, {point.longitude.toFixed(5)}</bdi></p>}
        {!matching.length && <p className="hint">{say("لا توجد جهة مسجلة لهذه الخدمة حاليًا.", "No contact is registered for this service yet.")}</p>}
        {nearest && !held && <div className="section">
          <h3>{say("الأقرب حسب آخر موقع مسجل", "Nearest by last recorded location")}</h3>
          <p>{nearest.name} · {distance(point!, nearest).toFixed(1)} {say("كم بخط مستقيم", "km straight-line")}</p>
          <p className="small">{say("آخر تحديث", "Last updated")} <bdi>{new Date(nearest.updated_at).toLocaleString(lang)}</bdi></p>
          <a className="btn secondary compact" href={`tel:${nearest.phone}`}>{say("اتصل بالجهة", "Call contact")}</a>
        </div>}
      </section>
      <form className="card" onSubmit={submit}>
        <h2>{caption(say, kind)}</h2>
        {kind === "food" && <fieldset className="food-check">
          <legend>{say("فرز مبدئي لمسار الاستفادة", "Preliminary routing")}</legend>
          <p className="hint">{say("الجهة المستلمة تتحقق من سلامة الغذاء وتوافق على الجمع قبل التسليم.", "The receiving partner verifies food safety and approves pickup before handover.")}</p>
          <label>{say("المسار المقترح", "Proposed recipient")}
            <select value={recipient} onChange={event => setRecipient(event.target.value)}>
              <option value="unknown">{say("غير محدد", "Not sure")}</option>
              <option value="human">{say("جهة تبرع غذائي للبشر", "Human food donation partner")}</option>
              <option value="animal">{say("جهة مختصة بتغذية الحيوانات", "Animal-feed specialist")}</option>
            </select>
          </label>
          <label className="community-check"><input type="checkbox" checked={storage} onChange={event => setStorage(event.target.checked)} />{say("أعرف مصدر الطعام وطريقة حفظه.", "I know the food source and storage history.")}</label>
          <label className="community-check"><input type="checkbox" checked={concern} onChange={event => setConcern(event.target.checked)} />{say("لدي شك في سلامة الطعام أو حالته.", "I have concerns about the food's safety or condition.")}</label>
          <p className="small">{routeName(held ? "hold" : `${recipient}_review`)}</p>
        </fieldset>}
        <label>{kind === "food" ? say("نوع الطعام والكمية والتعبئة", "Food type, quantity, and packaging")
          : say("وصف الطلب والموقع", "Request and location details")}
          <textarea rows={4} value={description} required minLength={5} maxLength={700} onChange={event => setDescription(event.target.value)} />
        </label>
        <p className="small">{say("يُحفظ الطلب وإحداثياته في فرّاز. التواصل مع الجهة يتم بالاتصال المباشر.", "Farraz stores the request and its coordinates. Use the call button to contact the service directly.")}</p>
        <button className="btn" disabled={!point || busy}>{say("حفظ الطلب", "Record request")}</button>
        {saved && <p className="section" role="status">{say("تم تسجيل الطلب", "Request recorded")} #{saved.id}
          {saved.unit && <><br />{say("جهة مقترحة", "Suggested contact")} · <a href={`tel:${saved.unit.phone}`}>{saved.unit.name}</a></>}
          {saved.food_route && <><br />{routeName(saved.food_route)}</>}
        </p>}
      </form>
    </div>
    <section className="card">
      <h2>{admin ? say("طلبات المستخدمين", "User requests") : say("طلباتي", "My requests")}</h2>
      {!rows.length && <p className="hint">{say("لا توجد طلبات مسجلة.", "No requests recorded.")}</p>}
      {rows.map(row => <article key={row.id} className="section">
        <h3>#{row.id} · {caption(say, row.kind)}</h3><p>{row.description}</p>
        <p className="small"><bdi>{row.latitude.toFixed(5)}, {row.longitude.toFixed(5)}</bdi></p>
        {row.food_route && <p className="small">{routeName(row.food_route)}</p>}
        {row.unit && <a href={`tel:${row.unit.phone}`}>{row.unit.name}</a>}
        {admin ? <label>{say("الحالة", "Status")}<select value={row.status} onChange={event => updateRequest(row.id, event.target.value)}>
          <option value="recorded">{say("مسجل", "Recorded")}</option><option value="reviewed">{say("تمت المراجعة", "Reviewed")}</option><option value="closed">{say("مغلق", "Closed")}</option>
        </select></label> : <p className="small">{row.status === "closed" ? say("مغلق", "Closed") : row.status === "reviewed" ? say("تمت المراجعة", "Reviewed") : say("مسجل", "Recorded")}</p>}
      </article>)}
    </section>
    {admin && <section className="card">
      <h2>{say("إدارة دليل البلدية", "Manage municipal directory")}</h2>
      <p className="hint">{say("أضف نقاطًا ومركبات موثقة، وحدّث موقعها وبيانات الاتصال عند توفرها.", "Add verified stations and vehicles and update their location and contact details when available.")}</p>
      <div className="community-tabs">{units.map(unit => <button type="button" className="navbtn" key={unit.id} disabled={busy} onClick={() => {
        setEditing(unit.id); setUnitForm({ ...unit, latitude: String(unit.latitude), longitude: String(unit.longitude) });
      }}>{unit.name}</button>)}</div>
      <form className="section" onSubmit={saveUnit}>
        <h3>{editing === null ? say("إضافة جهة", "Add contact") : say("تعديل جهة", "Edit contact")}</h3>
        <div className="community-fields">
          <label>{say("اسم الجهة", "Contact name")}<input required minLength={2} maxLength={120} value={unitForm.name} onChange={e => setUnitForm({ ...unitForm, name: e.target.value })} /></label>
          <label>{say("رقم الاتصال", "Telephone")}<input required type="tel" dir="ltr" pattern="[+]?[0-9]{3,16}" value={unitForm.phone} onChange={e => setUnitForm({ ...unitForm, phone: e.target.value })} /></label>
          <label>{say("نوع الجهة", "Contact type")}<select value={unitForm.kind} onChange={e => setUnitForm({ ...unitForm, kind: e.target.value })}>
            <option value="station">{say("نقطة مختصة", "Service station")}</option><option value="vehicle">{say("مركبة", "Vehicle")}</option>
          </select></label>
          <label>{say("الخدمة", "Service")}<select value={unitForm.service} onChange={e => setUnitForm({ ...unitForm, service: e.target.value })}>
            {(["food", "spill", "collection"] as const).map(item => <option key={item} value={item}>{caption(say, item)}</option>)}
          </select></label>
          <label>{say("خط العرض", "Latitude")}<input required type="number" min="-90" max="90" step="any" value={unitForm.latitude} onChange={e => setUnitForm({ ...unitForm, latitude: e.target.value })} /></label>
          <label>{say("خط الطول", "Longitude")}<input required type="number" min="-180" max="180" step="any" value={unitForm.longitude} onChange={e => setUnitForm({ ...unitForm, longitude: e.target.value })} /></label>
        </div>
        <button className="btn" disabled={busy}>{say("حفظ الجهة", "Save contact")}</button>
        {editing !== null && <button type="button" className="link" onClick={() => { setEditing(null); setUnitForm(unitBlank); }}>{say("إلغاء التعديل", "Cancel editing")}</button>}
      </form>
    </section>}
  </main>;
}

function eligibleUnits(units: Unit[], kind: Kind) {
  return units.filter(unit => unit.service === kind &&
    (kind !== "spill" || unit.kind === "station") && (kind !== "collection" || unit.kind === "vehicle"));
}

const arabic: Say = (ar) => ar;
const english: Say = (_, en) => en;

const listingBlank = { title: "", description: "", city: "", category: "furniture", offer: "donation", contact: "" };

export function Marketplace({ lang }: { lang: Lang }) {
  const say = lang === "ar" ? arabic : english;
  const [items, setItems] = useState<Listing[] | null>(null);
  const [form, setForm] = useState(listingBlank);
  const [filter, setFilter] = useState("");
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.listings().then(setItems).catch(() => setError(true)); }, []);
  const categories = { furniture: say("أثاث", "Furniture"), appliances: say("أجهزة", "Appliances"), household: say("أدوات منزلية", "Household items") };
  const post = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy) return;
    setBusy(true); setError(false);
    try {
      const listing = await api.addListing(form);
      setItems(previous => [listing, ...(previous ?? []).filter(item => item.id !== listing.id)]);
      setForm(listingBlank); setFilter("");
    } catch { setError(true); }
    finally { setBusy(false); }
  };
  const close = async (id: number) => {
    setError(false);
    try {
      const listing = await api.closeListing(id);
      setItems(previous => previous?.map(item => item.id === id ? listing : item) ?? []);
    } catch { setError(true); }
  };
  const visible = items?.filter(item => !filter || item.category === filter);
  return <main className="page community-page">
    <header className="workspace-heading"><h1>{say("سوق المستعمل", "Secondhand marketplace")}</h1>
      <p>{say("اعرض أثاثًا أو أدوات منزلية للبيع أو التبرع لتجد من يعيد استخدامها.", "Offer used furniture and household goods for sale or donation.")}</p>
    </header>
    {error && <p className="err" role="alert">{say("تعذر إكمال العملية. حاول مرة أخرى.", "Could not complete the action. Please try again.")}</p>}
    <div className="community-grid">
      <section className="card">
        <h2>{say("الإعلانات", "Listings")}</h2>
        <label>{say("تصفية بالفئة", "Filter by category")}<select value={filter} onChange={e => setFilter(e.target.value)}>
          <option value="">{say("كل الفئات", "All categories")}</option>
          {Object.entries(categories).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select></label>
        {!visible && !error && <p role="status">{say("جارٍ التحميل…", "Loading…")}</p>}
        {visible?.length === 0 && <p className="hint">{say("لا توجد إعلانات مطابقة.", "No matching listings.")}</p>}
        {visible?.map(item => <article className="section market-listing" key={item.id}>
          <h3>{item.title}</h3>
          <p className="small">{categories[item.category as keyof typeof categories]} · {item.city} · {item.offer === "sale" ? say("للبيع", "For sale") : say("للتبرع", "Donation")}</p>
          <p>{item.description}</p>
          {item.contact && !item.mine && <a className="btn secondary compact" href={`mailto:${encodeURIComponent(item.contact)}`}>{say("تواصل مع صاحب الإعلان", "Contact listing owner")}</a>}
          {item.mine && item.status === "open" && <button className="btn secondary compact" onClick={() => close(item.id)}>{say("إغلاق الإعلان", "Close listing")}</button>}
          {item.status === "closed" && <p className="small">{say("إعلان مغلق", "Closed listing")}</p>}
        </article>)}
      </section>
      <form className="card" onSubmit={post}>
        <h2>{say("أضف إعلانًا", "Post a listing")}</h2>
        <label>{say("اسم القطعة", "Item name")}<input value={form.title} required minLength={3} maxLength={90} onChange={e => setForm({ ...form, title: e.target.value })} /></label>
        <label>{say("المدينة", "City")}<input value={form.city} required minLength={2} maxLength={70} onChange={e => setForm({ ...form, city: e.target.value })} /></label>
        <div className="community-fields">
          <label>{say("الفئة", "Category")}<select value={form.category} onChange={e => setForm({ ...form, category: e.target.value })}>
            {Object.entries(categories).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select></label>
          <label>{say("نوع العرض", "Offer type")}<select value={form.offer} onChange={e => setForm({ ...form, offer: e.target.value })}>
            <option value="donation">{say("تبرع", "Donation")}</option><option value="sale">{say("بيع", "Sale")}</option>
          </select></label>
        </div>
        <label>{say("الحالة والتفاصيل", "Condition and details")}<textarea rows={3} required minLength={5} maxLength={700} value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} /></label>
        <label>{say("البريد للتواصل", "Contact email")}<input type="email" dir="ltr" required maxLength={255} value={form.contact} onChange={e => setForm({ ...form, contact: e.target.value })} /></label>
        <p className="small">{say("بنشرك الإعلان، تتيح بريد التواصل للمستخدمين المسجلين.", "Posting shares your contact email with signed-in users.")}</p>
        <button className="btn" disabled={busy || items === null}>{say("نشر الإعلان", "Post listing")}</button>
      </form>
    </div>
  </main>;
}
