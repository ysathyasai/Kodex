import os
from pathlib import Path
import runpy
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

LEGACY_PATH = Path(__file__).resolve().parents[1] / "test_agent.py"
FLAG = "KODEX_RUN_DISPOSABLE_INTEGRATION_TESTS"


class Skipped(RuntimeError):
    pass


class IntegrationGuardTests(unittest.TestCase):
    def run_collection(self, opt_in=None, overrides=None):
        pytest = ModuleType("pytest")

        def skip(reason, *, allow_module_level):
            self.assertTrue(allow_module_level)
            raise Skipped(reason)

        pytest.skip = skip
        pytest.fixture = lambda fn=None, **_: fn or (lambda callback: callback)
        # None means imports raise if the collection tries them.
        modules = {"pytest": pytest, "app": None, "config": None, "memory_client": None}
        modules.update(overrides or {})
        env = {} if opt_in is None else {FLAG: opt_in}
        with patch.dict(os.environ, env, clear=True), patch.dict(sys.modules, modules):
            return runpy.run_path(str(LEGACY_PATH))

    def test_legacy_collection_skips_before_importing_configured_clients(self):
        for opt_in in (None, "0", "true"):
            with self.subTest(opt_in=opt_in), self.assertRaisesRegex(Skipped, "disposable"):
                self.run_collection(opt_in)

    def test_opted_in_fixture_clears_only_generated_test_banks(self):
        calls = []
        app = SimpleNamespace(app=object())
        memory = SimpleNamespace(memory_client=SimpleNamespace(clear_bank=calls.append))
        config = SimpleNamespace(config=SimpleNamespace(HINDSIGHT_BANK_ID="existing-workspace"))
        module = self.run_collection("1", {"app": app, "config": config, "memory_client": memory})
        banks = []
        for _ in range(2):
            changes = []
            monkeypatch = SimpleNamespace(setattr=lambda obj, attr, value: changes.append((obj, attr, value)))
            run = module["clean_memory"](monkeypatch)
            bank = next(run)
            self.assertRegex(bank, r"^kodex-test-[a-f0-9]{32}$")
            self.assertEqual(changes, [(config.config, "HINDSIGHT_BANK_ID", bank)])
            with self.assertRaises(StopIteration):
                next(run)
            banks.append(bank)
        self.assertNotEqual(*banks)
        self.assertEqual(calls, banks)
