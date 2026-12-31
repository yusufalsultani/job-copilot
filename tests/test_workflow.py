import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / "n8n" / "job-copilot-workflow.json"


def load_workflow():
    return json.loads(WORKFLOW.read_text(encoding="utf-8"))


def test_workflow_has_no_credentials_webhooks_or_instance_ids():
    data = load_workflow()
    assert "versionId" not in data
    assert "id" not in data
    assert "instanceId" not in data.get("meta", {})
    for node in data["nodes"]:
        assert "credentials" not in node, node["name"]
        assert "webhookId" not in node, node["name"]


def test_chat_check_fails_closed():
    nodes = {node["name"]: node for node in load_workflow()["nodes"]}
    code = nodes["Parse Message"]["parameters"]["jsCode"]
    assert "ALLOWED_CHAT_ID = ''" in code
    assert "if (!ALLOWED_CHAT_ID)" in code
    assert "ALLOWED_CHAT_ID &&" not in code


def test_workflow_has_expected_nodes_and_connections():
    data = load_workflow()
    names = {node["name"] for node in data["nodes"]}
    for expected in (
        "Telegram Trigger",
        "Parse Message",
        "Jina Reader",
        "Get Profile",
        "Build Groq Request",
        "Groq",
        "Generate Resume",
        "Approve Application?",
        "Start Autofill",
    ):
        assert expected in names
    for source in data["connections"]:
        assert source in names
