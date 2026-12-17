"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import katex from "katex";

export type RichBlockType =
  | "paragraph" | "heading" | "quote" | "image" | "drawing"
  | "table" | "chart" | "formula" | "audio" | "video";

export type RichBlock = { id: string; type: RichBlockType; text: string; assetId?: string; fileName?: string };
export type ChapterDocument = { schemaVersion: 1; direction: "auto" | "ltr" | "rtl"; blocks: RichBlock[] };
export type EditableChapter = {
  id: string;
  book: string;
  title: string;
  position: number;
  revision_number: number;
  document: ChapterDocument;
};

type AIProposal = {
  id: string;
  source_revision: number;
  status: string;
  result: {
    summary: string;
    suggestions: { title: string; rationale: string; target_block_id?: string | null; proposed_text?: string | null }[];
    proposed_document?: ChapterDocument | null;
  };
};
type AIReport = {
  id: string;
  chapter: string | null;
  created_at: string;
  report: {
    summary: string;
    strengths: string[];
    issues: { title?: string; description?: string; severity?: string }[];
    continuity_flags: { title?: string; description?: string }[];
    suggestions: string[];
    confidence: number;
  };
};

type ChapterComment = {
  id: string;
  chapter: string | null;
  parent: string | null;
  body: string;
  status: "open" | "resolved";
  author_username: string;
  created_at: string;
};

type ChapterRevision = {
  id: string;
  number: number;
  author_username: string;
  is_snapshot: boolean;
  created_at: string;
};

type Props = {
  chapter: EditableChapter;
  locale: "en" | "fa";
  userId: number;
  aiEnabled: boolean;
  canComment: boolean;
  canResolve: boolean;
  onSaved: (chapter: EditableChapter) => void;
};

const labels = {
  en: {
    save: "Save now", saved: "All changes saved", saving: "Saving…", unsaved: "Unsaved changes",
    add: "Add block", paragraph: "Paragraph", heading: "Heading", quote: "Quote",
    image: "Image", drawing: "Drawing", table: "Table", chart: "Chart",
    formula: "Formula", audio: "Audio", video: "Video", remove: "Remove",
    up: "Move up", down: "Move down", placeholder: "Start writing…",
    mediaPlaceholder: "Describe this block or attach an image, audio, or video file.",
    upload: "Attach media", uploadFailed: "Upload failed. Check the file type and size.",
    history: "Version history", restore: "Restore this version", close: "Close",
    snapshot: "Snapshot", by: "by", draw: "Open drawing pad", clear: "Clear", useDrawing: "Use drawing",
    ai: "StoryLoom Intelligence", aiInstruction: "What should StoryLoom review or improve?", suggest: "Suggest improvements",
    analyze: "Analyze chapter", accept: "Accept proposal", reject: "Reject",
    compare: "Compare latest reports", changedSections: "Changed report sections",
    comments: "Discussion", addComment: "Add comment", reply: "Reply", resolve: "Resolve", resolved: "Resolved",
    saveBeforeAI: "Save your latest edits before requesting AI analysis.",
    conflict: "A newer server version exists. Your local draft is preserved; reload and compare before continuing.",
    staleDraft: "A local draft from an older server revision was found and preserved separately. It was not applied automatically.",
    revision: "Revision",
  },
  fa: {
    save: "ذخیره", saved: "همه تغییرات ذخیره شده‌اند", saving: "در حال ذخیره…", unsaved: "تغییرات ذخیره‌نشده",
    add: "افزودن بلوک", paragraph: "پاراگراف", heading: "عنوان", quote: "نقل‌قول",
    image: "تصویر", drawing: "طراحی", table: "جدول", chart: "نمودار",
    formula: "فرمول", audio: "صوت", video: "ویدئو", remove: "حذف",
    up: "انتقال به بالا", down: "انتقال به پایین", placeholder: "نوشتن را آغاز کنید…",
    mediaPlaceholder: "توضیح بلوک را وارد کنید یا فایل تصویر، صوت یا ویدئو را پیوست کنید.",
    upload: "افزودن رسانه", uploadFailed: "بارگذاری ناموفق بود. نوع و حجم فایل را بررسی کنید.",
    history: "تاریخچه نسخه‌ها", restore: "بازیابی این نسخه", close: "بستن",
    snapshot: "نسخه پشتیبان", by: "توسط", draw: "باز کردن صفحه طراحی", clear: "پاک کردن", useDrawing: "ثبت طراحی",
    ai: "هوش داستان‌لوم", aiInstruction: "از StoryLoom بخواه چه چیزی را بررسی یا بهتر کند", suggest: "پیشنهاد بهبود",
    analyze: "تحلیل فصل", accept: "پذیرش پیشنهاد", reject: "رد پیشنهاد",
    compare: "مقایسه دو گزارش اخیر", changedSections: "بخش‌های تغییرکرده گزارش",
    comments: "گفت‌وگو", addComment: "ثبت دیدگاه", reply: "پاسخ", resolve: "بستن دیدگاه", resolved: "بسته‌شده",
    saveBeforeAI: "پیش از درخواست تحلیل هوش مصنوعی، آخرین تغییرات را ذخیره کنید.",
    conflict: "نسخه جدیدتری روی سرور وجود دارد. پیش‌نویس محلی حفظ شده است؛ پیش از ادامه، نسخه‌ها را مقایسه کنید.",
    staleDraft: "پیش‌نویس محلی مربوط به نسخه قدیمی‌تری پیدا شد و جداگانه حفظ شده است؛ به‌صورت خودکار اعمال نشد.",
    revision: "نسخه",
  },
};

