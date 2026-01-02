from __future__ import annotations

from dataclasses import dataclass

from django.conf import settings
from django.db import transaction
from pydantic_ai import Agent, RunContext
from pydantic import BaseModel, Field

from apps.core.agents.base import build_model
from apps.core.models import ContentGenerationRequest, GeneratedPost, GeneratedPostSection
from mocoge.utils import get_mocoge_logger

logger = get_mocoge_logger(__name__)


class BlogPostOutlineSection(BaseModel):
    title: str = Field(min_length=3, max_length=90)
    summary: str = Field(min_length=10, max_length=400)


class BlogPostOutlinePlan(BaseModel):
    working_title: str = Field(min_length=3, max_length=140)
    sections: list[BlogPostOutlineSection] = Field(min_length=1, max_length=12)


class ContentGenerationRequestContext(BaseModel):
    blog_post_idea: str
    goal_description: str
    keywords_to_use_in_generation: list[str]
    links_to_inlcude_in_research: list[str]
    additional_context: dict
    output_format_name: str
    output_format_prompt: str | None
    output_format_example: str | None
    target_section_count: int


@dataclass(frozen=True, slots=True)
class BlogPostPlannerDeps:
    request: ContentGenerationRequestContext


SYSTEM_PROMPT = """You are a blog post planning agent.

Given a content generation request, produce a clear blog post outline as an ordered list of sections.

Rules:
- Return a plan that matches the requested format/style.
- Prefer section titles that are specific, not generic.
- Section titles are <h2> headings: aim for 3-12 words, and avoid going over 15 words.
- Do NOT add h2 to titles, just the name
- Do NOT include an "Introduction" section. The user will add it manually.
- Do NOT include a "Conclusion" section. The user will add it manually.
- Avoid fluff, avoid repeating the same idea across multiple sections.
- Do not include a "References" or "Sources" section.
- If keywords are provided, incorporate them naturally into section titles where it makes sense.
"""

_BLOCKED_SECTION_TITLES = ("introduction", "conclusion")


def _compute_target_section_count(cgr: ContentGenerationRequest) -> int:
    requested = cgr.number_of_sections_to_create

    if requested is None:
        return 4
    return min(max(int(requested), 1), 12)

def _is_blocked_section_title(title: str) -> bool:
    normalized = title.strip().lower()
    for blocked in _BLOCKED_SECTION_TITLES:
        if normalized == blocked or normalized.startswith(f"{blocked}:") or normalized.startswith(f"{blocked} "):
            return True
    return False


def _shorten_section_title(title: str) -> str:
    t = title.strip()
    t = t.replace("<h2>", "").replace("</h2>", "")
    t = " ".join(t.split())

    for sep in (": ", " — ", " – ", " - "):
        if sep in t:
            left = t.split(sep, 1)[0].strip()
            if left:
                t = left
            break

    words = t.split()
    if len(words) > 12:
        t = " ".join(words[:12])
    return t


def _filter_and_limit_sections(
    plan: BlogPostOutlinePlan,
    *,
    target_section_count: int,
) -> BlogPostOutlinePlan:
    shortened_count = 0
    for s in plan.sections:
        new_title = _shorten_section_title(s.title)
        if new_title != s.title:
            shortened_count += 1
            s.title = new_title

    plan.sections = [s for s in plan.sections if not _is_blocked_section_title(s.title)][:target_section_count]
    if shortened_count:
        logger.info("Shortened verbose section titles", shortened_count=shortened_count)
    return plan


