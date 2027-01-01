"""Optional stdio MCP adapter over the installed CollectiGen discovery console."""

import argparse
import json
import os
import sys
from pathlib import Path
from subprocess import DEVNULL
from typing import Annotated, Any

import anyio
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from suite_core.discovery.component_staging import guard


ActionID = Annotated[str, Field(max_length=80, pattern=r"^[a-z][a-z0-9]*(?:[.-][a-z0-9_]+){1,7}$")]
MAX_RESULT_BYTES = 1024 * 1024


def _action_config(value):
    if value is None:
        return None
    path = Path(value)
    if not path.is_absolute() or ".." in path.parts or not path.is_file():
        raise ValueError("Select an absolute agent action configuration file.")
    return path


def create_server(console, settings, code_root, *, trainer_software_root=None, action_config=None):
    """Bind paths from trusted harness configuration before exposing tools."""
    console, settings, code_root = map(Path, (console, settings, code_root))
    if any(not path.is_absolute() or ".." in path.parts for path in (console, settings, code_root)):
        raise ValueError("Configure absolute console, settings, and application code paths.")
    if console.name.casefold() != "collectigenassist.exe" or not console.is_file():
        raise ValueError("Select the installed CollectiGenAssist.exe beside Suite Manager.")
    if not code_root.is_dir():
        raise ValueError("Select the intended suite application code root.")
    command = (str(console), "--manager-settings", str(settings), "--code-root", str(code_root))
    if trainer_software_root is not None:
        trainer_software_root = Path(trainer_software_root)
        if not trainer_software_root.is_absolute() or ".." in trainer_software_root.parts:
            raise ValueError("Configure an absolute managed trainer software root.")
        command += ("--trainer-software-root", str(trainer_software_root))
    environment = {name: os.environ[name] for name in ("SystemRoot", "WINDIR", "TEMP", "TMP")
                   if name in os.environ}
    server = FastMCP("CollectiGen Discovery")
    read_only = ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                                idempotentHint=True, openWorldHint=False)

    async def read(*arguments):
        try:
            with anyio.fail_after(60):
                result = await anyio.run_process(
                    (*command, *arguments), env=environment, cwd=console.parent,
                    stdin=DEVNULL, check=False,
                )
            if result.returncode not in (0, 1) or len(result.stdout) > MAX_RESULT_BYTES:
                raise ValueError
            payload = json.loads(result.stdout)
            if (type(payload) is not dict or type(payload.get("schema_version")) is not int
                    or payload["schema_version"] != 1):
                raise ValueError
            return payload
        except (OSError, TimeoutError, ValueError, RecursionError):
            raise RuntimeError("CollectiGen discovery could not complete. Check the configured console and scope.") from None

    @server.tool(annotations=read_only)
    async def discover_collectigen() -> dict[str, Any]:
        """List components and versioned workflow guides in the configured installation."""
        return await read("discover")

    @server.tool(annotations=read_only)
    async def describe_collectigen_action(action_id: ActionID) -> dict[str, Any]:
        """Describe one stable workflow action and report its available readiness evidence."""
        return await read("describe-action", action_id)

    @server.tool(annotations=read_only)
    async def explain_training_collection() -> dict[str, Any]:
        """Explain collection preparation and what is needed to proceed to Train."""
        return await read("explain-training-collection")

    action_config = _action_config(action_config)
    if action_config is not None:
        cli = next((path for path in (Path(__file__).with_name("agent_cli.py"),
                                      code_root / "tools" / "agent_cli.py") if path.is_file()), None)
        if cli is None:
            raise ValueError("Agent action configuration requires the installed agent_cli.py.")
        guard(cli)
        mutating = ToolAnnotations(readOnlyHint=False, destructiveHint=True,
                                   idempotentHint=False, openWorldHint=True)
        observing = ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                                    idempotentHint=True, openWorldHint=True)
        config_root = action_config.parent

        async def action(command: str, **arguments) -> dict[str, Any]:
            values = [f"{name}={json.dumps(value)}" for name, value in arguments.items()]
            argv = (sys.executable, "-B", str(cli), "--config", str(action_config),
                    command, *values)
            try:
                with anyio.fail_after(180):
                    result = await anyio.run_process(
                        argv, env=environment, cwd=config_root,
                        stdin=DEVNULL, check=False,
                    )
                if result.returncode not in (0, 1) or len(result.stdout) > MAX_RESULT_BYTES:
                    raise ValueError
                payload = json.loads(result.stdout)
                if (type(payload) is not dict or type(payload.get("schema_version")) is not int
                        or payload["schema_version"] != 1):
                    raise ValueError
                return payload
            except (OSError, TimeoutError, ValueError, RecursionError):
                raise RuntimeError("CollectiGen action could not complete. Check the configured scope and approval.") from None

        @server.tool(annotations=observing)
        async def list_collectigen_offers(component_id: str | None = None) -> dict[str, Any]:
            """List headless component offers from the public release feed."""
            return await action("list-offers", **({"component_id": component_id} if component_id else {}))

        @server.tool(annotations=mutating)
        async def install_collectigen_component(component_id: ActionID, version: str,
                                                approve: bool, idle: bool) -> dict[str, Any]:
            """Acquire and stage an exact signed offer through stock Manager checks."""
            return await action("install", component_id=component_id, version=version,
                                approve=approve, idle=idle)

        @server.tool(annotations=mutating)
        async def start_collectigen_job(kind: str = "organizer.tagging", key: str = "") -> dict[str, Any]:
            """Start a registered module job under the real background job manager."""
            return await action("job-start", kind=kind, key=key)

        @server.tool(annotations=mutating)
        async def stop_collectigen_job(job_id: str) -> dict[str, Any]:
            """Request cancellation of one running job."""
            return await action("job-stop", job_id=job_id)

        @server.tool(annotations=observing)
        async def collectigen_job_status(job_id: str | None = None) -> dict[str, Any]:
            """Report one job or all active jobs."""
            return await action("job-status", **({"job_id": job_id} if job_id else {}))

        @server.tool(annotations=observing)
        async def collectigen_installed() -> dict[str, Any]:
            """Report verified installed component versions."""
            return await action("installed")

        @server.tool(annotations=observing)
        async def collectigen_updates() -> dict[str, Any]:
            """Compare verified installed versions with available offers."""
            return await action("updates")

        @server.tool(annotations=observing)
        async def collectigen_tag_caption_status(caption_root: str | None = None,
                                                 model_id: str | None = None) -> dict[str, Any]:
            """Report typed caption model readiness and license terms for a synthetic install."""
            values = {}
            if caption_root is not None:
                values["caption_root"] = caption_root
            if model_id is not None:
                values["model_id"] = model_id
            return await action("manager.tag-caption.status", **values)

        @server.tool(annotations=mutating)
        async def collectigen_tag_caption_prepare(caption_root: str | None = None,
                                                  model_id: str | None = None,
                                                  preview: bool = True,
                                                  license_confirmation: str | None = None
                                                  ) -> dict[str, Any]:
            """Preview or acquire a reviewed caption setup only with exact license confirmation."""
            values: dict[str, Any] = {"preview": preview}
            if caption_root is not None:
                values["caption_root"] = caption_root
            if model_id is not None:
                values["model_id"] = model_id
            if license_confirmation is not None:
                values["license_confirmation"] = license_confirmation
            return await action("manager.tag-caption.prepare", **values)

    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--console", required=True, type=Path)
    parser.add_argument("--manager-settings", required=True, type=Path)
    parser.add_argument("--code-root", required=True, type=Path)
    parser.add_argument("--trainer-software-root", type=Path,
                        help="Optionally verify the exact saved managed trainer software root.")
    parser.add_argument("--action-config", type=Path,
                        help="Optionally enable actionable tools with an explicit agent config file.")
    args = parser.parse_args()
    try:
        server = create_server(args.console, args.manager_settings, args.code_root,
                               trainer_software_root=args.trainer_software_root,
                               action_config=args.action_config)
    except ValueError as error:
        parser.error(str(error))
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
