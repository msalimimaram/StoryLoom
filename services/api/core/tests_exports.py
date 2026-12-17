import io
import zipfile

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Book, Chapter


class BookExportTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="export-owner", password="test-password-123")
        self.outsider = user_model.objects.create_user(username="export-outsider", password="test-password-123")
        self.book = Book.objects.create(
            owner=self.owner,
            title="The Sample Manuscript",
            description="A book description.",
            language="en",
        )
        self.chapter = Chapter.objects.create(
            book=self.book,
            title="Opening",
            document={"schemaVersion": 1, "direction": "auto", "blocks": [
                {"id": "p1", "type": "paragraph", "text": "A story begins."},
                {"id": "t1", "type": "table", "text": "Name\\tValue\\nAlpha\\t10"},
                {"id": "c1", "type": "chart", "text": '{"title":"Progress","labels":["A","B"],"values":[2,5]}'},
                {"id": "f1", "type": "formula", "text": "\\frac{a}{b}"},
            ]},
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.owner)

    def test_all_required_formats_generate_private_revision_manifested_artifacts(self):
        for file_format in ("md", "docx", "pdf", "epub"):
            with self.subTest(file_format=file_format):
                created = self.client.post(
                    f"/api/books/{self.book.id}/exports/",
                    {"format": file_format},
                    format="json",
                )
                self.assertEqual(created.status_code, 201, created.data)
                self.assertEqual(created.data["file_format"], file_format)
                self.assertEqual(created.data["source_manifest"]["chapters"][0]["revision"], 0)
                artifact_id = created.data["id"]
                download = self.client.get(f"/api/books/{self.book.id}/exports/{artifact_id}/download/")
                self.assertEqual(download.status_code, 200)
                data = b"".join(download.streaming_content)
                self.assertGreater(len(data), 20)
                if file_format == "md":
                    self.assertIn(b"# The Sample Manuscript", data)
                    self.assertIn(b"A story begins.", data)
                elif file_format == "docx":
                    self.assertTrue(data.startswith(b"PK"))
                elif file_format == "pdf":
                    self.assertTrue(data.startswith(b"%PDF"))
                else:
                    self.assertTrue(data.startswith(b"PK"))
                    with zipfile.ZipFile(io.BytesIO(data)) as archive:
                        self.assertEqual(archive.namelist()[0], "mimetype")
                        self.assertIn("OEBPS/content.xhtml", archive.namelist())

    def test_export_artifacts_are_not_visible_to_outsiders(self):
        created = self.client.post(f"/api/books/{self.book.id}/exports/", {"format": "md"}, format="json")
        artifact_id = created.data["id"]
        self.client.force_authenticate(user=self.outsider)
        response = self.client.get(f"/api/books/{self.book.id}/exports/{artifact_id}/download/")
        self.assertEqual(response.status_code, 404)

    def test_unsupported_export_format_is_rejected(self):
        response = self.client.post(f"/api/books/{self.book.id}/exports/", {"format": "rtf"}, format="json")
        self.assertEqual(response.status_code, 400)
