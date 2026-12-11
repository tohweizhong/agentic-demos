# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Cymbal Bank Regulatory Explorer compliance agent package."""

from __future__ import annotations

from importlib import import_module
from typing import Any

__all__ = ["agent", "root_agent"]


def __getattr__(name: str) -> Any:
    """Lazily expose agent module and root_agent without eager ADK import."""
    if name == "agent":
        return import_module("compliance.agent")
    if name == "root_agent":
        return import_module("compliance.agent").root_agent
    raise AttributeError(f"module 'compliance' has no attribute {name!r}")
