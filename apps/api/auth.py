from django.http import HttpRequest

from apps.core.models import Profile
from apps.api.utils import _get_api_key_from_headers

from mocoge.utils import get_mocoge_logger

logger = get_mocoge_logger(__name__)


class APIKeyAuth:
    def __call__(self, request: HttpRequest) -> Profile | None:
        return self.authenticate(request)

    def authenticate(self, request: HttpRequest) -> Profile | None:
        key = _get_api_key_from_headers(request)
        logger.info("[Django Ninja Auth] API Request with key")
        if not key:
            return None
        try:
            return Profile.objects.get(key=key)
        except Profile.DoesNotExist:
            logger.warning("[Django Ninja Auth] Invalid API key")
            return None


class SessionAuth:
    def authenticate(self, request: HttpRequest) -> Profile | None:
        if hasattr(request, "user") and request.user.is_authenticated:
            logger.info(
                "[Django Ninja Auth] API Request with authenticated user",
                user_id=request.user.id,
            )
            try:
                return request.user.profile
            except Profile.DoesNotExist:
                logger.warning("[Django Ninja Auth] No profile for user", user_id=request.user.id)
                return None
        return None

    def __call__(self, request: HttpRequest):
        return self.authenticate(request)


class SuperuserAPIKeyAuth:
    def __call__(self, request: HttpRequest) -> Profile | None:
        return self.authenticate(request)

    def authenticate(self, request: HttpRequest) -> Profile | None:
        key = _get_api_key_from_headers(request)
        if not key:
            return None
        try:
            profile = Profile.objects.get(key=key)
            if profile.user.is_superuser:
                return profile
            logger.warning(
                "[Django Ninja Auth] Non-superuser attempted admin access",
                profile_id=profile.id,
            )
            return None
        except Profile.DoesNotExist:
            logger.warning("[Django Ninja Auth] Profile does not exist")
            return None


api_key_auth = APIKeyAuth()
session_auth = SessionAuth()
superuser_api_auth = SuperuserAPIKeyAuth()
