"""Tests for prompt builder rules."""
from cube.prompts.builder import build_prompts


def test_agentic_prompt_requires_identical_verified_sql() -> None:
    for mode, semantic_md in [("raw", None), ("semantic", "# Semantic layer")]:
        system_prompt, _ = build_prompts(
            dialect="PostgreSQL",
            mode=mode,
            schema_text="CREATE TABLE t (id INT);",
            question_text="Count rows.",
            semantic_md=semantic_md,
            agentic=True,
        )
        assert "identical to the last SQL query that succeeded in `run_sql`" in system_prompt
        assert "without re-running `run_sql` to verify it" in system_prompt


def test_single_shot_prompt_omits_agentic_rules() -> None:
    system_prompt, _ = build_prompts(
        dialect="PostgreSQL",
        mode="raw",
        schema_text="CREATE TABLE t (id INT);",
        question_text="Count rows.",
        agentic=False,
    )
    assert "run_sql" not in system_prompt
