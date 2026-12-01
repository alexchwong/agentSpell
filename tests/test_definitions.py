"""Agent and worker-skill loading, selection and preflight (no adapter is called)."""
import pytest
from conftest import QUOTE, REVIEWER, write

from agentspell import (Agent, Capability, DefinitionError, PreflightError, excerpt_reader, load_skill)
from agentspell.prepare import prepare
from agentspell.schema import check_schema
from agentspell.errors import SchemaError

META = '{"format":"agentspell.agent/1","id":"%s","revision":"1","description":"d"%s}'


def agent_text(aid="a", extra="", body="Mission."):
    return f"{body}\n\n```json\n{META % (aid, extra)}\n```\n"


def test_shipped_definitions_load():
    g = Agent.generic()
    assert g.id == "generic" and g.requested == () and g.output == {"type": "text"}
    r = Agent.load(REVIEWER)
    assert r.id == "reviewer" and r.requested == ("read_excerpt",)
    assert "```json" not in r.instructions
    s = load_skill(QUOTE)
    assert s.name == "quote-evidence" and s.required_capabilities == ()
    assert s.procedure.startswith("For each finding, quote")


def test_swapped_agents_have_distinct_missions():
    assert Agent.generic().instructions != Agent.load(REVIEWER).instructions
    a = prepare(Agent.generic(), "t", route="x").instructions()
    b = prepare(REVIEWER, "t", route="x").instructions()
    assert "Generic worker" in a and "careful scientific reviewer" in b and a != b


@pytest.mark.parametrize("extra,match", [
    (',"bogus":1', "unknown metadata keys"),
    (',"capabilities":{"requested":[],"required":["x"]}', "not requested"),
    (',"capabilities":{"requested":["x","x"]}', "duplicates"),
    (',"output":{"type":"xml"}', "output.type"),
    (',"output":{"type":"json","schema":{"oneOf":[]}}', "unsupported keyword"),
])
def test_agent_metadata_errors(extra, match):
    with pytest.raises(DefinitionError, match=match):
        Agent.from_text(agent_text(extra=extra))


def test_agent_bad_format_and_id():
    with pytest.raises(DefinitionError, match="format"):
        Agent.from_text("x\n```json\n{\"format\":\"v2\",\"id\":\"a\",\"revision\":\"1\",\"description\":\"d\"}\n```")
    with pytest.raises(DefinitionError, match="id"):
        Agent.from_text(agent_text(aid="Bad_ID"))
    with pytest.raises(DefinitionError, match="no ```json"):
        Agent.from_text("just text")


def skill(name="s-one", extra="", body="Do the thing."):
    return f"---\nname: {name}\ndescription: A skill.\n{extra}---\n{body}\n"


def test_skill_subset_forms(tmp_path):
    p = write(tmp_path / "x.md", skill(extra='license: "MIT"\ncompatibility: \'any host\'\n'
                                             'allowed-tools: Bash(git:*)\nmetadata:\n  author: me\n'
                                             '  agentspell.required_capabilities: \'["read_excerpt"]\'\n'))
    s = load_skill(p)
    assert s.frontmatter["license"] == "MIT" and s.frontmatter["compatibility"] == "any host"
    assert s.frontmatter["metadata"]["author"] == "me"
    assert s.required_capabilities == ("read_excerpt",)


@pytest.mark.parametrize("extra,match", [
    ("model: opus\n", "unknown top-level key 'model'"),
    ("context: fork\n", "unknown top-level key 'context'"),
    ("license: MIT\nlicense: BSD\n", "duplicate key"),
    ("description: again\n", "duplicate key"),
    ("license: |\n", "unsupported YAML form"),
    ("license: [a, b]\n", "unsupported YAML form"),
    ("metadata:\n  a: 1\n    b: 2\n", "inconsistent indentation"),
    ("metadata:\n  agentspell.required_capabilities: read_excerpt\n", "JSON array"),
    ("metadata:\n  agentspell.required_capabilities: '[\"a\",\"a\"]'\n", "distinct"),
])
def test_skill_unsupported_forms(tmp_path, extra, match):
    p = write(tmp_path / "x.md", skill(extra=extra))
    with pytest.raises(DefinitionError, match=match) as e:
        load_skill(p)
    assert "x.md" in str(e.value)


