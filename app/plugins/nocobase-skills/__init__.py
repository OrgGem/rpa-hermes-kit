"""The organization's NocoBase Skill Registry (``plugin-skill-registry``) as a source on the Skills page.

``registry`` speaks its public read API, ``package`` checks an artifact and turns it into a Hermes skill,
``installer`` reviews and applies changes under ``<HERMES_HOME>/skills/nocobase/``, ``provider`` maps all of
it to the skill catalog contract. ``skill_runner`` is copied into skills that carry a program.
"""

from __future__ import annotations

from .provider import NocoBaseSkills


def register(ctx) -> None:
    ctx.register_skill_catalog(NocoBaseSkills())
