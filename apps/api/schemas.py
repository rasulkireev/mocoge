from ninja import Schema
from typing import Optional

from apps.blog.choices import BlogPostStatus


class SubmitFeedbackIn(Schema):
    feedback: str
    page: str

class SubmitFeedbackOut(Schema):
    success: bool
    message: str


class BlogPostIn(Schema):
    title: str
    description: str = ""
    slug: str
    tags: str = ""
    content: str
    icon: Optional[str] = None  # URL or base64 string
    image: Optional[str] = None  # URL or base64 string
    status: BlogPostStatus = BlogPostStatus.DRAFT


class BlogPostOut(Schema):
    status: str  # API response status: 'success' or 'failure'
    message: str



class ProfileSettingsOut(Schema):
    has_pro_subscription: bool


class UserSettingsOut(Schema):
    profile: ProfileSettingsOut


class ContentGenerationRequestIn(Schema):
    blog_post_idea: str
    additional_context: Optional[dict] = None
    goal_description: Optional[str] = ""
    links_to_inlcude_in_research: Optional[list[str]] = None
    keywords_to_use_in_generation: Optional[list[str]] = None
    output_format_name: str = "SEO"
    output_format_prompt: Optional[str] = None
    output_format_example: Optional[str] = None
    number_of_sections_to_create: Optional[int] = None


class ContentGenerationRequestOut(Schema):
    id: str
    status: str = "scheduled"
