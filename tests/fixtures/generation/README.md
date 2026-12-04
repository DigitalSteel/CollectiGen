# Sanitized generation-adapter contracts

These metadata-only fixtures contain fabricated prompts, resource names, hashes, IDs, and durable `asset://` references. They contain no images, machine-local paths, account identifiers, or private prompts. Their source bytes/text are test inputs: adapters must retain each loaded value unchanged in `GenerationRecord.raw` while producing a separate parsed view.

The set covers Forge/A1111 infotext, SD.Next infotext, SwarmUI `sui_image_params`, ComfyUI API prompt JSON, and ComfyUI saved-workflow JSON. Unknown extension nodes and settings are intentional forward-compatibility checks.
