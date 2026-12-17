"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type RichBlockType =
  | "paragraph" | "heading" | "quote" | "image" | "drawing"
  | "table" | "chart" | "formula" | "audio" | "video";

export type RichBlock = { id: string; type: RichBlockType; text: string };
export type ChapterDocument = { schemaVersion: 1; direction: "auto" | "ltr" | "rtl"; blocks: RichBlock[] };
export type EditableChapter = {
  id: string;
  book: string;
  title: string;
  position: number;
  revision_number: number;
  document: ChapterDocument;
};

type Props = {
  chapter: EditableChapter;
  locale: "en" | "fa";
  onSaved: (chapter: EditableChapter) => void;
};

const labels = {
  en: {
    save: "Save now", saved: "All changes saved", saving: "Saving…", unsaved: "Unsaved changes",
    add: "Add block", paragraph: "Paragraph", heading: "Heading", quote: "Quote",
    image: "Image", drawing: "Drawing", table: "Table", chart: "Chart",
    formula: "Formula", audio: "Audio", video: "Video", remove: "Remove",
    up: "Move up", down: "Move down", placeholder: "Start writing…",
    mediaPlaceholder: "Describe this block or add its media reference. Upload support is coming next.",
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
    mediaPlaceholder: "توضیح بلوک یا شناسه رسانه را وارد کنید. امکان بارگذاری رسانه در مرحله بعد اضافه می‌شود.",
    conflict: "نسخه جدیدتری روی سرور وجود دارد. پیش‌نویس محلی حفظ شده است؛ پیش از ادامه، نسخه‌ها را مقایسه کنید.",
    staleDraft: "پیش‌نویس محلی مربوط به نسخه قدیمی‌تری پیدا شد و جداگانه حفظ شده است؛ به‌صورت خودکار اعمال نشد.",
    revision: "نسخه",
  },
};

const blockTypes: RichBlockType[] = [
  "paragraph", "heading", "quote", "image", "drawing",
  "table", "chart", "formula", "audio", "video",
];

export default function ChapterEditor({ chapter, locale, onSaved }: Props) {
  const t = labels[locale];
  const [blocks, setBlocks] = useState<RichBlock[]>(chapter.document?.blocks ?? []);
  const [revision, setRevision] = useState(chapter.revision_number);
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [staleDraft, setStaleDraft] = useState(false);
  const blocksRef = useRef(blocks);
  const saveRef = useRef<() => Promise<void>>(async () => undefined);
  const draftKey = `storyloom:draft:${chapter.id}`;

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
  }, [chapter.id, chapter.revision_number, chapter.document, draftKey]);

  useEffect(() => {
    if (!dirty) return;
    const draft: ChapterDocument = { schemaVersion: 1, direction: "auto", blocks };
    localStorage.setItem(draftKey, JSON.stringify({
      baseRevision: revision,
      document: draft,
      savedAt: new Date().toISOString(),
    }));
  }, [blocks, dirty, draftKey, revision]);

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
        <button className="solid-button editor-save" onClick={() => void save()} disabled={!dirty || saving}>
          {saving ? t.saving : t.save}
        </button>
      </div>
      {staleDraft && <p className="editor-warning">{t.staleDraft}</p>}
      {message && dirty && <p className="editor-warning">{message}</p>}
      <div className="block-adder">
        <span>{t.add}</span>
        {blockTypes.map((type) => <button key={type} onClick={() => addBlock(type)}>{t[type]}</button>)}
      </div>
      <div className="document-canvas">
        {blocks.length === 0 && <p className="editor-empty">{t.placeholder}</p>}
        {blocks.map((block, index) => (
          <article className={`document-block block-${block.type}`} key={block.id}>
            <div className="block-controls">
              <span>{t[block.type]}</span>
              <button onClick={() => moveBlock(block.id, -1)} disabled={index === 0} aria-label={t.up}>↑</button>
              <button onClick={() => moveBlock(block.id, 1)} disabled={index === blocks.length - 1} aria-label={t.down}>↓</button>
              <button onClick={() => removeBlock(block.id)} aria-label={t.remove}>×</button>
            </div>
            <textarea
              value={block.text}
              onChange={(event) => updateBlock(block.id, event.target.value)}
              placeholder={["image", "drawing", "table", "chart", "formula", "audio", "video"].includes(block.type) ? t.mediaPlaceholder : t.placeholder}
              rows={block.type === "heading" ? 2 : block.type === "quote" ? 3 : 4}
              aria-label={t[block.type]}
            />
          </article>
        ))}
      </div>
      <p className="editor-footnote">{locale === "fa" ? "پیش‌نویس محلی بلافاصله نگهداری و همگام‌سازی سرور هر ۶۰ ثانیه، در صورت وجود تغییر، انجام می‌شود." : "A browser-local recovery draft is kept immediately. Server sync runs every 60 seconds when changes are pending."}</p>
    </section>
  );
}
