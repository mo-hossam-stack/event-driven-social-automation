from django.contrib.auth import get_user_model
from django.utils import timezone
import logging
import requests

logger = logging.getLogger(__name__)

User = get_user_model()


class UserNotConnectedLinkedIn(Exception):
    pass


class LinkedInShareError(Exception):
    pass


def get_linkedin_user_details(user):
    """Return the user's LinkedIn SocialAccount.

    Raises UserNotConnectedLinkedIn if the user has not connected LinkedIn.
    """
    try:
        linkedin_social = user.socialaccount_set.get(provider="linkedin")
    except user.socialaccount_set.model.DoesNotExist:
        raise UserNotConnectedLinkedIn("LinkedIn is not connected on this user.")
    return linkedin_social


def get_share_headers(linkedin_social):
    """Build authorization headers for the LinkedIn API.

    Raises LinkedInShareError if the stored token is missing or expired.
    """
    tokens = linkedin_social.socialtoken_set.all()
    if not tokens.exists():
        raise LinkedInShareError("LinkedIn connection is invalid. Please login again.")
    social_token = tokens.first()
    if social_token.expires_at and social_token.expires_at <= timezone.now():
        raise LinkedInShareError(
            "LinkedIn access token has expired. Please reconnect LinkedIn."
        )
    return {
        "Authorization": f"Bearer {social_token.token}",
        "X-Restli-Protocol-Version": "2.0.0",
    }


def _linkedin_error_message(response) -> str:
    """Extract a readable error message from a LinkedIn API response."""
    try:
        body = response.json()
    except ValueError:
        body = None
    detail = ""
    if isinstance(body, dict):
        detail = (
            body.get("message")
            or body.get("error_description")
            or body.get("error")
            or ""
        )
    if not detail:
        detail = response.text.strip()[:200]
    return (
        f"LinkedIn rejected the request ({response.status_code}): "
        f"{detail or 'no response body'}"
    )


def share_to_linkedin(user, text: str) -> str:
    """Publish `text` to the user's LinkedIn feed and return the post URN.

    Raises UserNotConnectedLinkedIn if LinkedIn is not connected and
    LinkedInShareError if the token is invalid or LinkedIn rejects the post.
    """
    if not user.socialaccount_set.filter(provider="linkedin").exists():
        raise UserNotConnectedLinkedIn("User is not linked to LinkedIn")

    linkedin_social = user.socialaccount_set.get(provider="linkedin")
    linkedin_user_id = linkedin_social.uid

    if not linkedin_user_id:
        raise LinkedInShareError("Invalid LinkedIn User ID")
    headers = get_share_headers(linkedin_social)
    endpoint = "https://api.linkedin.com/v2/ugcPosts"
    payload = {
        "author": f"urn:li:person:{linkedin_user_id}",
        "lifecycleState": "PUBLISHED",
        "specificContent": {
            "com.linkedin.ugc.ShareContent": {
                "shareCommentary": {"text": text},
                "shareMediaCategory": "NONE",
            }
        },
        "visibility": {
            "com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"
        },
    }

    response = requests.post(endpoint, json=payload, headers=headers, timeout=15)
    if response.status_code == 401:
        raise LinkedInShareError(
            "LinkedIn authentication failed. Please reconnect LinkedIn."
        )
    if not response.ok:
        raise LinkedInShareError(_linkedin_error_message(response))

    post_urn = response.headers.get("x-restli-id", "")
    if not post_urn:
        raise LinkedInShareError("LinkedIn returned no post URN")

    logger.info("LinkedIn post created (urn=%s)", post_urn)
    return post_urn
