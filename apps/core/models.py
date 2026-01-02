from decimal import Decimal, InvalidOperation


from django.contrib.auth.models import User
from django.db import models
from django.urls import reverse
from django.contrib.postgres.fields import ArrayField
from django_q.tasks import async_task

from apps.core.base_models import BaseModel
from apps.core.choices import BlogPostFormatStyle, ContentGenerationRequestStatus, ProfileStates, EmailType
from apps.core.model_utils import generate_random_key


from mocoge.utils import get_mocoge_logger

logger = get_mocoge_logger(__name__)


class Profile(BaseModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    key = models.CharField(max_length=30, unique=True, default=generate_random_key)

    subscription = models.ForeignKey(
        "djstripe.Subscription",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="profile",
        help_text="The user's Stripe Subscription object, if it exists",
    )
    product = models.ForeignKey(
        "djstripe.Product",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="profile",
        help_text="The user's Stripe Product object, if it exists",
    )
    customer = models.ForeignKey(
        "djstripe.Customer",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="profile",
        help_text="The user's Stripe Customer object, if it exists",
    )


    state = models.CharField(
        max_length=255,
        choices=ProfileStates.choices,
        default=ProfileStates.STRANGER,
        help_text="The current state of the user's profile",
    )

    def track_state_change(self, to_state, metadata=None):
        from apps.core.tasks import track_state_change
        merged_metadata = {**(metadata or {}), "source_function": "Profile - track_state_change"}
        async_task(
            track_state_change,
            profile_id=self.id,
            from_state=self.current_state,
            to_state=to_state,
            metadata=merged_metadata,
            group="Track State Change",
        )

    @property
    def current_state(self):
        if not self.state_transitions.all().exists():
            return ProfileStates.STRANGER
        latest_transition = self.state_transitions.latest("created_at")
        return latest_transition.to_state


    @property
    def has_active_subscription(self):
        return (
            self.current_state
            in [
                ProfileStates.SUBSCRIBED,
                ProfileStates.CANCELLED,
            ]
            or self.user.is_superuser
        )

class ProfileStateTransition(BaseModel):
    profile = models.ForeignKey(
        Profile,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="state_transitions",
    )
    from_state = models.CharField(max_length=255, choices=ProfileStates.choices)
    to_state = models.CharField(max_length=255, choices=ProfileStates.choices)
    backup_profile_id = models.IntegerField()
    metadata = models.JSONField(null=True, blank=True)

class Feedback(BaseModel):
    profile = models.ForeignKey(
        Profile,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="feedback",
        help_text="The user who submitted the feedback",
    )
    feedback = models.TextField(
        help_text="The feedback text",
    )
    page = models.CharField(
        max_length=255,
        help_text="The page where the feedback was submitted",
    )

    def __str__(self):
        return f"{self.profile.user.email}: {self.feedback}"

    def save(self, *args, **kwargs):
        is_new = self._state.adding
        super().save(*args, **kwargs)

        if is_new:
            from django.conf import settings
            from django.core.mail import send_mail

            from apps.core.utils import track_email_sent

            subject = "New Feedback Submitted"
            message = f"""
                New feedback was submitted:\n\n
                User: {self.profile.user.email if self.profile else "Anonymous"}
                Feedback: {self.feedback}
                Page: {self.page}
            """
            from_email = settings.DEFAULT_FROM_EMAIL
            recipient_list = [settings.DEFAULT_FROM_EMAIL]

            send_mail(subject, message, from_email, recipient_list, fail_silently=True)

            for recipient_email in recipient_list:
                track_email_sent(
                    email_address=recipient_email,
                    email_type=EmailType.FEEDBACK_NOTIFICATION,
                    profile=self.profile,
                )

class EmailSent(BaseModel):
    email_address = models.EmailField(help_text="The recipient email address")
    email_type = models.CharField(
        max_length=50, choices=EmailType.choices, help_text="Type of email sent"
    )
    profile = models.ForeignKey(
        Profile,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="emails_sent",
        help_text="Associated user profile, if applicable",
    )

    class Meta:
        verbose_name = "Email Sent"
        verbose_name_plural = "Emails Sent"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.email_type} to {self.email_address}"