def _build_agent(
  model_provider: str = "openai",
  model_label: str = "balanced",
):
    model = build_model(
      provider=model_provider,
      label=model_label,
    )

    agent = Agent(
        model=model,
        deps_type=BlogPostPlannerDeps,
        output_type=BlogPostOutlinePlan,
        system_prompt=SYSTEM_PROMPT,
    )

    @agent.system_prompt
    def _request_prompt(ctx: RunContext[BlogPostPlannerDeps]) -> str:
        r = ctx.deps.request

        style_bits: list[str] = []
        style_bits.append(f"Output format name: {r.output_format_name}")
        if r.output_format_prompt:
            style_bits.append(f"Output format prompt: {r.output_format_prompt}")
        if r.output_format_example:
            style_bits.append(f"Output format example: {r.output_format_example}")

        keywords = ", ".join(r.keywords_to_use_in_generation) if r.keywords_to_use_in_generation else "None"
        links = "\n".join(f"- {u}" for u in r.links_to_inlcude_in_research) if r.links_to_inlcude_in_research else "None"

        additional_context_str = r.additional_context if r.additional_context else {}

        return (
            "Request:\n"
            f"- Blog post idea: {r.blog_post_idea}\n"
            f"- Goal: {r.goal_description or 'None'}\n"
            f"- Keywords: {keywords}\n"
            f"- Research links:\n{links}\n"
            f"- Additional context: {additional_context_str}\n\n"
            "Style constraints:\n"
            + "\n".join(f"- {b}" for b in style_bits)
            + "\n\n"
            "Output requirements:\n"
            f"- Produce exactly {r.target_section_count} sections.\n"
            '- Do NOT create an "Introduction" or "Conclusion" section.\n'
            "- Section titles are <h2> headings: aim for 3-12 words, and avoid going over 15 words.\n"
            "- Each section must have a title and a 1-3 sentence summary.\n"
        )

    return agent


def _build_request_context(cgr: ContentGenerationRequest) -> ContentGenerationRequestContext:
    return ContentGenerationRequestContext(
        blog_post_idea=cgr.blog_post_idea,
        goal_description=cgr.goal_description or "",
        keywords_to_use_in_generation=list(cgr.keywords_to_use_in_generation or []),
        links_to_inlcude_in_research=list(cgr.links_to_inlcude_in_research or []),
        additional_context=cgr.additional_context or {},
        output_format_name=cgr.output_format_name,
        output_format_prompt=cgr.output_format_prompt,
        output_format_example=cgr.output_format_example,
        target_section_count=_compute_target_section_count(cgr),
    )


def plan_blog_post_outline(cgr: ContentGenerationRequest) -> BlogPostOutlinePlan:
    agent = _build_agent()
    ctx = BlogPostPlannerDeps(request=_build_request_context(cgr))

    profile_id = cgr.profile_id
    request_uuid = str(cgr.uuid)

    logger.info(
        "Planning blog post outline",
        profile_id=profile_id,
        request_uuid=request_uuid,
        target_section_count=ctx.request.target_section_count,
    )

    result = agent.run_sync(
        f"Create the best possible outline with exactly {ctx.request.target_section_count} sections.",
        deps=ctx,
    )
    plan: BlogPostOutlinePlan = result.output
    plan = _filter_and_limit_sections(plan, target_section_count=ctx.request.target_section_count)

    logger.info(
        "Blog post outline planned",
        profile_id=profile_id,
        request_uuid=request_uuid,
        section_count=len(plan.sections),
    )

    return plan


def apply_blog_post_outline_to_request(
    *,
    cgr: ContentGenerationRequest,
    plan: BlogPostOutlinePlan,
    replace_existing: bool = True,
) -> list[GeneratedPostSection]:
    with transaction.atomic():
        post, _ = GeneratedPost.objects.get_or_create(request=cgr, defaults={"title": ""})

        if replace_existing:
            GeneratedPostSection.objects.filter(post=post).delete()

        created: list[GeneratedPostSection] = []
        for idx, section in enumerate(plan.sections):
            created.append(
                GeneratedPostSection.objects.create(
                    post=post,
                    title=section.title,
                    content="",
                    order=idx,
                )
            )

    logger.info(
        "Applied blog post outline to request",
        profile_id=cgr.profile_id,
        request_uuid=str(cgr.uuid),
        post_id=post.id,
        section_count=len(created),
        replace_existing=replace_existing,
    )

    return created
