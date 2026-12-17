"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

type Publication = {
  id: string;
  slug: string;
  title: string;
  description: string;
  access_type: "free" | "paid" | "subscription";
  price_minor: number;
  currency: string;
  author_username: string;
};

export default function ExplorePage() {
  const [items, setItems] = useState<Publication[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("/api/publications", { cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) throw new Error("Publications could not be loaded.");
        setItems(await response.json() as Publication[]);
      })
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Something went wrong."))
      .finally(() => setLoading(false));
  }, []);

  return (
    <main className="public-shell">
      <nav className="public-nav"><Link className="wordmark" href="/"><span className="mark">S</span><span>storyloom</span></Link><Link href="/">Home</Link></nav>
      <header className="public-heading"><span className="eyebrow">THE STORYLOOM LIBRARY</span><h1>Stories to <em>discover.</em></h1><p>Explore works shared by the StoryLoom community.</p></header>
      {loading && <p className="public-muted">Loading the library…</p>}
      {error && <p className="public-error">{error}</p>}
      {!loading && !error && items.length === 0 && <p className="public-muted">No public books have been published yet.</p>}
      <section className="publication-grid">
        {items.map((item) => (
          <Link className="publication-card" href={`/publications/${item.slug}`} key={item.id}>
            <span className="publication-mark">S.</span>
            <div className="publication-card-copy">
              <small>{item.access_type === "free" ? "OPEN ACCESS" : item.access_type.toUpperCase()}</small>
              <h2>{item.title}</h2>
              <p>{item.description}</p>
              <span className="publication-author">By {item.author_username}</span>
            </div>
            <span className="publication-open">↗</span>
          </Link>
        ))}
      </section>
      <footer className="public-footer"><span>STORYLOOM</span><span>Every book begins somewhere.</span></footer>
    </main>
  );
}
