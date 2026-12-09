from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from .models import Post

User = get_user_model()


class PostCancelViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="pw-alice-123")
        self.other_user = User.objects.create_user(
            username="bob", password="pw-bob-123"
        )

    def make_post(self, **kwargs):
        defaults = {
            "user": self.user,
            "content": "a scheduled post",
            "share_at": timezone.now() + timedelta(hours=1),
        }
        defaults.update(kwargs)
        return Post.objects.create(**defaults)

    def test_owner_can_cancel_scheduled_post(self):
        post = self.make_post()
        self.client.force_login(self.user)

        response = self.client.post(f"/posts/{post.pk}/cancel/")

        self.assertRedirects(response, f"/posts/{post.pk}/")
        post.refresh_from_db()
        self.assertIsNotNone(post.cancelled_at)

    def test_cannot_cancel_another_users_post(self):
        post = self.make_post(user=self.other_user)
        self.client.force_login(self.user)

        response = self.client.post(f"/posts/{post.pk}/cancel/")

        self.assertEqual(response.status_code, 404)
        post.refresh_from_db()
        self.assertIsNone(post.cancelled_at)

    def test_cannot_cancel_shared_post(self):
        post = self.make_post(shared_at_linkedin=timezone.now())
        self.client.force_login(self.user)

        response = self.client.post(f"/posts/{post.pk}/cancel/")

        self.assertRedirects(response, f"/posts/{post.pk}/")
        post.refresh_from_db()
        self.assertIsNone(post.cancelled_at)

    def test_cancel_requires_login(self):
        post = self.make_post()

        response = self.client.post(f"/posts/{post.pk}/cancel/")

        self.assertEqual(response.status_code, 302)
        post.refresh_from_db()
        self.assertIsNone(post.cancelled_at)

    def test_cancel_requires_post(self):
        post = self.make_post()
        self.client.force_login(self.user)

        response = self.client.get(f"/posts/{post.pk}/cancel/")

        self.assertEqual(response.status_code, 405)

    def test_cancelled_post_shows_status_and_no_cancel_button(self):
        post = self.make_post(cancelled_at=timezone.now())
        self.client.force_login(self.user)

        response = self.client.get(f"/posts/{post.pk}/")

        self.assertContains(response, "Cancelled at")
        self.assertNotContains(response, "Cancel post")


class ShareToLinkedInCancelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="pw-alice-123")

    @patch("scheduler.functions.share_to_linkedin")
    def test_cancelled_post_is_not_shared(self, share):
        post = Post.objects.create(
            user=self.user,
            content="cancelled post",
            share_now=True,
            cancelled_at=timezone.now(),
        )

        from scheduler.functions import _share_to_linkedin

        result = _share_to_linkedin(post.pk)

        self.assertEqual(result, "cancelled")
        share.assert_not_called()
        post.refresh_from_db()
        self.assertIsNone(post.shared_at_linkedin)
