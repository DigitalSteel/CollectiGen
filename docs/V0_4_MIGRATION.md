# Archived v0.4 Knowledge Migration

This document records the historical v0.4 transition; it is not a current setup guide or a competing product plan. Current migration ownership and retirement criteria are tracked by `MIG-01` and `PKG-02` in [ROADMAP.md](ROADMAP.md).

The transition established the rule that permanent System Knowledge contains reviewed facts while newly observed vocabulary remains review evidence until a user keeps, normalizes, or excludes it. Current locations are under `data/user/`, and current releases synchronize reviewed shipped defaults without replacing local corrections.

The former `migrate_v040.py` and `migrate_v050.py` source-format references have been removed. Their necessary behavior is represented by sanitized fixtures and the single sequential, backed-up startup migration path defined in [Application update and migration](UPDATE_AND_MIGRATION.md). It detects an already consolidated profile, preserves meaningful local fields, verifies read-back, recovers an interrupted transaction, and rolls every target back on failure; users must not run an external maintenance script.
