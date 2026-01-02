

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

    try:
        cgr = ContentGenerationRequest.objects.select_related("profile").get(id=id)
    except ContentGenerationRequest.DoesNotExist:
        logger.error("ContentGenerationRequest not found", id=id)
        return f"ContentGenerationRequest not found: {id}"

    try:
        plan = plan_blog_post_outline(cgr)
        created_sections = apply_blog_post_outline_to_request(cgr=cgr, plan=plan)
        return f"Created {len(created_sections)} sections for request {id}"
    except Exception as e:
        cgr.status = ContentGenerationRequestStatus.FAILED
        cgr.save(update_fields=["status"])
        raise e
