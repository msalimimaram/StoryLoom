from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from .models import Book, BookRevision


class BookPrivacyTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="author-one", password="test-password-123")
        self.other = user_model.objects.create_user(username="author-two", password="test-password-123")
        self.book = Book.objects.create(owner=self.owner, title="Private manuscript")
        self.client = APIClient()

    def test_anonymous_user_cannot_list_books(self):
        response = self.client.get("/api/books/")
        self.assertEqual(response.status_code, 401)

    def test_users_only_see_their_own_books(self):
        self.client.force_authenticate(user=self.other)
        response = self.client.get("/api/books/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_owner_can_read_book(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.get(f"/api/books/{self.book.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "Private manuscript")

    def test_revision_is_immutable(self):
        revision = BookRevision.objects.create(book=self.book, number=0, author=self.owner, document={}, content_hash="0" * 64)
        revision.document = {"changed": True}
        with self.assertRaises(ValueError):
            revision.save()
