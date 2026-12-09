from datetime import timedelta
from unittest.mock import Mock, patch

from django.test import SimpleTestCase
from django.utils import timezone

from helpers.linkedin import (
    LinkedInShareError,
    UserNotConnectedLinkedIn,
    get_share_headers,
    share_to_linkedin,
)


def make_user(expires_at=None, uid="member-123"):
    token = Mock(token="access-token", expires_at=expires_at)
    tokens = Mock()
    tokens.exists.return_value = True
    tokens.first.return_value = token
    social = Mock(uid=uid)
    social.socialtoken_set.all.return_value = tokens
    user = Mock()
    user.socialaccount_set.filter.return_value.exists.return_value = True
    user.socialaccount_set.get.return_value = social
    return user, social


class GetShareHeadersTests(SimpleTestCase):
    def test_returns_headers(self):
        _, social = make_user()

        headers = get_share_headers(social)

        self.assertEqual(headers["Authorization"], "Bearer access-token")

    def test_raises_when_token_expired(self):
        _, social = make_user(expires_at=timezone.now() - timedelta(minutes=1))

        with self.assertRaisesMessage(LinkedInShareError, "expired"):
            get_share_headers(social)

    def test_raises_when_no_token(self):
        social = Mock()
        social.socialtoken_set.all.return_value.exists.return_value = False

        with self.assertRaisesMessage(LinkedInShareError, "invalid"):
            get_share_headers(social)


class ShareToLinkedInTests(SimpleTestCase):
    def test_returns_post_urn(self):
        user, _ = make_user()
        response = Mock(ok=True, status_code=201, headers={"x-restli-id": "urn:li:share:1"})

        with patch("helpers.linkedin.requests.post", return_value=response) as post:
            urn = share_to_linkedin(user, "hello world")

        self.assertEqual(urn, "urn:li:share:1")
        self.assertEqual(post.call_args.kwargs["timeout"], 15)

    @patch("helpers.linkedin.requests.post")
    def test_raises_descriptive_error(self, post):
        user, _ = make_user()
        response = Mock(ok=False, status_code=422, text="")
        response.json.return_value = {"message": "Duplicate post"}
        post.return_value = response

        with self.assertRaisesMessage(LinkedInShareError, "Duplicate post"):
            share_to_linkedin(user, "hello world")

    @patch("helpers.linkedin.requests.post")
    def test_raises_reconnect_error_on_401(self, post):
        user, _ = make_user()
        post.return_value = Mock(ok=False, status_code=401, text="")

        with self.assertRaisesMessage(LinkedInShareError, "reconnect"):
            share_to_linkedin(user, "hello world")

    def test_raises_when_not_connected(self):
        user = Mock()
        user.socialaccount_set.filter.return_value.exists.return_value = False

        with self.assertRaises(UserNotConnectedLinkedIn):
            share_to_linkedin(user, "hello world")
