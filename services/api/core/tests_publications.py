import io
import hashlib

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image
from rest_framework.test import APIClient

from .models import Asset, Book, BookMembership, Chapter, Entitlement, Publication


class PublicationAccessTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="publisher", password="test-password-123")
        self.reader = user_model.objects.create_user(username="subscriber", password="test-password-123")
        self.editor = user_model.objects.create_user(username="publication-editor", password="test-password-123")
        self.book = Book.objects.create(owner=self.owner, title="Public story", description="A public description.")
        self.chapter = Chapter.objects.create(
            book=self.book,
            title="Opening",
            document={"schemaVersion": 1, "direction": "auto", "blocks": [
                {"id": "p1", "type": "paragraph", "text": "The public sample begins here."},
                {"id": "p2", "type": "paragraph", "text": "The second paragraph continues."},
            ]},
        )
        BookMembership.objects.create(book=self.book, user=self.editor, role=BookMembership.Role.EDITOR)
        self.client = APIClient()

    def publish(self, access_type="free", price_minor=0):
        self.client.force_authenticate(user=self.owner)
        return self.client.post(f"/api/books/{self.book.id}/publish/", {
            "slug": "public-story",
            "access_type": access_type,
            "price_minor": price_minor,
            "currency": "EUR",
        }, format="json")

    def test_free_publication_exposes_content_to_anonymous_readers(self):
        published = self.publish()
        self.assertEqual(published.status_code, 201)
        self.client.force_authenticate(user=None)
        response = self.client.get("/api/publications/public-story/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["locked"])
        self.assertEqual(response.data["content"]["chapters"][0]["title"], "Opening")

    def test_paid_publication_requires_an_entitlement(self):
        published = self.publish(access_type="paid", price_minor=499)
        self.assertEqual(published.status_code, 201)
        self.client.force_authenticate(user=self.reader)
        locked = self.client.get("/api/publications/public-story/")
        self.assertEqual(locked.status_code, 200)
        self.assertTrue(locked.data["locked"])
        self.assertNotIn("content", locked.data)
        publication = Publication.objects.get(book=self.book)
        Entitlement.objects.create(publication=publication, user=self.reader, source=Entitlement.Source.PURCHASE)
        unlocked = self.client.get("/api/publications/public-story/")
        self.assertEqual(unlocked.status_code, 200)
        self.assertFalse(unlocked.data["locked"])
        self.assertIn("content", unlocked.data)

    def test_only_owner_can_publish_and_unpublish(self):
        self.client.force_authenticate(user=self.editor)
        denied = self.client.post(f"/api/books/{self.book.id}/publish/", {"slug": "public-story"}, format="json")
        self.assertEqual(denied.status_code, 403)
        self.client.force_authenticate(user=self.owner)
        self.assertEqual(self.publish().status_code, 201)
        unpublished = self.client.post(f"/api/books/{self.book.id}/unpublish/", {}, format="json")
        self.assertEqual(unpublished.status_code, 200)
        self.client.force_authenticate(user=None)
        missing = self.client.get("/api/publications/public-story/")
        self.assertEqual(missing.status_code, 404)

    def test_public_free_media_can_be_downloaded_without_exposing_private_assets(self):
        image_buffer = io.BytesIO()
        Image.new("RGB", (2, 2), color=(30, 70, 90)).save(image_buffer, format="PNG")
        image_bytes = image_buffer.getvalue()
        asset = Asset.objects.create(
            owner=self.owner,
            book=self.book,
            chapter=self.chapter,
            kind=Asset.Kind.IMAGE,
            file=SimpleUploadedFile("cover.png", image_bytes, content_type="image/png"),
            original_filename="cover.png",
            content_type="image/png",
            file_size=len(image_bytes),
            checksum=hashlib.sha256(image_bytes).hexdigest(),
        )
        self.assertEqual(self.publish().status_code, 201)
        self.client.force_authenticate(user=None)
        response = self.client.get(f"/api/assets/{asset.id}/download/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), image_bytes)