const blockTypes: RichBlockType[] = [
  "paragraph", "heading", "quote", "image", "drawing",
  "table", "chart", "formula", "audio", "video",
];

function renderBlockPreview(block: RichBlock) {
  if (block.type === "formula" && block.text.trim()) {
    return <div className="formula-preview" dangerouslySetInnerHTML={{
      __html: katex.renderToString(block.text, { displayMode: true, throwOnError: false, trust: false }),
    }}/>;
  }
  if (block.type === "table" && block.text.trim()) {
    const rows = block.text.split("\\n").filter((line) => line.length > 0).map((line) => line.split("\\t"));
    if (!rows.length) return null;
    return <div className="table-preview"><table><thead><tr>{rows[0].map((cell, index) => <th key={index}>{cell}</th>)}</tr></thead><tbody>{rows.slice(1).map((row, rowIndex) => <tr key={rowIndex}>{row.map((cell, index) => <td key={index}>{cell}</td>)}</tr>)}</tbody></table></div>;
  }
  if (block.type === "chart" && block.text.trim()) {
    try {
      const chart = JSON.parse(block.text) as { title?: string; labels: string[]; values: number[] };
      if (!Array.isArray(chart.labels) || !Array.isArray(chart.values) || chart.labels.length !== chart.values.length || !chart.values.every(Number.isFinite)) {
        throw new Error("Invalid chart data");
      }
      const max = Math.max(1, ...chart.values);
      return <div className="chart-preview">
        {chart.title && <strong>{chart.title}</strong>}
        <div className="chart-bars">{chart.values.map((value, index) => <div className="chart-column" key={index}>
          <span>{value}</span><div className="chart-track"><i style={{ height: `${Math.max(3, value / max * 100)}%` }}/></div><small>{chart.labels[index]}</small>
        </div>)}</div>
      </div>;
    } catch {
      return <p className="chart-hint">Chart data: JSON with matching labels and numeric values.</p>;
    }
  }
  return null;
}

