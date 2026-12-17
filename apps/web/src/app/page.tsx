const features = [
  { number: "01", title: "Shape the idea", description: "Collect fragments, research, characters, and the structure of the book before the first draft." },
  { number: "02", title: "Write without limits", description: "Build rich books with prose, illustrations, diagrams, tables, formulas, and media." },
  { number: "03", title: "See the whole story", description: "Track revisions, continuity, collaboration, and thoughtful AI suggestions in one place." },
];
export default function HomePage() {
  return <main className="shell">
    <nav className="nav"><a className="wordmark" href="/"><span className="mark">S</span><span>storyloom</span></a><div className="nav-note">A studio for stories that matter</div><a className="nav-link" href="#approach">Our approach <span>↗</span></a></nav>
    <section className="hero"><div className="eyebrow"><span className="status-dot" /> THE CREATIVE WORKSPACE</div><h1>Every great book<br/>begins <em>somewhere.</em></h1><p className="hero-copy">A calmer, more capable space to turn a passing thought into a book worth sharing with the world.</p><div className="hero-actions"><a className="primary-button" href="#approach">Explore the vision <span>→</span></a><span className="supporting-note">Persian &amp; English · Web, mobile &amp; desktop</span></div>
      <div className="hero-art" aria-label="Abstract illustration of layered pages"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="book book-back"/><div className="book book-front"><div className="book-rule"/><div className="book-title">The art of<br/><i>becoming</i></div><div className="book-author">A STORYLOOM NOTEBOOK</div></div><div className="floating-note note-top">A thought, captured.</div><div className="floating-note note-bottom">A world, unfolding.</div></div>
    </section><section className="approach" id="approach"><div className="section-heading"><span className="eyebrow">A PLACE FOR THE ENTIRE PROCESS</span><h2>From the first spark<br/>to the final page.</h2></div><div className="feature-list">{features.map((feature)=><article className="feature" key={feature.number}><span className="feature-number">{feature.number}</span><div><h3>{feature.title}</h3><p>{feature.description}</p></div><span className="feature-arrow">↗</span></article>)}</div></section><footer><span>STORYLOOM © {new Date().getFullYear()}</span><span>Made for the love of making.</span></footer>
  </main>;
}
