"""ASSIST-06 agent surface: curate a named training collection from a goal.

Source-synthetic prototype. An agent restates the inclusion, exclusion and
optional diversity/balance criteria of a natural-language goal, pages bounded
candidate IDs from an authorized library using tags, descriptions, provenance
and permitted metadata, explains each inclusion or uncertain match, and
previews the membership diff for a new or named collection. The exact reviewed
selection is written only on explicit approval through the ASSIST-05
approval-gated Organizer store, with a fresh source-version and
collection-version recheck before the commit.

Missing evidence is never treated as a negative match, pixels are never
inspected unless the operator explicitly permits it, and unrelated and
manually retained members are preserved on every apply.
"""
