

import requests
from apps.core.choices import ContentGenerationRequestStatus
from django.conf import settings

from apps.core.models import Profile
from mocoge.utils import get_mocoge_logger

logger = get_mocoge_logger(__name__)


def track_state_change(
    profile_id: int, from_state: str, to_state: str, metadata: dict = None
) -> None:
    from apps.core.models import Profile, ProfileStateTransition

    base_log_data = {
        "profile_id": profile_id,
        "from_state": from_state,
        "to_state": to_state,
        "metadata": metadata,
    }

    try:
        profile = Profile.objects.get(id=profile_id)
    except Profile.DoesNotExist:
        logger.error("[TrackStateChange] Profile not found.", **base_log_data)
        return f"Profile with id {profile_id} not found."

    if from_state != to_state:
        logger.info("[TrackStateChange] Tracking state change", **base_log_data)
        ProfileStateTransition.objects.create(
            profile=profile,
            from_state=from_state,
            to_state=to_state,
            backup_profile_id=profile_id,
            metadata=metadata,
        )
        profile.state = to_state
        profile.save(update_fields=["state"])

    return f"Tracked state change from {from_state} to {to_state} for profile {profile_id}"


def plan_blog_post_sections_for_request(*, id: int) -> str:
    from apps.core.agents.blog_post_planner import (
        apply_blog_post_outline_to_request,
        plan_blog_post_outline,
    )
    from apps.core.models import ContentGenerationRequest
    from django_q.tasks import async_task

    try:
        cgr = ContentGenerationRequest.objects.select_related("profile").get(id=id)
    except ContentGenerationRequest.DoesNotExist:
        logger.error("ContentGenerationRequest not found", id=id)
        return f"ContentGenerationRequest not found: {id}"

    try:
        plan = plan_blog_post_outline(cgr)
        created_sections = apply_blog_post_outline_to_request(cgr=cgr, plan=plan)
        for section in created_sections:
            async_task(create_research_questions_for_section, id=section.id)

        logger.info(
            "Enqueued research question generation for sections",
            profile_id=cgr.profile_id,
            request_uuid=str(cgr.uuid),
            section_count=len(created_sections),
        )
        return f"Created {len(created_sections)} sections for request {id}"
    except Exception as e:
        cgr.status = ContentGenerationRequestStatus.FAILED
        cgr.save(update_fields=["status"])
        raise e


def create_research_questions_for_section(*, id: int) -> str:
    from apps.core.agents.section_research_questions import (
        generate_research_questions_for_section as ai_generate_research_questions,
    )
    from apps.core.models import GeneratedPostResearchQuestion, GeneratedPostSection

    try:
        section = (
            GeneratedPostSection.objects.select_related("post__request", "post__request__profile")
            .get(id=id)
        )
    except GeneratedPostSection.DoesNotExist:
        logger.error("GeneratedPostSection not found", section_id=id)
        return f"GeneratedPostSection not found: {id}"

    post = section.post
    cgr = post.request if post else None
    if not cgr:
        logger.error("GeneratedPostSection has no request", section_id=section.id, post_id=post.id if post else None)
        return f"Section {section.id} has no request"

    existing_qs = list(section.research_questions.all())
    if len(existing_qs) == 3:
        logger.info(
            "Research questions already exist for section",
            profile_id=cgr.profile_id,
            request_uuid=str(cgr.uuid),
            section_id=section.id,
            existing_count=3,
        )
        return f"Research questions already exist for section {section.id}"

    if existing_qs:
        GeneratedPostResearchQuestion.objects.filter(section=section).delete()

    all_titles = list(
        post.blog_post_sections.order_by("order").values_list("title", flat=True)
    )

    questions = ai_generate_research_questions(
        blog_post_idea=cgr.blog_post_idea,
        goal_description=cgr.goal_description or "",
        keywords_to_use_in_generation=list(cgr.keywords_to_use_in_generation or []),
        additional_context=cgr.additional_context or {},
        section_title=section.title,
        section_order=section.order,
        all_section_titles=all_titles,
    )

    if len(questions) != 3:
        logger.error(
            "Unexpected research question count",
            profile_id=cgr.profile_id,
            request_uuid=str(cgr.uuid),
            section_id=section.id,
            question_count=len(questions),
        )
        return f"Unexpected question count ({len(questions)}) for section {section.id}"

    GeneratedPostResearchQuestion.objects.bulk_create(
        [
            GeneratedPostResearchQuestion(
                section=section,
                question=(q[:250].rstrip() if q else ""),
            )
            for q in questions
        ]
    )

    logger.info(
        "Created research questions for section",
        profile_id=cgr.profile_id,
        request_uuid=str(cgr.uuid),
        section_id=section.id,
        question_count=3,
    )

    return f"Created 3 research questions for section {section.id}"
