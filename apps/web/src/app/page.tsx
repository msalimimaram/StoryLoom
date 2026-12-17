"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import ChapterEditor, { EditableChapter } from "./ChapterEditor";

type Book = {
  id: string;
  owner_id: number;
  title: string;
  description: string;
  language: string;
  status: string;
  ai_processing_policy: "device_only" | "trusted_server" | "hybrid";
  revision_number: number;
  updated_at: string;
};
type Chapter = EditableChapter & { summary?: string };
type Stage = { id: string; book: string; key: string; title: string; position: number; status: string; notes: string };
type Note = { id: string; book: string | null; chapter: string | null; title: string; body: string; pinned: boolean; updated_at: string };
type Member = { id: string; username: string; email: string; role: "editor" | "commenter" | "reader" };
type Publication = { id: string; slug: string; title: string; access_type: "free" | "paid" | "subscription"; price_minor: number; currency: string; is_listed: boolean };
type User = { id: number; username: string; email: string };

const copy = {
  en: {
    tagline: "A studio for stories that matter", welcome: "Your next book starts here.",
    intro: "A thoughtful workspace for shaping ideas, writing freely, and publishing with care.",
    login: "Sign in", register: "Create account", username: "Username", email: "Email", password: "Password",
    continue: "Continue", create: "Create account", signout: "Sign out", library: "Your library",
    newBook: "New book", bookTitle: "Book title", createBook: "Create book", chapters: "Chapters",
    newChapter: "Add a chapter", chapterTitle: "Chapter title", workflow: "Writing journey",
    private: "Private workspace", noBooks: "Your library is waiting for its first story.",
    chooseBook: "Choose a book to open your workspace.", loading: "Loading your studio…",
    back: "Back to library", backToChapters: "Back to chapters", error: "Something went wrong. Please try again.",
    noChapters: "No chapters yet. Start anywhere.", revision: "Revision",
    notes: "Notes & ideas", newNote: "Add note", noteTitle: "Note title", noteBody: "Capture an idea…",
    collaborators: "Collaborators", addCollaborator: "Add collaborator", identity: "Username or email",
    standaloneNotes: "Quick notes",
    aiPolicy: "AI privacy", deviceOnly: "Device only", trustedServer: "Trusted server", hybrid: "Hybrid",
    aiPolicyNotice: "Trusted server mode sends this manuscript to your StoryLoom AI server for processing.",
    exportBook: "Export book", exporting: "Preparing…", exportReady: "Export ready", explore: "Explore books",
    publishing: "Public publishing", publicSlug: "Public URL slug", accessType: "Access", freeAccess: "Free", paidAccess: "Paid", subscriptionAccess: "Subscription", price: "Price", currency: "Currency", publish: "Publish / update", unpublish: "Unpublish", publicPage: "Open public page", publishingBusy: "Publishing…", publicationSaved: "Publication settings saved",
    role: "Role", editor: "Editor", commenter: "Commenter", reader: "Reader", remove: "Remove",
  },
  fa: {
    tagline: "استودیویی برای داستان‌هایی که اهمیت دارند", welcome: "کتاب بعدی تو از اینجا آغاز می‌شود.",
    intro: "فضایی هوشمند برای پرورش ایده‌ها، نوشتن آزادانه و انتشار حرفه‌ای آثار.",
    login: "ورود", register: "ساخت حساب", username: "نام کاربری", email: "ایمیل", password: "گذرواژه",
    continue: "ادامه", create: "ساخت حساب", signout: "خروج", library: "کتابخانه شما",
    newBook: "کتاب جدید", bookTitle: "عنوان کتاب", createBook: "ساخت کتاب", chapters: "فصل‌ها",
    newChapter: "افزودن فصل", chapterTitle: "عنوان فصل", workflow: "مسیر نویسندگی",
    private: "فضای خصوصی", noBooks: "کتابخانه شما منتظر اولین داستان است.",
    chooseBook: "برای ورود به فضای کار، یک کتاب انتخاب کنید.", loading: "در حال آماده‌سازی استودیو…",
    back: "بازگشت به کتابخانه", backToChapters: "بازگشت به فصل‌ها", error: "مشکلی رخ داد. دوباره تلاش کنید.",
    noChapters: "هنوز فصلی وجود ندارد. از هر نقطه‌ای شروع کنید.", revision: "نسخه",
    notes: "یادداشت‌ها و ایده‌ها", newNote: "افزودن یادداشت", noteTitle: "عنوان یادداشت", noteBody: "ایده‌ای را ثبت کنید…",
    collaborators: "همکاران", addCollaborator: "افزودن همکار", identity: "نام کاربری یا ایمیل",
    standaloneNotes: "یادداشت‌های مستقل",
    aiPolicy: "حریم خصوصی هوش مصنوعی", deviceOnly: "فقط دستگاه", trustedServer: "سرور مورد اعتماد", hybrid: "ترکیبی",
    aiPolicyNotice: "در حالت سرور مورد اعتماد، متن این کتاب برای پردازش به سرور هوش مصنوعی StoryLoom ارسال می‌شود.",
    exportBook: "خروجی کتاب", exporting: "در حال آماده‌سازی…", exportReady: "فایل آماده شد", explore: "کاوش کتاب‌ها",
    publishing: "انتشار عمومی", publicSlug: "نشانی عمومی", accessType: "نوع دسترسی", freeAccess: "رایگان", paidAccess: "پولی", subscriptionAccess: "اشتراکی", price: "قیمت", currency: "واحد پول", publish: "انتشار / به‌روزرسانی", unpublish: "لغو انتشار", publicPage: "مشاهده صفحه عمومی", publishingBusy: "در حال انتشار…", publicationSaved: "تنظیمات انتشار ذخیره شد",
    role: "نقش", editor: "ویرایشگر", commenter: "نظر‌دهنده", reader: "خواننده", remove: "حذف",
  },
};

