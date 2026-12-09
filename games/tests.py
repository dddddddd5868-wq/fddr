from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Game, Note


User = get_user_model()


class NoteViewSetTests(APITestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(username="user1", password="pass12345")
        self.user2 = User.objects.create_user(username="user2", password="pass12345")
        self.game = Game.objects.create(title="Test game")
        self.notes_url = "/api/notes/"

    def test_notes_require_authentication(self):
        response = self.client.get(self.notes_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        response = self.client.post(
            self.notes_url,
            {"text": "My note", "game": self.game.pk},
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_and_list_are_scoped_to_authenticated_user(self):
        self.client.force_authenticate(user=self.user1)
        response = self.client.post(
            self.notes_url,
            {"text": "My note", "game": self.game.pk, "owner": "user2"},
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        note = Note.objects.get(pk=response.data["id"])
        self.assertEqual(note.owner, self.user1)
        self.assertEqual(response.data["owner"], self.user1.username)

        self.client.force_authenticate(user=self.user2)
        response = self.client.get(self.notes_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["results"], [])

    def test_other_user_cannot_retrieve_update_or_delete_note(self):
        note = Note.objects.create(
            text="Private note",
            game=self.game,
            owner=self.user1,
        )
        self.client.force_authenticate(user=self.user2)

        response = self.client.get(f"{self.notes_url}{note.pk}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        response = self.client.patch(
            f"{self.notes_url}{note.pk}/",
            {"text": "Changed"},
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        response = self.client.delete(f"{self.notes_url}{note.pk}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(Note.objects.filter(pk=note.pk).exists())

    def test_owner_can_update_and_delete_note(self):
        note = Note.objects.create(
            text="My note",
            game=self.game,
            owner=self.user1,
        )
        self.client.force_authenticate(user=self.user1)

        response = self.client.patch(
            f"{self.notes_url}{note.pk}/",
            {"text": "Updated note"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["text"], "Updated note")

        response = self.client.delete(f"{self.notes_url}{note.pk}/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Note.objects.filter(pk=note.pk).exists())

    def test_blank_note_text_is_rejected(self):
        self.client.force_authenticate(user=self.user1)

        response = self.client.post(
            self.notes_url,
            {"text": "   ", "game": self.game.pk},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)