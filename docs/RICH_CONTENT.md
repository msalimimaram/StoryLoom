# StoryLoom Rich Content Contract

**Current schema version:** 1

The canonical manuscript format is a JSON document with stable block identifiers. It is not HTML and is not tied to a single editor implementation.

```json
{
  "schemaVersion": 1,
  "direction": "auto",
  "blocks": [
    { "id": "block-uuid", "type": "paragraph", "text": "A paragraph." },
    { "id": "heading-uuid", "type": "heading", "text": "A chapter heading" },
    { "id": "quote-uuid", "type": "quote", "text": "A quotation." },
    { "id": "image-uuid", "type": "image", "assetId": "asset-uuid", "text": "Alt text" },
    { "id": "formula-uuid", "type": "formula", "text": "\\frac{a}{b}" }
  ]
}
```

## Block families

- **Text:** paragraph, heading, quote.
- **Visual:** image and drawing; media is stored as a private asset and referenced by asset ID.
- **Structured data:** table and chart. The current web editor accepts tab-separated table rows and JSON chart input, then renders a preview.
- **Mathematics:** formula blocks use LaTeX syntax and KaTeX rendering.
- **Media:** audio and video assets are uploaded privately and streamed with authenticated byte-range support.

## Editor behavior

- Every block has a stable ID.
- Blocks can be inserted, reordered, and removed.
- The editor preserves the document schema version.
- Local recovery drafts are scoped by account and chapter.
- Server sync runs every 60 seconds only when dirty; manual save remains available.
- Every accepted save creates an immutable chapter revision; snapshot markers are added when content changed and five minutes have elapsed since the previous snapshot.
- AI proposals are separate records and are never applied until explicitly accepted.

## Compatibility rules

- Unknown optional block properties should be preserved by clients.
- Do not interpret block text as HTML.
- Media assets are referenced by opaque IDs; never trust a client-supplied storage path.
- Schema changes require a migration and compatibility tests before the version is incremented.
- Export renderers must operate on a stable revision, not the editor's transient state.

## Current limitations

Table editing currently uses tab-separated text; chart editing uses a small JSON bar-chart contract. Rich inline typography, multi-series chart authoring, full vector drawing tools, footnotes, citations, and print-layout controls are planned extensions. The drawing pad currently stores raster images.