export default function HomePage() {
  const [locale, setLocale] = useState<"en" | "fa">("en");
  const t = copy[locale];
  const [user, setUser] = useState<User | null>(null);
  const [books, setBooks] = useState<Book[]>([]);
  const [selected, setSelected] = useState<Book | null>(null);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [selectedChapter, setSelectedChapter] = useState<Chapter | null>(null);
  const [stages, setStages] = useState<Stage[]>([]);
  const [notes, setNotes] = useState<Note[]>([]);
  const [standaloneNotes, setStandaloneNotes] = useState<Note[]>([]);
  const [standaloneTitle, setStandaloneTitle] = useState("");
  const [standaloneBody, setStandaloneBody] = useState("");
  const [members, setMembers] = useState<Member[]>([]);
  const [memberIdentity, setMemberIdentity] = useState("");
  const [memberRole, setMemberRole] = useState<Member["role"]>("reader");
  const [exportFormat, setExportFormat] = useState<"md" | "docx" | "pdf" | "epub">("epub");
  const [exportBusy, setExportBusy] = useState(false);
  const [exportMessage, setExportMessage] = useState("");
  const [publication, setPublication] = useState<Publication | null>(null);
  const [publicationSlug, setPublicationSlug] = useState("");
  const [publicationAccess, setPublicationAccess] = useState<"free" | "paid" | "subscription">("free");
  const [publicationPrice, setPublicationPrice] = useState("4.99");
  const [publicationCurrency, setPublicationCurrency] = useState("EUR");
  const [publicationBusy, setPublicationBusy] = useState(false);
  const [publicationMessage, setPublicationMessage] = useState("");
  const [noteTitle, setNoteTitle] = useState("");
  const [noteBody, setNoteBody] = useState("");
  const [mode, setMode] = useState<"login" | "register">("login");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [bookTitle, setBookTitle] = useState("");
  const [chapterTitle, setChapterTitle] = useState("");

  const selectedBookId = selected?.id;

  const loadWorkspace = useCallback(async () => {
    const [meResponse, booksResponse, notesResponse] = await Promise.all([
      fetch("/api/auth/me", { cache: "no-store" }),
      fetch("/api/books", { cache: "no-store" }),
      fetch("/api/notes", { cache: "no-store" }),
    ]);
    if (!meResponse.ok || !booksResponse.ok || !notesResponse.ok) throw new Error("AUTH_REQUIRED");
    const me = await meResponse.json();
    const library = await booksResponse.json();
    const accountNotes = await notesResponse.json() as Note[];
    setUser(me);
    setBooks(library);
    setStandaloneNotes(accountNotes.filter((note) => !note.book));
  }, []);

  useEffect(() => {
    loadWorkspace().catch(() => setUser(null));
  }, [loadWorkspace]);

  useEffect(() => {
    if (!selectedBookId) {
      setChapters([]);
      setStages([]);
      setNotes([]);
      setMembers([]);
      setSelectedChapter(null);
      return;
    }
    setSelectedChapter(null);
    setPublication(null);
    setPublicationMessage("");
    Promise.all([
      fetch("/api/chapters", { cache: "no-store" }).then((r) => r.ok ? r.json() : []),
      fetch("/api/workflow-stages", { cache: "no-store" }).then((r) => r.ok ? r.json() : []),
      fetch("/api/notes", { cache: "no-store" }).then((r) => r.ok ? r.json() : []),
      fetch(`/api/books/${selectedBookId}/members`, { cache: "no-store" }).then((r) => r.ok ? r.json() : []),
      fetch(`/api/books/${selectedBookId}/publication`, { cache: "no-store" }).then((r) => r.ok ? r.json() : null),
    ]).then(([allChapters, allStages, allNotes, allMembers, currentPublication]) => {
      setChapters((allChapters as Chapter[]).filter((item) => item.book === selectedBookId));
      setStages((allStages as Stage[]).filter((item) => item.book === selectedBookId));
      setNotes((allNotes as Note[]).filter((item) => item.book === selectedBookId));
      setStandaloneNotes((allNotes as Note[]).filter((item) => !item.book));
      setMembers(allMembers as Member[]);
      setPublication(currentPublication as Publication | null);
      if (currentPublication) {
        setPublicationSlug((currentPublication as Publication).slug);
        setPublicationAccess((currentPublication as Publication).access_type);
        setPublicationPrice(((currentPublication as Publication).price_minor / 100).toFixed(2));
        setPublicationCurrency((currentPublication as Publication).currency);
      } else {
        setPublicationSlug("");
        setPublicationAccess("free");
        setPublicationPrice("4.99");
        setPublicationCurrency("EUR");
      }
    }).catch(() => setError(t.error));
  }, [selectedBookId, t.error]);

  const completedStages = useMemo(() => stages.filter((stage) => stage.status === "completed").length, [stages]);

  const handleChapterSaved = useCallback((updated: EditableChapter) => {
    setSelectedChapter(updated);
    setChapters((previous) => previous.map((item) => item.id === updated.id ? { ...item, ...updated } : item));
  }, []);

  async function handleAuth(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const form = new FormData(event.currentTarget);
    const payload = Object.fromEntries(form.entries());
    try {
      if (mode === "register") {
        const registration = await fetch("/api/auth/register", {
          method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(payload),
        });
        if (!registration.ok) {
          const data = await registration.json();
          throw new Error(JSON.stringify(data));
        }
      }
      const login = await fetch("/api/auth/login", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ username: payload.username, password: payload.password }),
      });
      if (!login.ok) {
        const data = await login.json();
        throw new Error(JSON.stringify(data));
      }
      await loadWorkspace();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : t.error);
    } finally {
      setBusy(false);
    }
  }

  async function createBook(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!bookTitle.trim()) return;
    setBusy(true); setError("");
    try {
      const response = await fetch("/api/books", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ title: bookTitle.trim(), language: locale }),
      });
      if (!response.ok) throw new Error(await response.text());
      const book = await response.json() as Book;
      setBooks((previous) => [book, ...previous]);
      setSelected(book);
      setBookTitle("");
    } catch (reason) { setError(reason instanceof Error ? reason.message : t.error); }
    finally { setBusy(false); }
  }

  async function refreshSelectedBook() {
    if (!selected) return;
    const response = await fetch(`/api/books/${selected.id}`, { cache: "no-store" });
    if (response.ok) {
      const updated = await response.json() as Book;
      setSelected(updated);
      setBooks((previous) => previous.map((item) => item.id === updated.id ? updated : item));
    }
  }

  async function publishSelectedBook() {
    if (!selected) return;
    setPublicationBusy(true); setPublicationMessage(""); setError("");
    try {
      const response = await fetch(`/api/books/${selected.id}/publish`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({
          slug: publicationSlug,
          access_type: publicationAccess,
          price_minor: publicationAccess === "free" ? 0 : Math.round(Number(publicationPrice) * 100),
          currency: publicationCurrency,
        }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || t.error);
      setPublication(result as Publication);
      await refreshSelectedBook();
      setPublicationMessage(t.publicationSaved);
    } catch (reason) { setError(reason instanceof Error ? reason.message : t.error); }
    finally { setPublicationBusy(false); }
  }

  async function unpublishSelectedBook() {
    if (!selected) return;
    setPublicationBusy(true); setPublicationMessage(""); setError("");
    try {
      const response = await fetch(`/api/books/${selected.id}/unpublish`, { method: "POST" });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || t.error);
      setPublication(result as Publication);
      await refreshSelectedBook();
      setPublicationMessage(t.exportReady);
    } catch (reason) { setError(reason instanceof Error ? reason.message : t.error); }
    finally { setPublicationBusy(false); }
  }

  async function exportBook() {
    if (!selected) return;
    setExportBusy(true); setExportMessage(""); setError("");
    try {
      const created = await fetch(`/api/books/${selected.id}/exports`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ format: exportFormat }),
      });
      const artifact = await created.json() as { id: string; file_name: string; detail?: string };
      if (!created.ok) throw new Error(artifact.detail || t.error);
      const downloaded = await fetch(`/api/books/${selected.id}/exports/${artifact.id}/download`);
      if (!downloaded.ok) throw new Error(t.error);
      const blob = await downloaded.blob();
      const objectUrl = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = objectUrl;
      anchor.download = artifact.file_name;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1500);
      setExportMessage(t.exportReady);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : t.error);
    } finally {
      setExportBusy(false);
    }
  }

  async function updateAiPolicy(policy: Book["ai_processing_policy"]) {
    if (!selected || selected.ai_processing_policy === policy) return;
    setBusy(true); setError("");
    try {
      const response = await fetch(`/api/books/${selected.id}`, {
        method: "PATCH", headers: { "content-type": "application/json" },
        body: JSON.stringify({ ai_processing_policy: policy, expected_revision: selected.revision_number }),
      });
      if (!response.ok) throw new Error(await response.text());
      const updated = await response.json() as Book;
      setSelected(updated);
      setBooks((previous) => previous.map((item) => item.id === updated.id ? updated : item));
    } catch (reason) { setError(reason instanceof Error ? reason.message : t.error); }
    finally { setBusy(false); }
  }

  async function createChapter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !chapterTitle.trim()) return;
    setBusy(true); setError("");
    try {
      const response = await fetch("/api/chapters", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ book: selected.id, title: chapterTitle.trim(), position: chapters.length }),
      });
      if (!response.ok) throw new Error(await response.text());
      const chapter = await response.json() as Chapter;
      setChapters((previous) => [...previous, chapter]);
      setSelectedChapter(chapter);
      setChapterTitle("");
    } catch (reason) { setError(reason instanceof Error ? reason.message : t.error); }
    finally { setBusy(false); }
  }

  async function createNote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !noteTitle.trim() && !noteBody.trim()) return;
    setBusy(true); setError("");
    try {
      const response = await fetch("/api/notes", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ book: selected.id, title: noteTitle.trim(), body: noteBody.trim() }),
      });
      if (!response.ok) throw new Error(await response.text());
      const note = await response.json() as Note;
      setNotes((previous) => [note, ...previous]);
      setNoteTitle(""); setNoteBody("");
    } catch (reason) { setError(reason instanceof Error ? reason.message : t.error); }
    finally { setBusy(false); }
  }

  async function createStandaloneNote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!standaloneTitle.trim() && !standaloneBody.trim()) return;
    setBusy(true); setError("");
    try {
      const response = await fetch("/api/notes", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ title: standaloneTitle.trim(), body: standaloneBody.trim() }),
      });
      if (!response.ok) throw new Error(await response.text());
      const note = await response.json() as Note;
      setStandaloneNotes((previous) => [note, ...previous]);
      setStandaloneTitle(""); setStandaloneBody("");
    } catch (reason) { setError(reason instanceof Error ? reason.message : t.error); }
    finally { setBusy(false); }
  }

  async function addCollaborator(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !memberIdentity.trim()) return;
    setBusy(true); setError("");
    try {
      const response = await fetch(`/api/books/${selected.id}/members`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ username: memberIdentity.trim(), role: memberRole }),
      });
      if (!response.ok) throw new Error(await response.text());
      const member = await response.json() as Member;
      setMembers((previous) => [...previous.filter((item) => item.id !== member.id), member]);
      setMemberIdentity("");
    } catch (reason) { setError(reason instanceof Error ? reason.message : t.error); }
    finally { setBusy(false); }
  }

  async function removeCollaborator(member: Member) {
    if (!selected) return;
    const response = await fetch(`/api/books/${selected.id}/members/${member.id}`, { method: "DELETE" });
    if (response.ok) setMembers((previous) => previous.filter((item) => item.id !== member.id));
    else setError(t.error);
  }

  async function deleteNote(note: Note) {
    const response = await fetch(`/api/notes/${note.id}`, { method: "DELETE" });
    if (response.ok) {
      setNotes((previous) => previous.filter((item) => item.id !== note.id));
      setStandaloneNotes((previous) => previous.filter((item) => item.id !== note.id));
    } else setError(t.error);
  }

  async function updateStage(stage: Stage) {
    const status = stage.status === "completed" ? "in_progress" : "completed";
    const response = await fetch(`/api/workflow-stages/${stage.id}`, {
      method: "PATCH", headers: { "content-type": "application/json" }, body: JSON.stringify({ status }),
    });
    if (!response.ok) { setError(t.error); return; }
    const updated = await response.json() as Stage;
    setStages((previous) => previous.map((item) => item.id === updated.id ? updated : item));
  }

  async function signOut() {
    await fetch("/api/auth/logout", { method: "POST" });
    setUser(null); setBooks([]); setSelected(null); setSelectedChapter(null); setStandaloneNotes([]);
  }

  return (
    <main className={locale === "fa" ? "app-shell rtl" : "app-shell"} dir={locale === "fa" ? "rtl" : "ltr"}>
      <header className="topbar">
        <a className="brand" href="/"><span className="brand-mark">S</span> storyloom</a>
        <div className="topbar-right">
          <span className="topbar-caption">{t.tagline}</span>
          <a className="topbar-explore" href="/explore">{t.explore}</a>
          <button className="language-toggle" onClick={() => setLocale(locale === "en" ? "fa" : "en")}>{locale === "en" ? "فارسی" : "English"}</button>
          {user && <button className="quiet-button" onClick={signOut}>{t.signout}</button>}
        </div>
      </header>

      {!user ? (
        <section className="auth-layout">
          <div className="auth-story">
            <div className="eyebrow"><span className="live-dot" /> THE CREATIVE WORKSPACE</div>
            <h1>{t.welcome}</h1>
            <p>{t.intro}</p>
            <div className="auth-art"><div className="art-ring ring-a"/><div className="art-ring ring-b"/><div className="art-book"><span>STORY<br/><i>LOOM</i></span></div><div className="art-note">A world, unfolding.</div></div>
          </div>
          <form className="auth-card" onSubmit={handleAuth}>
            <div className="eyebrow">{mode === "login" ? "WELCOME BACK" : "YOUR WRITING JOURNEY"}</div>
            <h2>{mode === "login" ? t.login : t.register}</h2>
            <label>{t.username}<input name="username" autoComplete="username" required minLength={3}/></label>
            {mode === "register" && <label>{t.email}<input name="email" type="email" autoComplete="email" required/></label>}
            <label>{t.password}<input name="password" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} required minLength={10}/></label>
            {error && <p className="error-message">{error}</p>}
            <button className="solid-button" disabled={busy}>{busy ? "…" : mode === "login" ? t.continue : t.create}<span>→</span></button>
            <button type="button" className="switch-mode" onClick={() => {setMode(mode === "login" ? "register" : "login");setError("");}}>
              {mode === "login" ? t.register : t.login}
            </button>
          </form>
        </section>
      ) : (
        <section className="workspace">
          <aside className="library-panel">
            <div className="panel-kicker">{t.private}</div>
            <h1>{t.library}</h1>
            <form className="new-book-form" onSubmit={createBook}>
              <input value={bookTitle} onChange={(e) => setBookTitle(e.target.value)} placeholder={t.bookTitle} aria-label={t.bookTitle}/>
              <button className="solid-button" disabled={busy || !bookTitle.trim()}>{t.newBook} <span>+</span></button>
            </form>
            <div className="book-list">
              {books.map((book) => <button key={book.id} className={selected?.id === book.id ? "book-item active" : "book-item"} onClick={() => {setSelected(book);setSelectedChapter(null);}}>
                <span className="book-item-icon">▤</span><span className="book-item-copy"><strong>{book.title}</strong><small>{t.revision} {book.revision_number}</small></span><span className="book-item-arrow">↗</span>
              </button>)}
              {books.length === 0 && <p className="empty-copy">{t.noBooks}</p>}
            </div>
            <section className="quick-notes">
              <div className="card-heading"><h3>{t.standaloneNotes}</h3><span>{standaloneNotes.length.toString().padStart(2, "0")}</span></div>
              <form onSubmit={createStandaloneNote}>
                <input value={standaloneTitle} onChange={(e) => setStandaloneTitle(e.target.value)} placeholder={t.noteTitle} aria-label={t.noteTitle}/>
                <textarea value={standaloneBody} onChange={(e) => setStandaloneBody(e.target.value)} placeholder={t.noteBody} rows={2} aria-label={t.noteBody}/>
                <button disabled={busy || (!standaloneTitle.trim() && !standaloneBody.trim())}>+</button>
              </form>
              {standaloneNotes.slice(0, 5).map((note) => <article className="quick-note-item" key={note.id}>
                <strong>{note.title || t.notes}</strong><p>{note.body}</p><button onClick={() => void deleteNote(note)}>×</button>
              </article>)}
            </section>
          </aside>
          <section className="book-workspace">
            {selected ? <>
              <div className="workspace-heading">
                <button className="back-link" onClick={() => selectedChapter ? setSelectedChapter(null) : setSelected(null)}>
                  ← {selectedChapter ? t.backToChapters : t.back}
                </button>
                <span className="panel-kicker">{selected.language.toUpperCase()} · {selected.status.toUpperCase()}</span>
                <h2>{selectedChapter ? selectedChapter.title : selected.title}</h2>
                <p>{t.revision} {selectedChapter?.revision_number ?? selected.revision_number} · {new Date(selected.updated_at).toLocaleDateString(locale === "fa" ? "fa-IR" : "en-US")}</p>
                <div className="workspace-toolbar">
                  {(selected.owner_id === user.id || members.some((member) => member.username === user.username && member.role === "editor")) && <div className="export-controls">
                    <select value={exportFormat} onChange={(event) => setExportFormat(event.target.value as typeof exportFormat)} aria-label="Export format">
                      <option value="epub">EPUB</option><option value="pdf">PDF</option><option value="docx">DOCX</option><option value="md">Markdown</option>
                    </select>
                    <button className="history-button" onClick={() => void exportBook()} disabled={exportBusy}>{exportBusy ? t.exporting : t.exportBook}</button>
                    {exportMessage && <small>{exportMessage}</small>}
                  </div>}
                </div>
                {selected.owner_id === user.id && <section className="publication-settings">
                  <div className="card-heading"><h3>{t.publishing}</h3><span>{publication?.is_listed ? "PUBLIC" : "PRIVATE"}</span></div>
                  <label>{t.publicSlug}<input value={publicationSlug} onChange={(event) => setPublicationSlug(event.target.value)} placeholder="my-book-title" /></label>
                  <div className="publication-settings-row">
                    <label>{t.accessType}
                      <select value={publicationAccess} onChange={(event) => setPublicationAccess(event.target.value as typeof publicationAccess)}>
                        <option value="free">{t.freeAccess}</option><option value="paid">{t.paidAccess}</option><option value="subscription">{t.subscriptionAccess}</option>
                      </select>
                    </label>
                    {publicationAccess !== "free" && <label>{t.price}<input type="number" min="0.01" step="0.01" value={publicationPrice} onChange={(event) => setPublicationPrice(event.target.value)}/></label>}
                    <label>{t.currency}<input maxLength={3} value={publicationCurrency} onChange={(event) => setPublicationCurrency(event.target.value.toUpperCase())}/></label>
                  </div>
                  <div className="publication-settings-actions">
                    <button className="solid-button" onClick={() => void publishSelectedBook()} disabled={publicationBusy || !publicationSlug.trim()}>{publicationBusy ? t.publishingBusy : t.publish}</button>
                    {publication?.is_listed && <button className="history-button" onClick={() => void unpublishSelectedBook()} disabled={publicationBusy}>{t.unpublish}</button>}
                    {publication?.is_listed && <a className="publication-public-link" href={`/publications/${publication.slug}`} target="_blank" rel="noreferrer">{t.publicPage} ↗</a>}
                    {publicationMessage && <small>{publicationMessage}</small>}
                  </div>
                </section>}
                <div className="ai-policy-control">
                  <label>{t.aiPolicy}
                    <select value={selected.ai_processing_policy} disabled={busy || selected.owner_id !== user.id} onChange={(event) => void updateAiPolicy(event.target.value as Book["ai_processing_policy"])}>
                      <option value="device_only">{t.deviceOnly}</option>
                      <option value="trusted_server">{t.trustedServer}</option>
                      <option value="hybrid">{t.hybrid}</option>
                    </select>
                  </label>
                  {selected.ai_processing_policy !== "device_only" && <small>{t.aiPolicyNotice}</small>}
                </div>
              </div>
              {selectedChapter ? (
                <ChapterEditor
                  key={selectedChapter.id}
                  chapter={selectedChapter}
                  locale={locale}
                  userId={user.id}
                  aiEnabled={selected.ai_processing_policy !== "device_only"}
                  canComment={selected.owner_id === user.id || members.some((member) => member.username === user.username && ["editor", "commenter"].includes(member.role))}
                  canResolve={selected.owner_id === user.id || members.some((member) => member.username === user.username && member.role === "editor")}
                  onSaved={handleChapterSaved}
                />
              ) : (
                <div className="workspace-grid">
                  <section className="workspace-card">
                    <div className="card-heading"><h3>{t.chapters}</h3><span>{chapters.length.toString().padStart(2, "0")}</span></div>
                    <div className="chapter-list">
                      {chapters.map((chapter, index) => <button className="chapter-item chapter-button" key={chapter.id} onClick={() => setSelectedChapter(chapter)}>
                        <span>{String(index + 1).padStart(2, "0")}</span><strong>{chapter.title}</strong><span>↗</span>
                      </button>)}
                      {chapters.length === 0 && <p className="empty-copy">{t.noChapters}</p>}
                    </div>
                    <form className="inline-create" onSubmit={createChapter}>
                      <input value={chapterTitle} onChange={(e) => setChapterTitle(e.target.value)} placeholder={t.chapterTitle} aria-label={t.chapterTitle}/>
                      <button disabled={busy || !chapterTitle.trim()} aria-label={t.newChapter}>+</button>
                    </form>
                  </section>
                  <section className="workspace-card journey-card">
                    <div className="card-heading"><h3>{t.workflow}</h3><span>{completedStages}/{stages.length}</span></div>
                    <div className="progress-track"><span style={{width: stages.length ? `${completedStages / stages.length * 100}%` : "0%"}}/></div>
                    <div className="stage-list">
                      {stages.map((stage) => <button key={stage.id} className="stage-item" onClick={() => updateStage(stage)}>
                        <span className={stage.status === "completed" ? "stage-check checked" : "stage-check"}>{stage.status === "completed" ? "✓" : ""}</span><span>{stage.title}</span>
                      </button>)}
                    </div>
                  </section>
                  <section className="workspace-card notes-card">
                    <div className="card-heading"><h3>{t.notes}</h3><span>{notes.length.toString().padStart(2, "0")}</span></div>
                    <form className="note-create" onSubmit={createNote}>
                      <input value={noteTitle} onChange={(e) => setNoteTitle(e.target.value)} placeholder={t.noteTitle} aria-label={t.noteTitle}/>
                      <textarea value={noteBody} onChange={(e) => setNoteBody(e.target.value)} placeholder={t.noteBody} rows={2} aria-label={t.noteBody}/>
                      <button className="solid-button" disabled={busy || (!noteTitle.trim() && !noteBody.trim())}>{t.newNote}<span>+</span></button>
                    </form>
                    <div className="note-list">
                      {notes.map((note) => <article className="note-item" key={note.id}>
                        <div><strong>{note.title || t.notes}</strong><button onClick={() => void deleteNote(note)} aria-label="Delete note">×</button></div>
                        <p>{note.body}</p>
                      </article>)}
                    </div>
                  </section>
                  <section className="workspace-card collaborator-card">
                    <div className="card-heading"><h3>{t.collaborators}</h3><span>{members.length.toString().padStart(2, "0")}</span></div>
                    {selected.owner_id === user.id && <form className="member-create" onSubmit={addCollaborator}>
                      <input value={memberIdentity} onChange={(e) => setMemberIdentity(e.target.value)} placeholder={t.identity} aria-label={t.identity}/>
                      <select value={memberRole} onChange={(e) => setMemberRole(e.target.value as Member["role"])} aria-label={t.role}>
                        <option value="reader">{t.reader}</option><option value="commenter">{t.commenter}</option><option value="editor">{t.editor}</option>
                      </select>
                      <button className="solid-button" disabled={busy || !memberIdentity.trim()}>{t.addCollaborator}<span>+</span></button>
                    </form>}
                    <div className="member-list">
                      {members.map((member) => <div className="member-item" key={member.id}>
                        <span className="member-avatar">{member.username.slice(0, 1).toUpperCase()}</span>
                        <div><strong>{member.username}</strong><small>{member.email} · {t[member.role]}</small></div>
                        {selected.owner_id === user.id && <button onClick={() => void removeCollaborator(member)} aria-label={t.remove}>×</button>}
                      </div>)}
                      {members.length === 0 && <p className="empty-copy">—</p>}
                    </div>
                  </section>
                </div>
              )}
            </> : <div className="empty-workspace"><span className="empty-symbol">✳</span><h2>{t.chooseBook}</h2><p>{t.intro}</p></div>}
            {error && <p className="error-message workspace-error">{error}</p>}
          </section>
        </section>
      )}
      <footer className="app-footer"><span>STORYLOOM · {new Date().getFullYear()}</span><span>Made for the love of making.</span></footer>
    </main>
  );
}
