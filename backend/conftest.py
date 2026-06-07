"""Conftest for backend tests.

Injects mock engine modules so that data.* imports don't fail
when the engine package is not on sys.path.
"""

import sys
import types
from unittest.mock import MagicMock

# Inject engine submodules as mocks before any test imports trigger data/__init__.py
_engine = types.ModuleType("engine")
_engine.__path__ = []  # make it a package
sys.modules.setdefault("engine", _engine)

for mod_name in [
    "engine.llm_client",
    "engine.prompt_manager",
    "engine.semantic_search",
    "engine.token_budget",
]:
    mock_mod = types.ModuleType(mod_name)
    sys.modules.setdefault(mod_name, mock_mod)

# Provide the specific names that data.random_ideas_manager imports
sys.modules["engine.llm_client"].LLMClient = MagicMock()
sys.modules["engine.llm_client"].LLMClientError = type("LLMClientError", (Exception,), {})
sys.modules["engine.prompt_manager"].PromptManager = MagicMock()