class ContentGenerationRequest(BaseModel):
    profile = models.ForeignKey(
        Profile,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="content_generation_requests",
    )

    blog_post_idea = models.TextField(help_text="The blog post idea")

    links_to_inlcude_in_research = ArrayField(
      models.URLField(),
      blank=True,
      default=list,
      help_text="Links to use for the content generation. These will be used to generate the content.",
    )
    keywords_to_use_in_generation = ArrayField(
      models.CharField(max_length=255),
      blank=True,
      default=list,
      help_text="Keywords to use for the content generation. These will be used to generate the content.",
    )

    # E.G. {
    #   "product_name": "My Product",
    #   "product_description": "My Product description",
    #   "product_price": "100",
    #   "product_url": "https://example.com",
    #   ...
    # }
    additional_context = models.JSONField(
      null=True,
      blank=True,
      help_text="Additional context for the content generation.",
      default=dict,
    )

    # E.G. "Make {my_product} look better then competitor."
    goal_description = models.TextField(
        help_text="What the user is trying to achieve with this post.",
        blank=True,
        default="",
    )

    # `output_format_prompt` and `output_format_example` are only needed if the user selects
    # `CUSTOM` for `output_format_name`. In other cases, prompt and example will be provided.
    output_format_name = models.CharField(
      max_length=255,
      choices=BlogPostFormatStyle.choices,
      default=BlogPostFormatStyle.SEO,
      help_text="The output format"
    )
    output_format_prompt = models.TextField(help_text="The prompt for the output format", null=True, blank=True)
    output_format_example = models.TextField(help_text="The example of the output format", null=True, blank=True)

    number_of_sections_to_create = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Optional override for how many outline sections to create (excluding introduction/conclusion).",
    )

    status = models.CharField(
      max_length=255,
      choices=ContentGenerationRequestStatus.choices,
      default=ContentGenerationRequestStatus.IN_PROGRESS,
      help_text="The status of the content generation request",
    )


class GeneratedPost(BaseModel):
    request = models.ForeignKey(
        ContentGenerationRequest,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="generated_blog_posts",
    )

    title = models.CharField(max_length=250, blank=True)
    description = models.TextField(blank=True, default="")
    tags = models.TextField(blank=True, default="")
    content = models.TextField(blank=True, default="")

    is_ready = models.BooleanField(default=False)


class GeneratedPostSection(BaseModel):
    post = models.ForeignKey(
        GeneratedPost,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="blog_post_sections",
    )

    title = models.CharField(max_length=250)
    content = models.TextField(blank=True, default="")
    order = models.IntegerField(default=0)


class GeneratedPostResearchQuestion(BaseModel):
    section = models.ForeignKey(
        GeneratedPostSection,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="research_questions",
    )
    question = models.CharField(max_length=250)


class GeneratedPostResearchLink(BaseModel):
    research_question = models.ForeignKey(
        GeneratedPostResearchQuestion,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="research_links",
    )

    # initial data
    url = models.URLField(max_length=200)
    title = models.CharField(max_length=500, blank=True, default="")
    author = models.CharField(max_length=250, blank=True, default="")
    published_date = models.DateTimeField(null=True, blank=True)

    # jina augmentation
    date_scraped = models.DateTimeField(auto_now_add=True)
    content = models.TextField(blank=True, default="")
    description = models.TextField(blank=True, default="")

    # ai augmentation
    date_analyzed = models.DateTimeField(null=True, blank=True)
    summary_for_question_research = models.TextField(blank=True, default="")
    general_summary = models.TextField(blank=True)
    answer_to_question = models.TextField(blank=True, default="")