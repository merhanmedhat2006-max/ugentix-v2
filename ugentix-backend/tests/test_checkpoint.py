"""Run checkpoints: what has to survive a provider switch, a crash or a stop, and what a resume must not repeat."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from ai_engine.checkpoint import VERSION, CheckpointStore, RunCheckpoint


class CheckpointDocumentTests(unittest.TestCase):
    def test_every_piece_of_state_the_spec_lists_is_carried(self):
        checkpoint = RunCheckpoint(run_id="sim_1", target_url="https://shop.example.com")
        checkpoint.plan = {"goals": ["find the checkout"], "agents": ["ExplorerAgent", "GoalOrientedAgent"],
                           "next_index": 1}
        checkpoint.complete_agent("agent_1", memory={"visited": ["/"], "steps": 4},
                                  persona={"beliefs": {"checkout": 0.4}}, notes=["ExplorerAgent finished"])
        checkpoint.say("assistant", "ExplorerAgent finished 4 steps")
        checkpoint.record_steps([{"agent_id": "agent_1", "action": "click", "url": "https://shop.example.com/"}])
        checkpoint.browser = {"url": "https://shop.example.com/cart", "storage_state": "/tmp/state.json"}
        checkpoint.behaviour_graph = {"nodes": [{"id": "home"}], "edges": []}
        checkpoint.knowledge_graph = {"facts": [{"kind": "checkout_present"}]}
        checkpoint.evidence = {"sources": [{"url": "https://shop.example.com/", "retrieved_at": "2026-12-11"}]}
        checkpoint.market = {"citations": [{"url": "https://example.org/report"}]}
        checkpoint.provider = {"primary": "gemini", "fallback": "groq", "active_provider": "groq", "degraded": True}

        rebuilt = RunCheckpoint.from_dict(json.loads(json.dumps(checkpoint.to_dict())))
        self.assertIsNotNone(rebuilt)
        self.assertEqual(rebuilt.completed_agents, ["agent_1"])
        self.assertEqual(rebuilt.agent_memory["agent_1"]["steps"], 4)
        self.assertEqual(rebuilt.persona_state["agent_1"]["beliefs"]["checkout"], 0.4)
        self.assertEqual(rebuilt.browser["url"], "https://shop.example.com/cart")
        self.assertEqual(rebuilt.behaviour_graph["nodes"][0]["id"], "home")
        self.assertEqual(rebuilt.knowledge_graph["facts"][0]["kind"], "checkout_present")
        self.assertEqual(rebuilt.evidence["sources"][0]["url"], "https://shop.example.com/")
        self.assertEqual(rebuilt.market["citations"][0]["url"], "https://example.org/report")
        self.assertEqual(rebuilt.provider["active_provider"], "groq")
        summary = rebuilt.summary()
        self.assertTrue(summary["has_browser_state"])
        self.assertEqual(summary["steps_recorded"], 1)
        self.assertEqual(summary["provider"]["active_provider"], "groq")

    def test_a_completed_agent_is_never_run_twice(self):
        checkpoint = RunCheckpoint(run_id="sim_2", target_url="https://shop.example.com")
        checkpoint.complete_agent("agent_1")
        self.assertEqual(checkpoint.next_agents(["agent_1", "agent_2", "agent_3"]), ["agent_2", "agent_3"])

    def test_a_checkpoint_for_another_target_is_not_resumed(self):
        checkpoint = RunCheckpoint(run_id="sim_3", target_url="https://shop.example.com")
        self.assertTrue(checkpoint.usable_for("https://shop.example.com"))
        self.assertFalse(checkpoint.usable_for("https://other.example.com"))

    def test_a_newer_checkpoint_version_is_ignored_rather_than_guessed_at(self):
        data = RunCheckpoint(run_id="sim_4", target_url="https://shop.example.com").to_dict()
        data["version"] = VERSION + 1
        self.assertIsNone(RunCheckpoint.from_dict(data))

    def test_a_checkpoint_without_its_identity_is_not_usable(self):
        self.assertIsNone(RunCheckpoint.from_dict({"target_url": "https://shop.example.com"}))
        self.assertIsNone(RunCheckpoint.from_dict({"run_id": "sim_5"}))

    def test_the_conversation_kept_for_a_switch_is_bounded(self):
        checkpoint = RunCheckpoint(run_id="sim_6", target_url="https://shop.example.com")
        for index in range(120):
            checkpoint.say("assistant", f"step {index}")
        self.assertEqual(len(checkpoint.conversation), 40)
        self.assertEqual(checkpoint.conversation[-1]["text"], "step 119")

    def test_steps_are_bounded_too(self):
        checkpoint = RunCheckpoint(run_id="sim_7", target_url="https://shop.example.com")
        checkpoint.record_steps([{"n": index} for index in range(500)], limit=200)
        self.assertEqual(len(checkpoint.steps), 200)
        self.assertEqual(checkpoint.steps[-1]["n"], 499)


class CheckpointStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp(prefix="ugentix-ckpt-")
        self.store = CheckpointStore(self.directory)

    def test_save_load_delete_roundtrip(self):
        checkpoint = RunCheckpoint(run_id="sim_8", target_url="https://shop.example.com")
        checkpoint.complete_agent("agent_1")
        path = self.store.save(checkpoint)
        self.assertTrue(Path(path).is_file())
        loaded = self.store.load("sim_8")
        self.assertEqual(loaded.completed_agents, ["agent_1"])
        self.assertEqual(self.store.list_ids(), ["sim_8"])
        self.assertTrue(self.store.delete("sim_8"))
        self.assertIsNone(self.store.load("sim_8"))
        self.assertEqual(self.store.list_ids(), [])

    def test_the_write_is_atomic_so_a_crash_cannot_leave_half_a_file(self):
        checkpoint = RunCheckpoint(run_id="sim_9", target_url="https://shop.example.com")
        self.store.save(checkpoint)
        checkpoint.complete_agent("agent_1")
        self.store.save(checkpoint)
        leftovers = [p for p in os.listdir(self.directory) if p.startswith(".ckpt-")]
        self.assertEqual(leftovers, [])
        self.assertEqual(self.store.load("sim_9").completed_agents, ["agent_1"])

    def test_an_unreadable_file_starts_a_fresh_run_instead_of_raising(self):
        self.store.save(RunCheckpoint(run_id="sim_10", target_url="https://shop.example.com"))
        self.store.path_for("sim_10").write_text("{not json", encoding="utf-8")
        self.assertIsNone(self.store.load("sim_10"))

    def test_the_run_id_cannot_escape_the_directory(self):
        path = self.store.path_for("../../etc/passwd")
        self.assertEqual(path.parent, Path(self.directory))

    def test_the_storage_state_path_sits_next_to_the_checkpoint(self):
        self.assertEqual(self.store.storage_state_path("sim_11").parent, Path(self.directory))
        self.assertTrue(self.store.storage_state_path("sim_11").name.startswith("sim_11"))

    def test_the_directory_comes_from_the_environment_when_not_given(self):
        target = tempfile.mkdtemp(prefix="ugentix-ckpt-env-")
        previous = os.environ.get("UGENTIX_CHECKPOINT_DIR")
        os.environ["UGENTIX_CHECKPOINT_DIR"] = target
        try:
            self.assertEqual(CheckpointStore().directory, Path(target))
        finally:
            if previous is None:
                os.environ.pop("UGENTIX_CHECKPOINT_DIR", None)
            else:
                os.environ["UGENTIX_CHECKPOINT_DIR"] = previous


if __name__ == "__main__":
    unittest.main()
