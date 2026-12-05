import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, request, uploadListingImage, type Category, type Listing, type Notification, type OfferMode, type Reservation, type Session, type WaitlistEntry } from "./api";

type Screen = "browse" | "detail" | "create" | "activity" | "login";
type Filter = Category | "ALL";
const filters: { value: Filter; label: string }[] = [
  { value: "ALL", label: "All listings" }, { value: "ITEM", label: "Items" },
  { value: "SERVICE", label: "Services" }, { value: "ACTIVITY", label: "Activities" },
];
const categoryNames: Record<Category, string> = { ITEM: "Item", SERVICE: "Service", ACTIVITY: "Activity" };
const pageSize = 24;

function savedSession(): Session | null {
  try {
    const value = JSON.parse(sessionStorage.getItem("communityhub.session") || "null") as Session | null;
    return value?.access_token && value.user?.id ? value : null;
  } catch { return null; }
}

function dateText(value: string | null): string {
  return value ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)) : "";
}

function meta(listing: Listing): string {
  if (listing.category !== "ITEM") return dateText(listing.starts_at);
  const mode = listing.offer_mode ? listing.offer_mode.toLowerCase() : "item";
  const price = listing.price_cents === null ? "" : ` · $${(listing.price_cents / 100).toFixed(2)}`;
  return `${mode[0].toUpperCase()}${mode.slice(1)}${price}`;
}

function priceText(listing: Listing): string {
  if (listing.category !== "ITEM") return "No price listed";
  const offer = listing.offer_mode === "SALE" ? "For sale" : listing.offer_mode === "SHARE" ? "To share" : "To donate";
  return listing.price_cents === null ? `${offer} · no price listed` : `${offer} · $${(listing.price_cents / 100).toFixed(2)} listed price`;
}

function notificationText(notification: Notification): string {
  if (notification.kind !== "WAITLIST_OFFERED") return notification.message;
  if (notification.reservation_status === "CONFIRMED") return "You confirmed this waitlist offer.";
  if (notification.reservation_status === "CANCELLED") return "This waitlist offer was cancelled.";
  if (notification.reservation_status === "EXPIRED" ||
      (notification.reservation_expires_at && new Date(notification.reservation_expires_at).getTime() <= Date.now())) {
    return "This waitlist offer expired. Join the waitlist again if you are still interested.";
  }
  return notification.reservation_expires_at
    ? `A place is available. Confirm your hold by ${dateText(notification.reservation_expires_at)}.`
    : notification.message;
}

function errorText(error: unknown): string {
  if (error instanceof ApiError && error.code === "IMAGES_DISABLED") return "Photo uploads are unavailable in this demo.";
  return error instanceof ApiError ? error.message : "We could not reach the service. Please try again.";
}

