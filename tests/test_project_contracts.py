import csv
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]


def read_requirements(path: Path) -> set[str]:
    packages: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        package = line.split("==", 1)[0].split(">=", 1)[0].split("[", 1)[0]
        packages.add(package.lower())
    return packages


class ProjectContractsTest(unittest.TestCase):
    def test_agentcore_requirements_stay_lightweight(self):
        packages = read_requirements(ROOT / "agentcore" / "requirements.txt")

        heavy_packages = {
            "faiss-cpu",
            "sentence-transformers",
            "torch",
            "transformers",
            "scikit-learn",
            "scipy",
        }

        self.assertTrue({"bedrock-agentcore", "httpx", "langchain-groq"} <= packages)
        self.assertTrue(heavy_packages.isdisjoint(packages))

    def test_hf_space_owns_retrieval_dependencies(self):
        packages = read_requirements(ROOT / "hf_space" / "requirements.txt")

        self.assertIn("faiss-cpu", packages)
        self.assertIn("sentence-transformers", packages)
        self.assertIn("fastapi", packages)

    def test_faq_csv_has_expected_schema_and_rows(self):
        csv_path = ROOT / "hf_space" / "data" / "lauki_qna.csv"

        with csv_path.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        self.assertEqual(reader.fieldnames, ["question", "answer"])
        self.assertGreater(len(rows), 0)
        self.assertTrue(all(row["question"].strip() for row in rows))
        self.assertTrue(all(row["answer"].strip() for row in rows))

    def test_agent_retrieval_tool_calls_search_endpoint(self):
        from agentcore import faq_agent

        os.environ["RETRIEVAL_SERVICE_URL"] = "https://retrieval.example"
        os.environ["RETRIEVAL_TIMEOUT_SECONDS"] = "3"

        response = Mock()
        response.raise_for_status = Mock()
        response.json.return_value = {"context": "FAQ answer context"}

        with patch.object(faq_agent.httpx, "post", return_value=response) as post:
            data = faq_agent._call_retrieval_service("roaming", 3)

        post.assert_called_once_with(
            "https://retrieval.example/search",
            json={"query": "roaming", "k": 3},
            timeout=3.0,
        )
        response.raise_for_status.assert_called_once_with()
        self.assertEqual(data, {"context": "FAQ answer context"})

    def test_required_env_rejects_blank_values(self):
        from agentcore import faq_agent

        with patch.dict(os.environ, {"GROQ_API_KEY": " "}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "GROQ_API_KEY"):
                faq_agent._required_env("GROQ_API_KEY")

    def test_memory_components_are_optional_without_memory_id(self):
        from agentcore.memory import build_memory_components

        with patch.dict(os.environ, {}, clear=True):
            memory = build_memory_components()

        self.assertIsNone(memory.checkpointer)
        self.assertIsNone(memory.store)
        self.assertIsNone(memory.memory_id)
        self.assertFalse(memory.enabled)

    def test_memory_components_can_be_required(self):
        from agentcore.memory import build_memory_components

        with patch.dict(os.environ, {"AGENTCORE_MEMORY_REQUIRED": "1"}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "AGENTCORE_MEMORY_ID"):
                build_memory_components()

    def test_memory_components_use_configured_memory_id(self):
        from agentcore.memory import build_memory_components

        module = types.ModuleType("langgraph_checkpoint_aws")

        class FakeSaver:
            def __init__(self, memory_id):
                self.memory_id = memory_id

        class FakeStore:
            def __init__(self, memory_id):
                self.memory_id = memory_id

        module.AgentCoreMemorySaver = FakeSaver
        module.AgentCoreMemoryStore = FakeStore

        with (
            patch.dict(os.environ, {"AGENTCORE_MEMORY_ID": "memory-123"}, clear=True),
            patch.dict(sys.modules, {"langgraph_checkpoint_aws": module}),
        ):
            memory = build_memory_components()

        self.assertEqual(memory.checkpointer.memory_id, "memory-123")
        self.assertEqual(memory.store.memory_id, "memory-123")
        self.assertEqual(memory.memory_id, "memory-123")
        self.assertTrue(memory.enabled)

    def test_invocation_config_maps_actor_and_thread_ids(self):
        from agentcore.memory import invocation_config_from_payload

        config = invocation_config_from_payload({
            "actor_id": "customer-7",
            "thread_id": "thread-9",
        })

        self.assertEqual(config["configurable"]["actor_id"], "customer-7")
        self.assertEqual(config["configurable"]["thread_id"], "thread-9")

    def test_invocation_config_uses_session_id_as_thread_fallback(self):
        from agentcore.memory import invocation_config_from_payload

        config = invocation_config_from_payload({"session_id": "session-4"})

        self.assertEqual(config["configurable"]["actor_id"], "default-user")
        self.assertEqual(config["configurable"]["thread_id"], "session-4")


if __name__ == "__main__":
    unittest.main()