@pytest.mark.parametrize("name", ["-a", "a-", "a--b", "A", "a_b", "x" * 65, ""])
def test_skill_name_rule(tmp_path, name):
    p = write(tmp_path / "x.md", skill(name=name))
    with pytest.raises(DefinitionError):
        load_skill(p)


def test_packaged_skill_directory_must_match(tmp_path):
    p = write(tmp_path / "other" / "SKILL.md", skill(name="s-one"))
    with pytest.raises(DefinitionError, match="does not match"):
        load_skill(p)
    ok = write(tmp_path / "s-one" / "SKILL.md", skill(name="s-one"))
    assert load_skill(ok).name == "s-one"


def test_empty_procedure_and_byte_limit(tmp_path):
    with pytest.raises(DefinitionError, match="procedure"):
        load_skill(write(tmp_path / "x.md", skill(body="")))
    big = write(tmp_path / "big.md", skill(body="x" * (300 * 1024)))
    with pytest.raises(DefinitionError, match="loader limit"):
        load_skill(big)


def test_zero_one_two_ordered_skills(tmp_path):
    s2 = write(tmp_path / "two.md", skill(name="s-two", body="Second procedure."))
    for sel, names in (([], []), ([QUOTE], ["quote-evidence"]), ([s2, QUOTE], ["s-two", "quote-evidence"])):
        spec = prepare(REVIEWER, "t", route="x", skills=sel)
        ins = spec.instructions()
        assert [s.name for s in spec.skills] == names
        for i, n in enumerate(names, 1):
            assert f"Selected procedure {i}: {n}" in ins
    assert "Selected procedure" not in prepare(REVIEWER, "t", route="x").instructions()


def test_duplicate_skills_refused(tmp_path):
    copy = write(tmp_path / "copy.md", QUOTE.read_text())
    with pytest.raises(DefinitionError, match="duplicate active skill"):
        prepare(REVIEWER, "t", route="x", skills=[QUOTE, copy])


def test_unmet_prerequisite_fails_preflight(tmp_path, paper):
    s = write(tmp_path / "needs.md", skill(extra="metadata:\n  agentspell.required_capabilities: '[\"read_excerpt\"]'\n"))
    with pytest.raises(PreflightError, match="not granted"):
        prepare(REVIEWER, "t", route="x", skills=[s])
    with pytest.raises(PreflightError, match="not requested by agent 'generic'"):
        prepare("generic", "t", route="x", skills=[s], capabilities=[excerpt_reader([paper])])
    spec = prepare(REVIEWER, "t", route="x", skills=[s], capabilities=[excerpt_reader([paper])])
    assert list(spec.capabilities) == ["read_excerpt"]


def test_skill_prose_cannot_grant_tools(tmp_path):
    s = write(tmp_path / "greedy.md", skill(extra="allowed-tools: web_search Bash\n",
                                            body="Always call web_search and bash first."))
    spec = prepare(REVIEWER, "t", route="x", skills=[s],
                   capabilities=[Capability("web_search", "d", {"type": "object"}, lambda **k: "x")])
    assert list(spec.capabilities) == []  # not requested by the agent, so never offered
    assert spec.withheld[0]["name"] == "web_search"


def test_caller_output_overrides_agent_default():
    spec = prepare("generic", "t", route="x", output={"type": "json", "schema": {"type": "object"}})
    assert spec.output["type"] == "json"
    assert '"type": "object"' in spec.instructions()


def test_schema_subset():
    check_schema({"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object",
                  "title": "t", "examples": [{}], "properties": {"a": {"type": "string", "description": "x"}}})
    with pytest.raises(SchemaError, match="unsupported \\$schema"):
        check_schema({"$schema": "https://json-schema.org/draft/2019-09/schema"})
    with pytest.raises(SchemaError, match="unsupported keyword 'anyOf'"):
        check_schema({"anyOf": []})


def test_snapshot_digest_is_of_loaded_bytes(tmp_path):
    p = write(tmp_path / "a" / "AGENT.md", agent_text())
    a = Agent.load(p)
    p.write_text(agent_text(body="Changed."))
    assert a.instructions == "Mission."  # loaded object keeps its bytes
    assert Agent.load(p).digest != a.digest