function useImagePreview(file: File | null): string | null {
  const [preview, setPreview] = useState<string | null>(null);
  useEffect(() => {
    if (!file) { setPreview(null); return; }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  return preview;
}

function ListingCard({ listing, open }: { listing: Listing; open: () => void }) {
  return <button className="listing-card" onClick={open} type="button">
    <span className={`listing-art art-${listing.category.toLowerCase()}`}>
      {listing.image_path ? <img alt="" loading="lazy" src={`/api${listing.image_path}`} /> : <span aria-hidden="true">{listing.category[0]}</span>}
    </span>
    <span className="listing-card-body">
      <span className="eyebrow">{categoryNames[listing.category]} · {meta(listing)}</span>
      <strong>{listing.title}</strong><span className="card-description">{listing.description}</span>
      <span className="card-footer"><span>By {listing.owner_name}</span><span className={listing.available_count > 0 ? "availability" : "availability full"}>{listing.available_count > 0 ? `${listing.available_count} available` : "Waitlist open"}</span></span>
    </span>
  </button>;
}

export default function App() {
  const [session, setSession] = useState<Session | null>(savedSession);
  const [screen, setScreen] = useState<Screen>("browse");
  const [filter, setFilter] = useState<Filter>("ALL");
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [sort, setSort] = useState<"newest" | "oldest" | "title">("newest");
  const [page, setPage] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [listings, setListings] = useState<Listing[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [selected, setSelected] = useState<Listing | null>(null);
  const [reservations, setReservations] = useState<Reservation[]>([]);
  const [waitlist, setWaitlist] = useState<WaitlistEntry[]>([]);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const [loading, setLoading] = useState(false);
  const activityLoaded = useRef(false);
  const [busy, setBusy] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [category, setCategory] = useState<Category>("ITEM");
  const [mode, setMode] = useState<OfferMode>("DONATE");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [capacity, setCapacity] = useState("1");
  const [price, setPrice] = useState("");
  const [location, setLocation] = useState("");
  const [startsAt, setStartsAt] = useState("");
  const [endsAt, setEndsAt] = useState("");
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [detailImageFile, setDetailImageFile] = useState<File | null>(null);
  const imagePreview = useImagePreview(imageFile);
  const detailImagePreview = useImagePreview(detailImageFile);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedSearch(search.trim()), 250);
    return () => window.clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    let active = true;
    async function load() {
      if (screen !== "browse" && screen !== "detail" && screen !== "activity") return;
      setLoading(screen !== "activity" || !activityLoaded.current);
      try {
        if (screen === "browse") {
          const defaultBrowse = !debouncedSearch && sort === "newest" && page === 0;
          const query = new URLSearchParams(defaultBrowse ? {} : {
            q: debouncedSearch, sort, limit: String(pageSize + 1), offset: String(page * pageSize),
          });
          if (filter !== "ALL") query.set("category", filter);
          const result = await request<Listing[]>(`/listings${query.size ? `?${query}` : ""}`);
          if (active) { setListings(result.slice(0, pageSize)); setHasMore(result.length > pageSize); }
        } else if (screen === "detail" && selectedId !== null) {
          const [result, held, queued] = await Promise.all([
            request<Listing>(`/listings/${selectedId}`),
            session ? request<Reservation[]>("/me/reservations", session.access_token) : Promise.resolve([]),
            session ? request<WaitlistEntry[]>("/me/waitlist", session.access_token) : Promise.resolve([]),
          ]);
          if (active) { setSelected(result); setReservations(held); setWaitlist(queued); }
        } else if (screen === "activity" && session) {
          const [held, queued, notes] = await Promise.all([
            request<Reservation[]>("/me/reservations", session.access_token),
            request<WaitlistEntry[]>("/me/waitlist", session.access_token),
            request<Notification[]>("/me/notifications", session.access_token),
          ]);
          if (active) { setReservations(held); setWaitlist(queued); setNotifications(notes); activityLoaded.current = true; }
        }
      } catch (caught) {
        if (active) {
          if (caught instanceof ApiError && caught.status === 401 && session) {
            sessionStorage.removeItem("communityhub.session"); setSession(null); setScreen("login"); activityLoaded.current = false;
            setError("Your session ended. Please sign in again.");
          } else setError(errorText(caught));
        }
      } finally { if (active) setLoading(false); }
    }
    void load();
    return () => { active = false; };
  }, [screen, filter, debouncedSearch, sort, page, selectedId, session, refreshKey]);

  useEffect(() => {
    if (screen !== "activity" || !session) return;
    const timer = window.setInterval(() => {
      if (!document.hidden) setRefreshKey((value) => value + 1);
    }, 10_000);
    const onVisible = () => { if (!document.hidden) setRefreshKey((value) => value + 1); };
    document.addEventListener("visibilitychange", onVisible);
    return () => { window.clearInterval(timer); document.removeEventListener("visibilitychange", onVisible); };
  }, [screen, session]);

  function navigate(next: Screen) {
    setError(null); setNotice(null);
    setScreen((next === "create" || next === "activity") && !session ? "login" : next);
  }
  function openListing(id: number) { setSelectedId(id); setSelected(null); setDetailImageFile(null); navigate("detail"); }
  function logout() {
    sessionStorage.removeItem("communityhub.session"); setSession(null);
    setReservations([]); setWaitlist([]); setNotifications([]); activityLoaded.current = false; navigate("browse");
  }
  function reportError(caught: unknown) {
    if (caught instanceof ApiError && caught.status === 401 && session) {
      sessionStorage.removeItem("communityhub.session");
      setSession(null); setScreen("login"); activityLoaded.current = false;
      setError("Your session ended. Please sign in again.");
    } else setError(errorText(caught));
  }
  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(null); setBusy(true);
    try {
      const result = await request<Session>("/auth/login", undefined, { method: "POST", body: { email: email.trim(), password } });
      sessionStorage.setItem("communityhub.session", JSON.stringify(result));
      setSession(result); setPassword(""); setScreen("browse"); setNotice(`Welcome, ${result.user.display_name}.`);
    } catch (caught) { reportError(caught); } finally { setBusy(false); }
  }

  async function action(path: string, success: string) {
    if (!session) return navigate("login");
    setError(null); setBusy(true);
    try {
      await request(path, session.access_token, { method: "POST" });
      setNotice(success); setScreen("activity"); setRefreshKey((value) => value + 1);
    } catch (caught) { reportError(caught); } finally { setBusy(false); }
  }

  async function createListing(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!session) return navigate("login");
    if (imageFile && (imageFile.size > 5 * 1024 * 1024 || !["image/jpeg", "image/png", "image/webp"].includes(imageFile.type))) {
      setError("Choose a JPEG, PNG, or WebP photo up to 5 MB."); return;
    }
    setDetailImageFile(null); setError(null); setBusy(true);
    try {
      const result = await request<Listing>("/listings", session.access_token, { method: "POST", body: {
        category, title: title.trim(), description: description.trim(), location: location.trim() || null, capacity: Number(capacity),
        offer_mode: category === "ITEM" ? mode : null,
        price_cents: category === "ITEM" && price !== "" ? Math.round(Number(price) * 100) : null,
        starts_at: category === "ITEM" ? null : new Date(startsAt).toISOString(),
        ends_at: category === "ITEM" ? null : new Date(endsAt).toISOString(),
      } });
      let posted = result;
      if (imageFile) {
        try { posted = await uploadListingImage(result.id, imageFile, session.access_token); }
        catch (caught) { setDetailImageFile(imageFile); setError(`Listing posted, but its photo could not be added: ${errorText(caught)} You can retry below.`); }
      }
      setTitle(""); setDescription(""); setLocation(""); setCapacity("1"); setPrice(""); setStartsAt(""); setEndsAt(""); setImageFile(null);
      setSelectedId(posted.id); setSelected(posted); setNotice("Your listing is live."); setScreen("detail");
    } catch (caught) { reportError(caught); } finally { setBusy(false); }
  }

  async function addDetailImage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!session || !selected || !detailImageFile) return;
    if (detailImageFile.size > 5 * 1024 * 1024 || !["image/jpeg", "image/png", "image/webp"].includes(detailImageFile.type)) {
      setError("Choose a JPEG, PNG, or WebP photo up to 5 MB."); return;
    }
    setError(null); setBusy(true);
    try {
      const updated = await uploadListingImage(selected.id, detailImageFile, session.access_token);
      setSelected(updated); setDetailImageFile(null); setNotice("Image added to your listing.");
    } catch (caught) { reportError(caught); } finally { setBusy(false); }
  }

  const currentReservations = reservations.filter((entry) => showHistory || entry.status === "PENDING" || entry.status === "CONFIRMED");
  const currentWaitlist = waitlist.filter((entry) => showHistory || entry.status === "WAITING" || entry.status === "OFFERED");
  const historyCount = reservations.length + waitlist.length -
    reservations.filter((entry) => entry.status === "PENDING" || entry.status === "CONFIRMED").length -
    waitlist.filter((entry) => entry.status === "WAITING" || entry.status === "OFFERED").length;
  const selectedReservation = reservations.find((entry) => entry.listing_id === selectedId &&
    (entry.status === "PENDING" || entry.status === "CONFIRMED"));
  const selectedWaitlist = waitlist.find((entry) => entry.listing_id === selectedId &&
    (entry.status === "WAITING" || entry.status === "OFFERED"));

  return <div className="site-shell">
    <header className="site-header"><div className="header-inner">
      <button className="brand" onClick={() => navigate("browse")} type="button"><span className="brand-symbol">C<span>H</span></span><span>CommunityHub</span></button>
      <nav className="main-nav" aria-label="Main navigation">
        <button className={screen === "browse" || screen === "detail" ? "active" : ""} onClick={() => navigate("browse")} type="button">Explore</button>
        <button className={screen === "create" ? "active" : ""} onClick={() => navigate("create")} type="button">Post a listing</button>
        <button className={screen === "activity" ? "active" : ""} onClick={() => navigate("activity")} type="button">My activity</button>
      </nav>
      <div className="account-area">{session ? <><span className="account-name">Hi, {session.user.display_name}</span><button className="text-button" onClick={logout} type="button">Log out</button></> : <button className="button button-small" onClick={() => navigate("login")} type="button">Sign in</button>}</div>
    </div></header>

    <main className="page-container">
      {error && <div className="message error" role="alert"><span>{error}</span><button onClick={() => setError(null)} type="button" aria-label="Dismiss error">×</button></div>}
      {notice && <div className="message notice" role="status"><span>{notice}</span><button onClick={() => setNotice(null)} type="button" aria-label="Dismiss message">×</button></div>}

      {screen === "browse" && <>
        <section className="hero"><div><p className="hero-kicker">A place to share more</p><h1>Good things happen<br />close to home.</h1><p>Find useful items, lend a hand, and make room for more community moments.</p><button className="button button-accent hero-button" onClick={() => navigate("create")} type="button">Share something</button></div><div className="hero-graphic" aria-hidden="true"><span><img alt="" src="/images/share-books.jpg" />Share</span><span><img alt="" src="/images/help-workshop.jpg" />Help</span><span><img alt="" src="/images/gather-picnic.jpg" />Gather</span></div></section>
        <section className="content-section"><div className="section-heading"><div><p className="eyebrow">Around your community</p><h2>Explore listings</h2></div><span className="section-caption">Browse what neighbors are sharing</span></div>
          <div className="filter-row" role="group" aria-label="Filter listings by category">{filters.map((option) => <button key={option.value} className={filter === option.value ? "filter active" : "filter"} onClick={() => { setFilter(option.value); setPage(0); }} type="button">{option.label}</button>)}</div>
          <div className="browse-tools"><div className="browse-search"><label htmlFor="listing-search">Search listings</label><div className="search-field"><input id="listing-search" type="search" placeholder="Search titles and descriptions" value={search} onChange={(event) => { setSearch(event.target.value); setPage(0); }} />{search && <button className="search-clear" onClick={() => { setSearch(""); setPage(0); }} type="button">Clear</button>}</div></div><label>Sort by<select value={sort} onChange={(event) => { setSort(event.target.value as typeof sort); setPage(0); }}><option value="newest">Newest first</option><option value="oldest">Oldest first</option><option value="title">Title A–Z</option></select></label></div>
          {loading ? <p className="state-card">Loading listings…</p> : listings.length === 0 ? <p className="state-card">No matching listings. Try another search or category.</p> : <><p className="result-count">Showing {page * pageSize + 1}–{page * pageSize + listings.length} listings</p><div className="listing-grid">{listings.map((listing) => <ListingCard key={listing.id} listing={listing} open={() => openListing(listing.id)} />)}</div><div className="pagination"><button className="secondary-button" disabled={page === 0} onClick={() => setPage((value) => value - 1)} type="button">Previous</button><span>Page {page + 1}</span><button className="secondary-button" disabled={!hasMore} onClick={() => setPage((value) => value + 1)} type="button">Next</button></div></>}
        </section>
      </>}

      {screen === "detail" && <section className="content-section detail-section"><button className="back-link" onClick={() => navigate("browse")} type="button">← Back to listings</button>
        {loading || !selected || selected.id !== selectedId ? <p className="state-card">Loading listing…</p> : <div className="detail-layout"><div className={`detail-art art-${selected.category.toLowerCase()}`}>{selected.image_path ? <img alt={selected.title} src={`/api${selected.image_path}`} /> : <span aria-hidden="true">{selected.category[0]}</span>}</div><div className="detail-copy">
          <p className="eyebrow">{categoryNames[selected.category]} · {meta(selected)}</p><h1>{selected.title}</h1><p className="detail-description">{selected.description}</p>
          <dl className="listing-facts"><div><dt>Posted by</dt><dd>{selected.owner_name}</dd></div><div><dt>Area</dt><dd>{selected.location || "Not provided"}</dd></div><div><dt>{selected.category === "ITEM" ? "Offer" : "When"}</dt><dd>{selected.category === "ITEM" ? priceText(selected) : `${dateText(selected.starts_at)} – ${dateText(selected.ends_at)}`}</dd></div><div><dt>{selected.category === "ITEM" ? "Units" : "Places"}</dt><dd>{selected.confirmed_count} confirmed · {selected.capacity - selected.available_count - selected.confirmed_count} temporary holds</dd></div></dl>
          <div className="detail-action"><span className={selected.available_count > 0 ? "availability" : "availability full"}>{selected.available_count > 0 ? `${selected.available_count} ${selected.category === "ITEM" ? "units" : "places"} available` : "Currently full · waitlist open"}</span>
            {session?.user.id === selected.owner_id ? <><p>This is your listing.</p>{!selected.image_path && <form className="detail-image-form" onSubmit={addDetailImage}><label>Add a photo<input accept="image/jpeg,image/png,image/webp" onChange={(event) => setDetailImageFile(event.target.files?.[0] ?? null)} type="file" /></label>{detailImagePreview && <img className="image-preview" alt="Selected photo preview" src={detailImagePreview} />}<button className="secondary-button" disabled={busy || !detailImageFile} type="submit">Upload photo</button></form>}</> : selectedReservation ? <><p className="booking-state">{selectedReservation.status === "PENDING" ? `Your hold needs confirmation by ${dateText(selectedReservation.expires_at)}.` : "You have a confirmed reservation."}</p><button className="button button-confirm" onClick={() => navigate("activity")} type="button">View your reservation</button></> : selectedWaitlist ? <><p className="booking-state">{selectedWaitlist.status === "OFFERED" ? "A place opened for you. Confirm the hold in My activity." : `You are on the waitlist at position ${selectedWaitlist.position ?? "—"}.`}</p><button className="button button-confirm" onClick={() => navigate("activity")} type="button">View your waitlist place</button></> : <><button className="button booking-button" disabled={busy} onClick={() => action(selected.available_count > 0 ? `/listings/${selected.id}/reservations` : `/listings/${selected.id}/waitlist`, selected.available_count > 0 ? "Your hold is ready to confirm in My activity." : "You joined the waitlist. Check My activity for updates.")} type="button">{busy ? "Working…" : !session ? "Sign in to continue" : selected.available_count > 0 ? `Hold one ${selected.category === "ITEM" ? "unit" : "place"}` : "Join the waitlist"}</button><p className="booking-help">{selected.available_count > 0 ? "Your hold is temporary. Confirm it before the deadline shown in My activity; you can cancel a confirmed reservation there." : "If a place opens, you will get an in-app offer with a confirmation deadline."}</p></>}
            <small>Availability can change while you browse.</small>
          </div>
        </div></div>}
      </section>}

      {screen === "login" && <section className="form-page"><div className="form-intro"><p className="eyebrow">Welcome back</p><h1>Sign in to join in.</h1><p>Browse freely, then sign in to reserve, join a waitlist, or post a listing.</p></div><form className="form-card" onSubmit={login}>
        <label>Email<input autoComplete="username" onChange={(event) => setEmail(event.target.value)} required type="email" value={email} /></label><label>Password<input autoComplete="current-password" onChange={(event) => setPassword(event.target.value)} required type="password" value={password} /></label>
        <button className="button" disabled={busy} type="submit">{busy ? "Signing in…" : "Sign in"}</button><p className="form-hint">Demo accounts: alex@example.test, sam@example.test, taylor@example.test, and hima@example.test. Use the password set in your local environment; sign-up is not available yet.</p>
      </form></section>}

      {screen === "create" && session && <section className="form-page create-page"><div className="form-intro"><p className="eyebrow">Contribute something</p><h1>Post a listing.</h1><p>Share an item, offer a service time slot, or bring people together for an activity.</p></div><form className="form-card" onSubmit={createListing}>
        <label>Category<select onChange={(event) => setCategory(event.target.value as Category)} value={category}><option value="ITEM">Item</option><option value="SERVICE">Service</option><option value="ACTIVITY">Activity</option></select></label>
        <label>Title<input maxLength={120} onChange={(event) => setTitle(event.target.value)} required value={title} /></label><label>Description<textarea onChange={(event) => setDescription(event.target.value)} required rows={4} value={description} /></label>
        <label>Neighborhood or meeting area <span className="optional">(optional; avoid an exact address)</span><input maxLength={120} onChange={(event) => setLocation(event.target.value)} placeholder="e.g. Central Boulder or Online" value={location} /></label>
        <div className="form-two"><label>{category === "ITEM" ? "Number of units" : "Number of places"}<input min="1" onChange={(event) => setCapacity(event.target.value)} required type="number" value={capacity} /></label>{category === "ITEM" && <label>Offer type<select onChange={(event) => setMode(event.target.value as OfferMode)} value={mode}><option value="DONATE">Donate</option><option value="SHARE">Share</option><option value="SALE">Sell</option></select></label>}</div>
        {category === "ITEM" ? <label>Price in dollars <span className="optional">(optional, informational)</span><input min="0" onChange={(event) => setPrice(event.target.value)} placeholder="0.00" step="0.01" type="number" value={price} /></label> : <div className="form-two"><label>Starts<input onChange={(event) => setStartsAt(event.target.value)} required type="datetime-local" value={startsAt} /></label><label>Ends<input min={startsAt} onChange={(event) => setEndsAt(event.target.value)} required type="datetime-local" value={endsAt} /></label></div>}
        <label>Photo <span className="optional">(optional, JPEG/PNG/WebP up to 5 MB)</span><input accept="image/jpeg,image/png,image/webp" onChange={(event) => setImageFile(event.target.files?.[0] ?? null)} type="file" /></label>{imagePreview && <img className="image-preview" alt="Selected photo preview" src={imagePreview} />}
        <button className="button button-accent" disabled={busy} type="submit">{busy ? "Posting…" : "Post listing"}</button>
      </form></section>}

      {screen === "activity" && session && <section className="content-section activity-section"><div className="section-heading"><div><p className="eyebrow">Your place in the community</p><h1>My activity</h1></div><div className="activity-controls">{historyCount > 0 && <button className="secondary-button" onClick={() => setShowHistory((value) => !value)} type="button">{showHistory ? "Hide history" : `Show history (${historyCount})`}</button>}<button className="secondary-button" onClick={() => setRefreshKey((value) => value + 1)} type="button">Refresh</button></div></div>
        {loading ? <p className="state-card">Loading your activity…</p> : <div className="activity-grid"><div className="activity-main">
          <section className="activity-panel"><h2>Reservations</h2>{currentReservations.length === 0 ? <p className="muted">{showHistory ? "No reservations yet." : "No current reservations."}</p> : currentReservations.map((reservation) => <article id={`reservation-${reservation.id}`} className={`activity-row ${reservation.status === "PENDING" ? "needs-action" : ""}`} key={reservation.id}><div><button className="row-title" onClick={() => openListing(reservation.listing_id)} type="button">{reservation.listing_title}</button><p>{reservation.status === "PENDING" ? `Confirm this hold before ${dateText(reservation.expires_at)}` : reservation.status === "CONFIRMED" ? "Confirmed · Cancel in My activity if plans change." : `Created ${dateText(reservation.created_at)}`}</p></div><div className="row-actions"><span className={`status status-${reservation.status.toLowerCase()}`}>{reservation.status.toLowerCase()}</span>{reservation.status === "PENDING" && <button className="button button-confirm button-compact" disabled={busy} onClick={() => action(`/reservations/${reservation.id}/confirm`, "Reservation confirmed.")} type="button">Confirm hold</button>}{(reservation.status === "PENDING" || reservation.status === "CONFIRMED") && <button className="text-button danger-button" disabled={busy} onClick={() => action(`/reservations/${reservation.id}/cancel`, "Reservation cancelled.")} type="button">Cancel</button>}</div></article>)}</section>
          <section className="activity-panel"><h2>Waitlist</h2>{currentWaitlist.length === 0 ? <p className="muted">{showHistory ? "You have not joined a waitlist." : "No current waitlist entries."}</p> : currentWaitlist.map((entry) => <article className={`activity-row ${entry.status === "OFFERED" ? "needs-action" : ""}`} key={entry.id}><div><button className="row-title" onClick={() => openListing(entry.listing_id)} type="button">{entry.listing_title}</button><p>{entry.status === "WAITING" ? `Position ${entry.position ?? "—"}` : entry.status === "OFFERED" ? "A hold is ready. Confirm it in Reservations above before it expires." : entry.status === "CANCELLED" ? "Offer ended. Join again to return to the queue." : "Reservation confirmed."}</p></div><span className={`status status-${entry.status.toLowerCase()}`}>{entry.status.toLowerCase()}</span></article>)}</section>
        </div><section className="activity-panel notifications-panel"><h2>Notifications</h2>{notifications.length === 0 ? <p className="muted">No notifications yet.</p> : notifications.map((notification) => <article className="notification" key={notification.id}><span className="notification-dot" aria-hidden="true" /><div><button className="row-title" onClick={() => openListing(notification.listing_id)} type="button">{notification.listing_title}</button><p>{notificationText(notification)}</p><small>{dateText(notification.created_at)}</small>{notification.kind === "WAITLIST_OFFERED" && notification.reservation_status === "PENDING" && (!notification.reservation_expires_at || new Date(notification.reservation_expires_at).getTime() > Date.now()) && <button className="notification-action" onClick={() => document.getElementById(`reservation-${notification.reservation_id}`)?.scrollIntoView({ behavior: "smooth", block: "center" })} type="button">Go to hold →</button>}</div></article>)}</section></div>}
      </section>}
    </main><footer className="site-footer"><span>CommunityHub</span><span>Share what you can. Find what you need.</span></footer>
  </div>;
}
