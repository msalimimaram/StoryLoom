import argparse
from pathlib import Path

from .knowledge import ALLOWED_LICENSES, connection, initialize


def main():
    parser = argparse.ArgumentParser(description="Ingest a licensed/public-domain text into StoryLoom's local retrieval index.")
    parser.add_argument("--file", required=True, type=Path)
    parser.add_argument("--title", required=True)
    parser.add_argument("--author", required=True)
    parser.add_argument("--license", required=True, choices=sorted(ALLOWED_LICENSES))
    parser.add_argument("--attribution", required=True)
    parser.add_argument("--source-url", required=True)
    args = parser.parse_args()

    text = args.file.read_text(encoding="utf-8")
    if len(text.strip()) < 100:
        parser.error("Source text is too short to index.")
    initialize()
    chunks = [text[index:index + 1800] for index in range(0, len(text), 1500)]
    with connection() as conn:
        cursor = conn.execute(
            "INSERT INTO sources(title, author, license, attribution, source_url) VALUES (?, ?, ?, ?, ?)",
            (args.title, args.author, args.license, args.attribution, args.source_url),
        )
        source_id = cursor.lastrowid
        conn.executemany(
            "INSERT INTO passages(content, source_id) VALUES (?, ?)",
            [(chunk, str(source_id)) for chunk in chunks],
        )
    print(f"Indexed {len(chunks)} passages from source {source_id}.")


if __name__ == "__main__":
    main()
