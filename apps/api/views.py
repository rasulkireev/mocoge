from django.http import HttpRequest
from django.db import connection
from django.core.cache import cache
from ninja import NinjaAPI
from ninja.errors import HttpError

from apps.api.auth import api_key_auth, session_auth, superuser_api_auth
from apps.core.choices import BlogPostFormatStyle
from apps.core.models import Feedback
from apps.core.utils import create_content_generation_request
from apps.blog.models import BlogPost
from apps.api.schemas import (
    SubmitFeedbackIn,
    SubmitFeedbackOut,
    BlogPostIn,
    BlogPostOut,
    UserSettingsOut,
    ContentGenerationRequestIn,
    ContentGenerationRequestOut,
)

from mocoge.utils import get_mocoge_logger

logger = get_mocoge_logger(__name__)

api = NinjaAPI()

@api.get("/healthcheck", auth=None, include_in_schema=True, tags=["public"])
def healthcheck(request: HttpRequest):
    """
    Comprehensive healthcheck endpoint for monitoring and load balancers.
    Checks database and Redis connectivity.
    Returns 200 OK if all services are healthy, 503 if any service is down.
    """
    health_status = {
        "status": "healthy",
        "checks": {
            "database": "unknown",
            "redis": "unknown",
        }
    }

    all_healthy = True

    # Check database connectivity
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        health_status["checks"]["database"] = "healthy"
    except Exception as e:
        health_status["checks"]["database"] = "unhealthy"
        all_healthy = False
        logger.error(
            "Healthcheck failed: Database connection error",
            error=str(e),
            exc_info=True
        )

    # Check Redis connectivity
    try:
        cache_key = "healthcheck_test"
        cache_value = "ok"
        cache.set(cache_key, cache_value, timeout=10)
        retrieved_value = cache.get(cache_key)

        if retrieved_value == cache_value:
            health_status["checks"]["redis"] = "healthy"
        else:
            health_status["checks"]["redis"] = "unhealthy"
            all_healthy = False
            logger.error(
                "Healthcheck failed: Redis value mismatch",
                expected=cache_value,
                retrieved=retrieved_value
            )
    except Exception as e:
        health_status["checks"]["redis"] = "unhealthy"
        all_healthy = False
        logger.error(
            "Healthcheck failed: Redis connection error",
            error=str(e),
            exc_info=True
        )

    # Update overall status
    if all_healthy:
        health_status["status"] = "healthy"
        logger.info(
            "Healthcheck passed: All services healthy",
            database=health_status["checks"]["database"],
            redis=health_status["checks"]["redis"]
        )
        return health_status
    else:
        health_status["status"] = "unhealthy"
        logger.error(
            "Healthcheck failed: One or more services unhealthy",
            database=health_status["checks"]["database"],
            redis=health_status["checks"]["redis"]
        )
        return 503, health_status


@api.post(
    "/submit-feedback",
    response=SubmitFeedbackOut,
    auth=[session_auth],
    include_in_schema=False,
    tags=["private"],
)
def submit_feedback(request: HttpRequest, data: SubmitFeedbackIn):
    profile = request.auth
    try:
        Feedback.objects.create(profile=profile, feedback=data.feedback, page=data.page)
        return {"success": True, "message": "Feedback submitted successfully"}
    except Exception as e:
        logger.error("Failed to submit feedback", error=str(e), profile_id=profile.id)
        return {"success": False, "message": "Failed to submit feedback. Please try again."}



@api.post(
    "/blog-posts/submit",
    response=BlogPostOut,
    auth=[superuser_api_auth],
    include_in_schema=False,
    tags=["admin"],
)
def submit_blog_post(request: HttpRequest, data: BlogPostIn):
    profile = request.auth

    if not profile or not getattr(profile.user, "is_superuser", False):
        return 403, BlogPostOut(status="error", message="Forbidden: superuser access required.")

    try:
        BlogPost.objects.create(
            title=data.title,
            description=data.description,
            slug=data.slug,
            tags=data.tags,
            content=data.content,
            status=data.status,
            # icon and image are ignored for now (file upload not handled)
        )
        return BlogPostOut(status="success", message="Blog post submitted successfully.")
    except Exception as e:
        return BlogPostOut(status="failure", message=f"Failed to submit blog post: {str(e)}")


@api.get(
    "/user/settings",
    response=UserSettingsOut,
    auth=[session_auth],
    include_in_schema=False,
    tags=["private"],
)
def user_settings(request: HttpRequest):
    profile = request.auth
    try:
        profile_data = {
            "has_pro_subscription": profile.has_active_subscription,
        }
        data = {"profile": profile_data}

        return data
    except Exception as e:
        logger.error(
            "Error fetching user settings",
            error=str(e),
            profile_id=profile.id,
            exc_info=True,
        )
        raise HttpError(500, "An unexpected error occurred.")


@api.post(
    "/post/create",
    response=ContentGenerationRequestOut,
    auth=[api_key_auth],
    include_in_schema=True,
    tags=["public"],
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "example": {
                        "blog_post_idea": "How to write better landing pages for a SaaS",
                        "additional_context": {
                            "product_name": "Mocoge",
                            "product_url": "https://mocoge.com",
                            "target_audience": "Indie hackers building B2B SaaS",
                        },
                        "goal_description": "Generate an SEO-focused blog post that drives signups.",
                        "links_to_inlcude_in_research": [
                            "https://example.com/landing-page-guide",
                            "https://example.com/saas-copywriting",
                        ],
                        "keywords_to_use_in_generation": [
                            "saas landing page",
                            "landing page copywriting",
                            "b2b saas marketing",
                        ],
                        "output_format_name": "SEO",
                    }
                }
            }
        }
    },
)
def create_content_generation_request_endpoint(request: HttpRequest, data: ContentGenerationRequestIn):
    profile = request.auth

    output_format_name = data.output_format_name or BlogPostFormatStyle.SEO
    if output_format_name not in BlogPostFormatStyle.values:
        raise HttpError(400, "Invalid output_format_name.")

    if data.number_of_sections_to_create is not None and not (1 <= data.number_of_sections_to_create <= 12):
        raise HttpError(400, "number_of_sections_to_create must be between 1 and 12.")

    if output_format_name == BlogPostFormatStyle.CUSTOM and (
        not data.output_format_prompt or not data.output_format_example
    ):
        raise HttpError(
            400,
            "output_format_prompt and output_format_example are required when output_format_name is CUSTOM.",
        )

    try:
        cgr = create_content_generation_request(
            profile=profile,
            blog_post_idea=data.blog_post_idea,
            additional_context=data.additional_context or {},
            goal_description=data.goal_description or "",
            links_to_inlcude_in_research=data.links_to_inlcude_in_research or [],
            keywords_to_use_in_generation=data.keywords_to_use_in_generation or [],
            output_format_name=output_format_name,
            output_format_prompt=data.output_format_prompt,
            output_format_example=data.output_format_example,
            number_of_sections_to_create=data.number_of_sections_to_create,
        )
    except Exception as e:
        logger.error(
            "Failed to create ContentGenerationRequest",
            error=str(e),
            profile_id=profile.id if profile else None,
            exc_info=True,
        )
        raise HttpError(500, "An unexpected error occurred.")

    return ContentGenerationRequestOut(id=str(cgr.uuid), status="scheduled")
