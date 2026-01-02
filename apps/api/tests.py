import json

from django.contrib.auth.models import User
from django.test import TestCase

from apps.core.models import ContentGenerationRequest


class ContentGenerationRequestAPITests(TestCase):
    def test_create_content_generation_request_endpoint_with_api_key(self):
        user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="password",
        )
        profile = user.profile

        payload = {
            "blog_post_idea": "A post about prompting best practices",
            "additional_context": {"product_name": "Mocoge"},
            "goal_description": "Get users to sign up",
            "output_format_name": "SEO",
        }

        response = self.client.post(
            "/api/post/create",
            data=json.dumps(payload),
            content_type="application/json",
            headers={"X-API-Key": profile.key},
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "scheduled")
        self.assertTrue(body["id"])

        self.assertTrue(
            ContentGenerationRequest.objects.filter(
                uuid=body["id"],
                profile=profile,
            ).exists()
        )

    def test_create_content_generation_request_endpoint_rejects_invalid_api_key(self):
        payload = {
            "blog_post_idea": "Idea",
            "additional_context": {},
            "goal_description": "Goal",
            "output_format_name": "SEO",
        }

        response = self.client.post(
            "/api/post/create",
            data=json.dumps(payload),
            content_type="application/json",
            headers={"X-API-Key": "not-a-real-key"},
        )

        self.assertIn(response.status_code, (401, 403))
