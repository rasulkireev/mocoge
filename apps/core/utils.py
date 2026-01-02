from __future__ import annotations

import requests

import uuid

from typing import TYPE_CHECKING

from django.db import transaction
from django.forms.utils import ErrorList
from django_q.tasks import async_task

from apps.core.tasks import plan_blog_post_sections_for_request
from apps.core.choices import BlogPostFormatStyle, EmailType

from mocoge.utils import get_mocoge_logger

logger = get_mocoge_logger(__name__)

if TYPE_CHECKING:
    from apps.core.models import Profile


class DivErrorList(ErrorList):
    def __str__(self):
        return self.as_divs()

    def as_divs(self):
        if not self:
            return ""
        return f"""
            <div class="p-4 my-4 bg-red-50 rounded-md border border-red-600 border-solid">
              <div class="flex">
                <div class="flex-shrink-0">
                  <!-- Heroicon name: solid/x-circle -->
                  <svg class="w-5 h-5 text-red-400" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
                    <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clip-rule="evenodd" />
                  </svg>
                </div>
                <div class="ml-3 text-sm text-red-700">
                      {''.join([f'<p>{e}</p>' for e in self])}
                </div>
              </div>
            </div>
         """ # noqa: E501


def ping_healthchecks(ping_id):
    try:
        requests.get(f"https://healthchecks.cr.lvtd.dev/ping/{ping_id}", timeout=10)
    except requests.RequestException as e:
        logger.error("Ping failed", error=e, exc_info=True)



def track_email_sent(email_address: str, email_type: EmailType, profile: Profile = None):
    """
    Track sent emails by creating EmailSent records.
    """
    from apps.core.models import EmailSent

    try:
        email_sent = EmailSent.objects.create(
            email_address=email_address, email_type=email_type, profile=profile
        )
        logger.info(
            "[Track Email Sent] Email tracked successfully",
            email_address=email_address,
            email_type=email_type,
            profile_id=profile.id if profile else None,
            email_sent_id=email_sent.id,
        )
        return email_sent
    except Exception as e:
        logger.error(
            "[Track Email Sent] Failed to track email",
            email_address=email_address,
            email_type=email_type,
            error=str(e),
            exc_info=True,
        )
        return None


def create_content_generation_request(
    profile: Profile | None,
    blog_post_idea: str,
    additional_context: dict | None = None,
    goal_description: str = "",
    links_to_inlcude_in_research: list[str] | None = None,
    keywords_to_use_in_generation: list[str] | None = None,
    output_format_name: str = BlogPostFormatStyle.SEO,
    output_format_prompt: str | None = None,
    output_format_example: str | None = None,
    number_of_sections_to_create: int | None = None,
):
    from apps.core.models import ContentGenerationRequest, GeneratedPost

    with transaction.atomic():
        cgr = ContentGenerationRequest.objects.create(
            profile=profile,
            blog_post_idea=blog_post_idea,
            additional_context=additional_context or {},
            goal_description=goal_description or "",
            links_to_inlcude_in_research=links_to_inlcude_in_research or [],
            keywords_to_use_in_generation=keywords_to_use_in_generation or [],
            output_format_name=output_format_name,
            output_format_prompt=output_format_prompt,
            output_format_example=output_format_example,
            number_of_sections_to_create=number_of_sections_to_create,
        )

        GeneratedPost.objects.create(request=cgr, title="")

    async_task(plan_blog_post_sections_for_request, id=cgr.id)
    logger.info(
        "ContentGenerationRequest created",
        profile_id=profile.id if profile else None,
        request_uuid=str(cgr.uuid),
    )
    return cgr