export default function ChapterEditor({ chapter, locale, userId, aiEnabled, canComment, canResolve, onSaved }: Props) {
  const t = labels[locale];
  const [blocks, setBlocks] = useState<RichBlock[]>(chapter.document?.blocks ?? []);
  const [revision, setRevision] = useState(chapter.revision_number);
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [staleDraft, setStaleDraft] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [history, setHistory] = useState<ChapterRevision[]>([]);
  const [historyBusy, setHistoryBusy] = useState(false);
  const [drawingBlockId, setDrawingBlockId] = useState<string | null>(null);
  const [brushColor, setBrushColor] = useState("#252820");
  const [brushWidth, setBrushWidth] = useState(5);
  const [aiInstruction, setAiInstruction] = useState("");
  const [aiBusy, setAiBusy] = useState(false);
  const [proposal, setProposal] = useState<AIProposal | null>(null);
  const [analysis, setAnalysis] = useState<AIReport | null>(null);
  const [reports, setReports] = useState<AIReport[]>([]);
  const [comparison, setComparison] = useState<string[]>([]);
  const [comments, setComments] = useState<ChapterComment[]>([]);
  const [commentDraft, setCommentDraft] = useState("");
  const [replyTo, setReplyTo] = useState<string | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const blocksRef = useRef(blocks);
  const saveRef = useRef<() => Promise<void>>(async () => undefined);
  const draftKey = `storyloom:draft:${userId}:${chapter.id}`;

  blocksRef.current = blocks;

  useEffect(() => {
    setRevision(chapter.revision_number);
    setBlocks(chapter.document?.blocks ?? []);
    setDirty(false);
    setMessage("");
    setStaleDraft(false);
    try {
      const raw = localStorage.getItem(draftKey);
      if (!raw) return;
      const draft = JSON.parse(raw) as { baseRevision: number; document: ChapterDocument };
      if (draft.baseRevision === chapter.revision_number) {
        setBlocks(draft.document.blocks ?? []);
        setDirty(true);
        setMessage("");
      } else {
        setStaleDraft(true);
      }
    } catch {
      localStorage.removeItem(draftKey);
    }
  }, [chapter.id, draftKey]);

  useEffect(() => {
    if (!dirty) return;
    const draft: ChapterDocument = { schemaVersion: 1, direction: "auto", blocks };
    localStorage.setItem(draftKey, JSON.stringify({
      baseRevision: revision,
      document: draft,
      savedAt: new Date().toISOString(),
    }));
  }, [blocks, dirty, draftKey, revision]);

  useEffect(() => {
    fetch("/api/comments", { cache: "no-store" })
      .then((response) => response.ok ? response.json() : [])
      .then((items: ChapterComment[]) => setComments(items.filter((item) => item.chapter === chapter.id)))
      .catch(() => undefined);
  }, [chapter.id]);

  useEffect(() => {
    if (!aiEnabled) {
      setReports([]);
      setComparison([]);
      return;
    }
    fetch(`/api/books/${chapter.book}/ai/reports`, { cache: "no-store" })
      .then((response) => response.ok ? response.json() : [])
      .then((items: AIReport[]) => setReports(items.filter((item) => item.chapter === chapter.id)))
      .catch(() => undefined);
  }, [aiEnabled, chapter.book, chapter.id]);

  const save = useCallback(async () => {
    if (!dirty || saving) return;
    const snapshot = blocks;
    const payload: ChapterDocument = { schemaVersion: 1, direction: "auto", blocks: snapshot };
    setSaving(true);
    setMessage("");
    try {
      const response = await fetch(`/api/chapters/${chapter.id}`, {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ document: payload, expected_revision: revision }),
      });
      if (response.status === 409) {
        setMessage(t.conflict);
        return;
      }
      if (!response.ok) throw new Error(await response.text());
      const updated = await response.json() as EditableChapter;
      setRevision(updated.revision_number);
      onSaved(updated);
      if (JSON.stringify(blocksRef.current) === JSON.stringify(snapshot)) {
        setDirty(false);
        localStorage.removeItem(draftKey);
        setMessage(t.saved);
      } else {
        setDirty(true);
      }
    } catch {
      setMessage(t.conflict);
    } finally {
      setSaving(false);
    }
  }, [blocks, chapter.id, dirty, draftKey, onSaved, revision, saving, t.conflict, t.saved]);

  useEffect(() => {
    saveRef.current = save;
  }, [save]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const context = canvas?.getContext("2d");
    if (!context) return;
    context.lineCap = "round";
    context.lineJoin = "round";
    context.strokeStyle = brushColor;
    context.lineWidth = brushWidth;
  }, [brushColor, brushWidth, drawingBlockId]);

  useEffect(() => {
    const interval = window.setInterval(() => { void saveRef.current(); }, 60_000);
    return () => window.clearInterval(interval);
  }, []);

  function addBlock(type: RichBlockType) {
    setBlocks((current) => [...current, { id: crypto.randomUUID(), type, text: "" }]);
    setDirty(true);
  }

  function updateBlock(id: string, text: string) {
    setBlocks((current) => current.map((block) => block.id === id ? { ...block, text } : block));
    setDirty(true);
  }

  function removeBlock(id: string) {
    setBlocks((current) => current.filter((block) => block.id !== id));
    setDirty(true);
  }

  async function requestSuggestion() {
    if (dirty) {
      setMessage(t.saveBeforeAI);
      return;
    }
    if (!aiInstruction.trim()) return;
    setAiBusy(true);
    setMessage("");
    try {
      const response = await fetch(`/api/books/${chapter.book}/ai/suggest`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ chapter_id: chapter.id, instruction: aiInstruction.trim() }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || t.conflict);
      setProposal(result as AIProposal);
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : t.conflict);
    } finally {
      setAiBusy(false);
    }
  }

  async function analyzeChapter() {
    if (dirty) {
      setMessage(t.saveBeforeAI);
      return;
    }
    setAiBusy(true);
    setMessage("");
    try {
      const response = await fetch(`/api/books/${chapter.book}/ai/analyze`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ scope: "chapter", chapter_id: chapter.id }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || t.conflict);
      const savedReport = result as AIReport;
      setAnalysis(savedReport);
      setReports((previous) => [savedReport, ...previous.filter((item) => item.id !== savedReport.id)]);
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : t.conflict);
    } finally {
      setAiBusy(false);
    }
  }

  async function compareReports() {
    if (reports.length < 2) return;
    const query = new URLSearchParams({ first: reports[1].id, second: reports[0].id });
    const response = await fetch(`/api/books/${chapter.book}/ai/reports/compare?${query.toString()}`, { cache: "no-store" });
    if (!response.ok) {
      setMessage(t.conflict);
      return;
    }
    const result = await response.json() as { changed_sections: string[] };
    setComparison(result.changed_sections);
  }

  async function resolveProposal(action: "accept" | "reject") {
    if (!proposal) return;
    setAiBusy(true);
    try {
      const response = await fetch(`/api/books/${chapter.book}/ai/proposals/${proposal.id}/${action}`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({}),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || t.conflict);
      if (action === "accept") {
        const updated = result as EditableChapter;
        setBlocks(updated.document?.blocks ?? []);
        setRevision(updated.revision_number);
        setDirty(false);
        localStorage.removeItem(draftKey);
        onSaved(updated);
      }
      setProposal(null);
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : t.conflict);
    } finally {
      setAiBusy(false);
    }
  }

  async function submitComment(parentId: string | null = null) {
    if (!commentDraft.trim()) return;
    try {
      const response = await fetch("/api/comments", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          book: chapter.book,
          chapter: chapter.id,
          parent: parentId,
          body: commentDraft.trim(),
        }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || t.conflict);
      setComments((previous) => [...previous, result as ChapterComment]);
      setCommentDraft("");
      setReplyTo(null);
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : t.conflict);
    }
  }

  async function resolveComment(commentId: string) {
    const response = await fetch(`/api/comments/${commentId}/resolve`, { method: "POST" });
    if (!response.ok) {
      setMessage(t.conflict);
      return;
    }
    const updated = await response.json() as ChapterComment;
    setComments((previous) => previous.map((item) => item.id === updated.id ? updated : item));
  }

  async function loadHistory() {
    setHistoryBusy(true);
    try {
      const response = await fetch(`/api/chapters/${chapter.id}/revisions`, { cache: "no-store" });
      if (!response.ok) throw new Error("History unavailable");
      setHistory(await response.json() as ChapterRevision[]);
      setHistoryOpen(true);
    } catch {
      setMessage(t.conflict);
    } finally {
      setHistoryBusy(false);
    }
  }

  async function restoreRevision(item: ChapterRevision) {
    setSaving(true);
    try {
      const response = await fetch(`/api/chapters/${chapter.id}/revisions`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ revision_id: item.id, expected_revision: revision }),
      });
      if (!response.ok) {
        setMessage(response.status === 409 ? t.conflict : t.uploadFailed);
        return;
      }
      const restored = await response.json() as EditableChapter;
      setBlocks(restored.document?.blocks ?? []);
      setRevision(restored.revision_number);
      setDirty(false);
      localStorage.removeItem(draftKey);
      setMessage(t.saved);
      onSaved(restored);
      setHistoryOpen(false);
    } catch {
      setMessage(t.conflict);
    } finally {
      setSaving(false);
    }
  }

  async function uploadAsset(blockId: string, type: RichBlockType, file?: File) {
    if (!file) return;
    const form = new FormData();
    const kind = type === "image" || type === "drawing" ? "image" : type === "audio" ? "audio" : type === "video" ? "video" : "document";
    form.append("file", file);
    form.append("book", chapter.book);
    form.append("chapter", chapter.id);
    form.append("kind", kind);
    setSaving(true);
    setMessage("");
    try {
      const response = await fetch("/api/assets", { method: "POST", body: form });
      if (!response.ok) throw new Error(await response.text());
      const asset = await response.json() as { id: string; file_name: string };
      setBlocks((current) => current.map((block) => block.id === blockId
        ? { ...block, assetId: asset.id, fileName: asset.file_name, text: block.text || asset.file_name }
        : block));
      setDirty(true);
    } catch {
      setMessage(t.uploadFailed);
    } finally {
      setSaving(false);
    }
  }

  function saveDrawing() {
    const canvas = canvasRef.current;
    if (!canvas || !drawingBlockId) return;
    canvas.toBlob((blob) => {
      if (!blob) {
        setMessage(t.uploadFailed);
        return;
      }
      const file = new File([blob], `storyloom-drawing-${Date.now()}.png`, { type: "image/png" });
      void uploadAsset(drawingBlockId, "drawing", file);
      setDrawingBlockId(null);
    }, "image/png");
  }

  function clearDrawing() {
    const canvas = canvasRef.current;
    const context = canvas?.getContext("2d");
    if (canvas && context) context.clearRect(0, 0, canvas.width, canvas.height);
  }

  function moveBlock(id: string, offset: number) {
    setBlocks((current) => {
      const index = current.findIndex((block) => block.id === id);
      const target = index + offset;
      if (index < 0 || target < 0 || target >= current.length) return current;
      const next = [...current];
      [next[index], next[target]] = [next[target], next[index]];
      return next;
    });
    setDirty(true);
  }

  return (
    <section className="editor-panel">
      <div className="editor-toolbar">
        <div className="editor-status">
          <span className={dirty ? "save-indicator dirty" : "save-indicator"} />
          <span>{saving ? t.saving : dirty ? t.unsaved : message || t.saved}</span>
          <small>{t.revision} {revision}</small>
        </div>
        <div className="editor-actions">
          <button className="history-button" onClick={() => void loadHistory()} disabled={historyBusy}>{historyBusy ? "…" : t.history}</button>
          <button className="solid-button editor-save" onClick={() => void save()} disabled={!dirty || saving}>
            {saving ? t.saving : t.save}
          </button>
        </div>
      </div>
      {historyOpen && (
        <div className="revision-history">
          <div className="history-heading"><strong>{t.history}</strong><button onClick={() => setHistoryOpen(false)}>{t.close}</button></div>
          {history.map((item) => (
            <div className="history-row" key={item.id}>
              <div><strong>#{item.number}</strong><span>{t.by} {item.author_username}</span>{item.is_snapshot && <small>{t.snapshot}</small>}</div>
              <time>{new Date(item.created_at).toLocaleString(locale === "fa" ? "fa-IR" : "en-US")}</time>
              <button onClick={() => void restoreRevision(item)} disabled={saving || dirty || item.number === revision}>{t.restore}</button>
            </div>
          ))}
        </div>
      )}
      {aiEnabled && (
        <section className="ai-assistant-panel">
          <div className="card-heading"><h3>{t.ai}</h3><span>SELF-HOSTED MODEL</span></div>
          <textarea value={aiInstruction} onChange={(event) => setAiInstruction(event.target.value)} placeholder={t.aiInstruction} rows={2}/>
          <div className="ai-actions">
            <button className="solid-button" onClick={() => void requestSuggestion()} disabled={aiBusy || dirty || aiInstruction.trim().length < 3}>{aiBusy ? "…" : t.suggest}</button>
            <button className="history-button" onClick={() => void analyzeChapter()} disabled={aiBusy || dirty}>{t.analyze}</button>
          </div>
          {proposal && <div className="ai-result">
            <strong>{proposal.result.summary}</strong>
            {proposal.result.suggestions.map((item, index) => <article key={index}><b>{item.title}</b><p>{item.rationale}</p>{item.proposed_text && <blockquote>{item.proposed_text}</blockquote>}</article>)}
            <div className="ai-actions">
              {proposal.result.proposed_document && <button className="solid-button" onClick={() => void resolveProposal("accept")} disabled={aiBusy}>{t.accept}</button>}
              <button className="history-button" onClick={() => void resolveProposal("reject")} disabled={aiBusy}>{t.reject}</button>
            </div>
          </div>}
          {analysis && <div className="ai-result">
            <strong>{analysis.report.summary}</strong>
            <p>{locale === "fa" ? "نقاط قوت" : "Strengths"}: {analysis.report.strengths.join(" · ")}</p>
            {analysis.report.issues.map((item, index) => <article key={index}><b>{item.title || item.severity || "Issue"}</b><p>{item.description}</p></article>)}
            {analysis.report.continuity_flags.map((item, index) => <article key={index}><b>{item.title || "Continuity"}</b><p>{item.description}</p></article>)}
            <small>{locale === "fa" ? "اطمینان مدل" : "Model confidence"}: {Math.round(analysis.report.confidence * 100)}%</small>
          </div>}
        </section>
      )}
      {staleDraft && <p className="editor-warning">{t.staleDraft}</p>}
      {message && dirty && <p className="editor-warning">{message}</p>}
      <div className="block-adder">
        <span>{t.add}</span>
        {blockTypes.map((type) => <button key={type} onClick={() => addBlock(type)}>{t[type]}</button>)}
      </div>
      {drawingBlockId && (
        <div className="drawing-overlay">
          <div className="drawing-modal">
            <div className="history-heading"><strong>{t.draw}</strong><button onClick={() => setDrawingBlockId(null)}>{t.close}</button></div>
            <div className="drawing-tools">
              <label>{locale === "fa" ? "رنگ قلم" : "Pen color"}<input type="color" value={brushColor} onChange={(event) => setBrushColor(event.target.value)}/></label>
              <label>{locale === "fa" ? "ضخامت" : "Width"}<input type="range" min="1" max="24" value={brushWidth} onChange={(event) => setBrushWidth(Number(event.target.value))}/></label>
              <button onClick={clearDrawing}>{t.clear}</button>
              <button className="solid-button" onClick={saveDrawing}>{t.useDrawing}</button>
            </div>
            <canvas
              ref={canvasRef}
              width={1400}
              height={700}
              onPointerDown={(event) => {
                const canvas = canvasRef.current;
                const context = canvas?.getContext("2d");
                if (!canvas || !context) return;
                const rect = canvas.getBoundingClientRect();
                context.beginPath();
                context.moveTo((event.clientX - rect.left) * canvas.width / rect.width, (event.clientY - rect.top) * canvas.height / rect.height);
                event.currentTarget.setPointerCapture(event.pointerId);
              }}
              onPointerMove={(event) => {
                if (event.buttons !== 1) return;
                const canvas = canvasRef.current;
                const context = canvas?.getContext("2d");
                if (!canvas || !context) return;
                const rect = canvas.getBoundingClientRect();
                context.lineTo((event.clientX - rect.left) * canvas.width / rect.width, (event.clientY - rect.top) * canvas.height / rect.height);
                context.stroke();
              }}
              className="drawing-canvas"
            />
          </div>
        </div>
      )}
      <div className="document-canvas">
        {blocks.length === 0 && <p className="editor-empty">{t.placeholder}</p>}
        {blocks.map((block, index) => (
          <article className={`document-block block-${block.type}`} key={block.id}>
            <div className="block-controls">
              <span>{t[block.type]}</span>
              {block.type === "drawing" && <button onClick={() => setDrawingBlockId(block.id)}>{t.draw}</button>}
              <button onClick={() => moveBlock(block.id, -1)} disabled={index === 0} aria-label={t.up}>↑</button>
              <button onClick={() => moveBlock(block.id, 1)} disabled={index === blocks.length - 1} aria-label={t.down}>↓</button>
              <button onClick={() => removeBlock(block.id)} aria-label={t.remove}>×</button>
            </div>
            <textarea
              value={block.text}
              onChange={(event) => updateBlock(block.id, event.target.value)}
              placeholder={block.type === "table" ? "Tab-separated rows (first row is the header)…" : block.type === "chart" ? '{"title":"Chart title","labels":["A","B"],"values":[12,18]}' : block.type === "formula" ? "LaTeX: \\frac{a}{b}" : ["image", "drawing", "audio", "video"].includes(block.type) ? t.mediaPlaceholder : t.placeholder}
              rows={block.type === "heading" ? 2 : block.type === "quote" ? 3 : 4}
              aria-label={t[block.type]}
            />
            {renderBlockPreview(block)}
            {["image", "drawing", "audio", "video"].includes(block.type) && (
              <div className="asset-controls">
                <label className="asset-upload">
                  {t.upload}
                  <input
                    type="file"
                    accept={block.type === "image" || block.type === "drawing" ? "image/png,image/jpeg,image/webp,image/gif" : block.type === "audio" ? "audio/*" : "video/mp4,video/webm"}
                    onChange={(event) => void uploadAsset(block.id, block.type, event.target.files?.[0])}
                  />
                </label>
                {block.assetId && <span className="asset-file-name">{block.fileName}</span>}
              </div>
            )}
            {block.assetId && block.type === "image" && <img className="asset-preview" src={`/api/assets/${block.assetId}/download`} alt={block.text || block.fileName || ""}/>}
            {block.assetId && block.type === "drawing" && <img className="asset-preview drawing-preview" src={`/api/assets/${block.assetId}/download`} alt={block.text || block.fileName || ""}/>}
            {block.assetId && block.type === "audio" && <audio className="asset-preview" controls src={`/api/assets/${block.assetId}/download`}/>}
            {block.assetId && block.type === "video" && <video className="asset-preview" controls src={`/api/assets/${block.assetId}/download`}/>}

          </article>
        ))}
      </div>
      <section className="comments-panel">
        <div className="card-heading"><h3>{t.comments}</h3><span>{comments.length.toString().padStart(2, "0")}</span></div>
        {canComment && <div className="comment-composer">
          <textarea value={commentDraft} onChange={(event) => setCommentDraft(event.target.value)} placeholder={t.addComment} rows={2}/>
          <button className="solid-button" onClick={() => void submitComment(replyTo)} disabled={!commentDraft.trim()}>{replyTo ? t.reply : t.addComment}</button>
          {replyTo && <button className="history-button" onClick={() => setReplyTo(null)}>{t.close}</button>}
        </div>}
        <div className="comment-list">
          {comments.filter((item) => !item.parent).map((comment) => (
            <article className={comment.status === "resolved" ? "comment-item resolved" : "comment-item"} key={comment.id}>
              <div className="comment-meta"><strong>{comment.author_username}</strong><time>{new Date(comment.created_at).toLocaleString(locale === "fa" ? "fa-IR" : "en-US")}</time><span>{comment.status === "resolved" ? t.resolved : ""}</span></div>
              <p>{comment.body}</p>
              <div className="comment-actions">
                {canComment && <button onClick={() => setReplyTo(comment.id)}>{t.reply}</button>}
                {canResolve && comment.status === "open" && <button onClick={() => void resolveComment(comment.id)}>{t.resolve}</button>}
              </div>
              {comments.filter((item) => item.parent === comment.id).map((reply) => (
                <div className="comment-reply" key={reply.id}><strong>{reply.author_username}</strong><p>{reply.body}</p></div>
              ))}
            </article>
          ))}
        </div>
      </section>
      <p className="editor-footnote">{locale === "fa" ? "پیش‌نویس محلی بلافاصله نگهداری و همگام‌سازی سرور هر ۶۰ ثانیه، در صورت وجود تغییر، انجام می‌شود." : "A browser-local recovery draft is kept immediately. Server sync runs every 60 seconds when changes are pending."}</p>
    </section>
  );
}
