from datetime import timedelta
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from helpers.linkedin import UserNotConnectedLinkedIn

from .models import Post

User = get_user_model()


class PostCleanTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="pw-alice-123")

    def make_post(self, **kwargs):
        defaults = {
            "user": self.user,
            "content": "hello world",
            "share_on_linkedin": False,
        }
        defaults.update(kwargs)
        return Post(**defaults)

    def test_requires_schedule_or_share_now(self):
        post = self.make_post()

        with self.assertRaises(ValidationError) as ctx:
            post.full_clean()

        self.assertIn("share_at", ctx.exception.error_dict)
        self.assertIn("share_now", ctx.exception.error_dict)

    def test_rejects_share_now_with_share_at(self):
        post = self.make_post(
            share_now=True, share_at=timezone.now() + timedelta(hours=1)
        )

        with self.assertRaises(ValidationError) as ctx:
            post.full_clean()

        self.assertIn("share_at", ctx.exception.error_dict)

    def test_rejects_short_content_when_sharing_to_linkedin(self):
        post = self.make_post(
            content="four", share_now=True, share_on_linkedin=True
        )

        with self.assertRaises(ValidationError) as ctx:
            post.full_clean()

        self.assertIn("content", ctx.exception.error_dict)

    @patch("posts.models.linkedin.get_linkedin_user_details")
    def test_rejects_unconnected_linkedin(self, get_details):
        get_details.side_effect = UserNotConnectedLinkedIn("not connected")
        post = self.make_post(share_now=True, share_on_linkedin=True)

        with self.assertRaises(ValidationError) as ctx:
            post.full_clean()

        self.assertIn("user", ctx.exception.error_dict)

    def test_rejects_already_shared_post(self):
        post = self.make_post(
            share_now=True,
            share_on_linkedin=True,
            shared_at_linkedin=timezone.now(),
        )

        with self.assertRaises(ValidationError) as ctx:
            post.full_clean()

        self.assertIn("share_on_linkedin", ctx.exception.error_dict)

    def test_valid_scheduled_post(self):
        post = self.make_post(share_at=timezone.now() + timedelta(hours=1))

        post.full_clean()

    @patch("posts.models.linkedin.get_linkedin_user_details")
    def test_valid_linkedin_post_when_connected(self, get_details):
        get_details.return_value = Mock()
        post = self.make_post(share_now=True, share_on_linkedin=True)

        post.full_clean()
