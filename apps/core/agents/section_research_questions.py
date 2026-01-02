from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, Field
from pydantic_ai import Agent, RunContext

from apps.core.agents.base import build_model
from mocoge.utils import get_mocoge_logger

logger = get_mocoge_logger(__name__)


class ResearchQuestion(BaseModel):
    question: str = Field(min_length=8, max_length=250)


class SectionResearchQuestions(BaseModel):
    questions: list[ResearchQuestion] = Field(min_length=3, max_length=3)


class SectionContext(BaseModel):
    blog_post_idea: str
    goal_description: str
    keywords_to_use_in_generation: list[str]
    additional_context: dict
    section_title: str
    section_order: int
    all_section_titles: list[str]


@dataclass(frozen=True, slots=True)
class SectionResearchQuestionsDeps:
    ctx: SectionContext


SYSTEM_PROMPT = """You generate research questions for writing a blog post section.

Goal: for the given section, propose exactly 3 distinct questions that will guide research and help find high-quality sources and links.

Rules:
- Return exactly 3 questions.
- Each question should be specific and directly relevant to the section.
- Prefer questions that naturally lead to credible sources (official docs, research, reputable publications).
- Avoid fluff, avoid repeating the same intent across questions.
- Do not include private data or sensitive info.
"""


def _build_agent(
    model_provider: str = "openai",
    model_label: str = "balanced",
):
    model = build_model(provider=model_provider, label=model_label)

    agent = Agent(
        model=model,
        deps_type=SectionResearchQuestionsDeps,
        output_type=SectionResearchQuestions,
        system_prompt=SYSTEM_PROMPT,
    )

    @agent.system_prompt
    def _ctx_prompt(ctx: RunContext[SectionResearchQuestionsDeps]) -> str:
        c = ctx.deps.ctx
        keywords = ", ".join(c.keywords_to_use_in_generation) if c.keywords_to_use_in_generation else "None"
        goal = c.goal_description.strip() or "None"

        other_titles = [t for t in c.all_section_titles if t.strip() and t.strip() != c.section_title.strip()]
        other_titles_str = "\n".join(f"- {t}" for t in other_titles) if other_titles else "None"

        additional_context_str = c.additional_context or {}

        return (
            "Blog post context:\n"
            f"- Blog post idea: {c.blog_post_idea}\n"
            f"- Goal: {goal}\n"
            f"- Keywords: {keywords}\n"
            f"- Additional context: {additional_context_str}\n\n"
            "Section:\n"
            f"- Title: {c.section_title}\n"
            f"- Order: {c.section_order}\n\n"
            "Other section titles (avoid duplicating their intent):\n"
            f"{other_titles_str}\n"
        )

    return agent


def generate_research_questions_for_section(
    *,
    blog_post_idea: str,
    goal_description: str,
    keywords_to_use_in_generation: list[str],
    additional_context: dict,
    section_title: str,
    section_order: int,
    all_section_titles: list[str],
) -> list[str]:
    agent = _build_agent()
    deps = SectionResearchQuestionsDeps(
        ctx=SectionContext(
            blog_post_idea=blog_post_idea,
            goal_description=goal_description or "",
            keywords_to_use_in_generation=list(keywords_to_use_in_generation or []),
            additional_context=additional_context or {},
            section_title=section_title,
            section_order=int(section_order),
            all_section_titles=list(all_section_titles or []),
        )
    )

    result = agent.run_sync(
        "Generate exactly 3 research questions for this section.",
        deps=deps,
    )
    out: SectionResearchQuestions = result.output
    questions = [q.question.strip() for q in out.questions if q.question and q.question.strip()]

    logger.info(
        "Generated section research questions",
        section_title=section_title,
        section_order=section_order,
        question_count=len(questions),
    )

    return questions
