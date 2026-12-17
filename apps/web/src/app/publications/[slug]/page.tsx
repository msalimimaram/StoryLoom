"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import katex from "katex";

type Block = { id: string; type: string; text?: string; assetId?: string };
type Chapter = { id: string; title: string; document: { blocks: Block[] } };
type Publication = {
  slug: string;
  title: string;
  description: string;
  author_username: string;
  access_type: "free" | "paid" | "subscription";
  price_minor: number;
  currency: string;
  locked: boolean;
  content?: { book_document: { blocks: Block[] }; chapters: Chapter[] };
  preview?: { description: string; chapter_title: string | null; sample_blocks: Block[] };
};

function renderBlock(block: Block) {
  const text = block.text ?? "";
  if (block.type === "heading") return <h3 key={block.id}>{text}</h3>;
  if (block.type === "quote") return <blockquote key={block.id}>{text}</blockquote>;
  if (block.type === "image" || block.type === "drawing") {
    return block.assetId ? <figure key={block.id}><img src={`/api/assets/${block.assetId}/download`} alt={text}/><figcaption>{text}</figcaption></figure> : null;
  }
  if (block.type === "audio" || block.type === "video") {
    if (!block.assetId) return null;
    const source = `/api/assets/${block.assetId}/download`;
    return block.type === "audio" ? <audio key={block.id} controls src={source}/> : <video key={block.id} controls src={source}/>;
  }
  if (block.type === "formula") {
    return <div key={block.id} className="public-formula" dangerouslySetInnerHTML={{__html: katex.renderToString(text, {displayMode:true, throwOnError:false, trust:false})}}/>;
  }
  if (block.type === "table") {
    const rows = text.split("\n").filter(Boolean).map((line) => line.split("\t"));
    return <div className="public-table" key={block.id}><table><thead><tr>{(rows[0] ?? []).map((cell,index)=><th key={index}>{cell}</th>)}</tr></thead><tbody>{rows.slice(1).map((row,index)=><tr key={index}>{row.map((cell,i)=><td key={i}>{cell}</td>)}</tr>)}</tbody></table></div>;
  }
  return <p key={block.id}>{text}</p>;
}

export default function PublicationPage() {
  const { slug } = useParams<{ slug: string }>();
  const [publication, setPublication] = useState<Publication | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!slug) return;
    fetch(`/api/publications/${encodeURIComponent(slug)}`, { cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) throw new Error("This publication is unavailable.");
        setPublication(await response.json() as Publication);
      })
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Something went wrong."))
      .finally(() => setLoading(false));
  }, [slug]);

  return (
    <main className="public-shell">
      <nav className="public-nav"><Link className="wordmark" href="/"><span className="mark">S</span><span>storyloom</span></Link><Link href="/explore">Explore library</Link></nav>
      {loading && <p className="public-muted">Opening the book…</p>}
      {error && <p className="public-error">{error}</p>}
      {publication && <>
        <header className="publication-hero">
          <span className="eyebrow">A STORYLOOM PUBLICATION</span>
          <h1>{publication.title}</h1>
          <p className="publication-byline">By {publication.author_username}</p>
          <p>{publication.description}</p>
          <span className="publication-access">{publication.access_type === "free" ? "Open access" : publication.access_type === "paid" ? "Paid edition" : "Subscription access"}</span>
          {publication.price_minor > 0 && <span className="publication-price">{new Intl.NumberFormat(undefined, { style: "currency", currency: publication.currency }).format(publication.price_minor / 100)}</span>}
        </header>
        {publication.locked ? (
          <section className="locked-preview">
            <h2>Preview</h2>
            <p>{publication.preview?.description}</p>
            {publication.preview?.chapter_title && <h3>{publication.preview.chapter_title}</h3>}
            {publication.preview?.sample_blocks.map(renderBlock)}
            <p className="public-muted">Full access requires an entitlement. Online checkout is not connected yet.</p>
          </section>
        ) : (
          <article className="published-book">
            {publication.content?.book_document.blocks.map(renderBlock)}
            {publication.content?.chapters.map((chapter) => <section className="published-chapter" key={chapter.id}>
              <h2>{chapter.title}</h2>
              {chapter.document.blocks.map(renderBlock)}
            </section>)}
          </article>
        )}
      </>}
      <footer className="public-footer"><span>STORYLOOM</span><Link href="/explore">Discover more books ↗</Link></footer>
    </main>
  );
}
