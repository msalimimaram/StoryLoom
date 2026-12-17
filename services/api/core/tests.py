from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Book, BookMembership, BookRevision, Chapter


class AuthenticationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_registration_creates_user_and_password_hash(self):
        response = self.client.post("/api/auth/register/", {
            "username": "new-author",
            "email": "author@example.test",
            "password": "a-very-long-password-123",
        }, format="json")
        self.assertEqual(response.status_code, 201)
        user = get_user_model().objects.get(username="new-author")
        self.assertNotEqual(user.password, "a-very-long-password-123")
        self.assertTrue(user.check_password("a-very-long-password-123"))

    def test_registration_rejects_duplicate_email(self):
        user_model = get_user_model()
        user_model.objects.create_user(username="first", email="same@example.test", password="some-password-123")
        response = self.client.post("/api/auth/register/", {
            "username": "second",
            "email": "SAME@example.test",
            "password": "another-password-123",
        }, format="json")
        self.assertEqual(response.status_code, 400)


class BookPrivacyTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="author-one", email="owner@example.test", password="test-password-123")
        self.other = user_model.objects.create_user(username="author-two", email="other@example.test", password="test-password-123")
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
        with self.assertRaises(ValueError):
            revision.delete()

    def test_other_member_cannot_access_book(self):
        self.client.force_authenticate(user=self.other)
        response = self.client.get(f"/api/books/{self.book.id}/")
        self.assertEqual(response.status_code, 404)

    def test_reader_cannot_change_chapter(self):
        chapter = Chapter.objects.create(book=self.book, title="Chapter one")
        BookMembership.objects.create(book=self.book, user=self.other, role=BookMembership.Role.READER)
        self.client.force_authenticate(user=self.other)
        read_response = self.client.get(f"/api/chapters/{chapter.id}/")
        self.assertEqual(read_response.status_code, 200)
        update_response = self.client.patch(f"/api/chapters/{chapter.id}/", {"title": "Tampered"}, format="json")
        self.assertEqual(update_response.status_code, 403)

    def test_book_create_bootstraps_workflow_and_revision(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.post("/api/books/", {"title": "New book"}, format="json")
        self.assertEqual(response.status_code, 201)
        created = Book.objects.get(pk=response.data["id"])
        self.assertEqual(created.revisions.count(), 1)
        self.assertEqual(created.workflow_stages.count(), 9)

    def test_stale_book_update_returns_conflict(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.patch(
            f"/api/books/{self.book.id}/",
            {"title": "New title", "expected_revision": 9},
            format="json",
        )
        self.assertEqual(response.status_code, 409)
        self.book.refresh_from_db()
        self.assertEqual(self.book.title, "Private manuscript")

    def test_revision_restore_creates_new_revision_without_rewriting_history(self):
        self.client.force_authenticate(user=self.owner)
        self.book.document = {"schemaVersion": 1, "blocks": [{"id": "a", "type": "paragraph", "text": "first"}]}
        self.book.save()
        first = BookRevision.objects.create(book=self.book, number=0, author=self.owner, document=self.book.document, content_hash="a" * 64)
        self.book.document = {"schemaVersion": 1, "blocks": [{"id": "b", "type": "paragraph", "text": "second"}]}
        self.book.revision_number = 1
        self.book.save()
        BookRevision.objects.create(book=self.book, number=1, author=self.owner, document=self.book.document, content_hash="b" * 64)
        response = self.client.post(f"/api/books/{self.book.id}/revisions/", {
            "revision_id": str(first.id), "expected_revision": 1,
        }, format="json")
        self.assertEqual(response.status_code, 200)
        self.book.refresh_from_db()
        self.assertEqual(self.book.revision_number, 2)
        self.assertEqual(self.book.document, first.document)
        self.assertEqual(self.book.revisions.count(), 3)

    def test_owner_can_add_and_remove_collaborator(self):
        self.client.force_authenticate(user=self.owner)
        added = self.client.post(f"/api/books/{self.book.id}/members/", {
            "username": self.other.username, "role": "editor",
        }, format="json")
        self.assertEqual(added.status_code, 201)
        self.assertEqual(added.data["role"], "editor")
        self.client.force_authenticate(user=self.other)
        book_read = self.client.get(f"/api/books/{self.book.id}/")
        self.assertEqual(book_read.status_code, 200)
        chapter_create = self.client.post("/api/chapters/", {
            "book": str(self.book.id), "title": "Collaborative chapter", "position": 0,
        }, format="json")
        self.assertEqual(chapter_create.status_code, 201)
        self.client.force_authenticate(user=self.owner)
        removed = self.client.delete(f"/api/books/{self.book.id}/members/{added.data['id']}/")
        self.assertEqual(removed.status_code, 204)
        self.client.force_authenticate(user=self.other)
        denied = self.client.get(f"/api/books/{self.book.id}/")
        self.assertEqual(denied.status_code, 404)
