"""Resolve the circuit package and tools image, then exec inside Docker.

Plugin installs update the assets under plugins/circuit but do not reinstall
the `circuit` Python package, and the host interpreter is not guaranteed to
carry the package dependencies or KiCad tooling. The launcher therefore runs
every circuit module inside the pinned circuit-tools image — which bundles
KiCad nightly, Konnect, and the baked `circuit` package — mounting the
resolved source tree, the workspace, and the KiCad API socket so paths stay
identical inside the container.

Source resolution order (first directory containing circuit/__init__.py wins):
  1. $CIRCUIT_SRC
  2. newest ~/.openhands/cache/extensions/electrical-circuit-agent-*/src
  3. /opt/circuit/src (circuit-tools image)
  4. <repo>/src when running from a repository checkout
  5. none found -> the image's own baked package is used

The OpenHands cache candidates are searched under both $HOME and the
account's real home directory: callers sometimes override HOME for the
tools container (the image runs as the host uid and its baked-in home is
not writable), and a redirected HOME must not blind the cache lookup.

Image resolution order (first hit wins):
  1. $CIRCUIT_TOOLS_IMAGE (full ref, e.g. ghcr.io/.../circuit-tools@sha256:...)
  2. <plugin>/tools-image.json or <plugin>/skills/*/tools-image.json or
     repo-cache docker/image-digests.json
     (circuit_tools entry: image + digest, falling back to image + tag)
  3. none resolvable, or the pinned ref cannot be pulled -> error
     (docker-only: the launcher never falls back to a local build)

Usage: mcp_server | doctor | connectivity | author | intake | sch-lint |
prewarm | <module args...>. `author`, `intake`, and `sch-lint` exec the
unified `python3 -m circuit` dispatcher; any other first argument is execed
as `python3 -m circuit.<arg>` inside the container. When `--warn` is present
(SessionStart doctor mode), a failed image resolution prints a warning and
exits 0.
Launcher-side verification uses CIRCUIT_VERIFY_ATTESTATION=auto|require|off.
It verifies lock provenance before pulls and on every prewarm; normal use
does not re-verify an image that is already present locally.

"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import pwd
import re
import shutil
import stat
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from typing import TYPE_CHECKING, Any, NotRequired, TypedDict, cast

if TYPE_CHECKING:
    from plugins.circuit.scripts import circuit_release_image, workspace_broker
    from plugins.circuit.scripts.mcp_session import MCPSession
else:
    scripts_dir = str(Path(__file__).resolve().parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import circuit_release_image
    import workspace_broker
    from mcp_session import MCPSession

_MODULES = {
    "mcp_server": "circuit.mcp_server",
    "doctor": "circuit.doctor",
    "connectivity": "circuit.connectivity",
}

# Subcommands handled by the unified `python -m circuit` dispatcher rather
# than a same-named module (they contain a dash or have no module entry point).
_CLI_SUBCOMMANDS = {
    "author",
    "fit-sheet",
    "intake",
    "record",
    "review-record",
    "sch-lint",
    "ux",
}

_CONTAINER_SRC = "/plugin-src"
_ENV_PREFIXES = ("OPENHANDS_", "CIRCUIT_")
_ENV_KEYS = ("TMPDIR", "KICAD_API_SOCKET", "CIRCUIT_KONNECT")
_API_SOCKET_PATH = "/tmp/circuit-kicad.sock"
_BROKER_SOCKET_DIR = "/tmp/circuit-kicad"
_API_LIFECYCLE_TOOLS = {
    "circuit_api_server_start",
    "circuit_api_server_status",
    "circuit_api_server_stop",
}
_API_WORKER = """
import asyncio
import fcntl
import os
from pathlib import Path
from circuit import apiserver, mcp_server

# Older locked tools images use this constant instead of KICAD_API_SOCKET.
apiserver.API_SOCKET_PATH = Path(os.environ["KICAD_API_SOCKET"].removeprefix("ipc://"))
lock_path = apiserver.API_SOCKET_PATH.with_name("lifecycle.lock")
start_server = apiserver.start
stop_server = apiserver.stop
with lock_path.open("a") as lock:
    owned = False

    def start(*args, **kwargs):
        global owned
        if owned:
            return start_server(*args, **kwargs)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise apiserver.ApiServerError(
                "KiCad lifecycle is owned by another Circuit session"
            ) from exc
        try:
            result = start_server(*args, **kwargs)
        except BaseException:
            fcntl.flock(lock, fcntl.LOCK_UN)
            raise
        owned = True
        return result

    def stop(*args, **kwargs):
        global owned
        if not owned:
            return False
        result = stop_server(*args, **kwargs)
        owned = False
        fcntl.flock(lock, fcntl.LOCK_UN)
        return result

    apiserver.start = start
    apiserver.stop = stop
    try:
        asyncio.run(mcp_server._run())
    finally:
        if owned:
            stop()
"""
_INSPECT_TIMEOUT_S = 30
_DOCKER_INFO_TIMEOUT_S = 10
_PULL_TIMEOUT_S = 900
_ATTEST_TIMEOUT_S = 120
_GH_AUTH_TIMEOUT_S = 15
_VERIFY_ENV = "CIRCUIT_VERIFY_ATTESTATION"
_REPOSITORY = "VibeBB/electrical-circuit-agent"
_PUBLISH_FILE = ".github/workflows/publish-circuit-images.yml"


class ImagePin(TypedDict):
    ref: str
    image: str | None
    digest: str | None
    attestation: str | None
    release_verified: NotRequired[bool]


_MODULE_NAME = re.compile(r"^[a-z_]+$")

# The container runs as the host uid, whose passwd entry and home do not
# exist inside the image: a forwarded HOME/XDG leaves fontconfig, KiCad and
# friends without writable directories. Point the transient state at /tmp.
_CONTAINER_ENV = {
    "HOME": "/tmp",
    "TMPDIR": "/tmp",
    "XDG_CACHE_HOME": "/tmp/.cache",
    "XDG_CONFIG_HOME": "/tmp/.config",
    "XDG_DATA_HOME": "/tmp/.local/share",
}


def _homes() -> list[Path]:
    """$HOME first, then the account's real home (HOME may be overridden)."""
    homes = [Path.home()]
    try:
        real = Path(pwd.getpwuid(os.getuid()).pw_dir)
    except (KeyError, OSError):
        return homes
    if real != homes[0]:
        homes.append(real)
    return homes


def _candidates(plugin_root: Path, *, prefer_checkout: bool = False) -> list[Path]:
    candidates: list[Path] = []
    env_src = os.environ.get("CIRCUIT_SRC")
    if env_src:
        candidates.append(Path(env_src))
    if prefer_checkout:
        candidates.append(plugin_root.parents[1] / "src")
    for home in _homes():
        cache = home / ".openhands" / "cache" / "extensions"
        try:
            if cache.is_dir():
                candidates.extend(
                    sorted(
                        cache.glob("electrical-circuit-agent-*/src"),
                        key=lambda path: path.stat().st_mtime,
                        reverse=True,
                    )
                )
        except OSError:
            pass
    candidates.append(Path("/opt/circuit/src"))
    candidates.append(plugin_root.parent.parent / "src")
    return candidates


def _checkout_layout(plugin_root: Path) -> bool:
    repo = plugin_root.parents[1]
    return (repo / ".git").exists() and (repo / "docker/circuit-tools.Dockerfile").is_file()


def resolve_source(plugin_root: Path, *, prefer_checkout: bool = False) -> Path | None:
    for candidate in _candidates(plugin_root, prefer_checkout=prefer_checkout):
        try:
            if (candidate / "circuit" / "__init__.py").is_file():
                return candidate.resolve()
        except OSError:
            continue
    return None


def _repo_dirs(plugin_root: Path) -> list[Path]:
    """Directories that may carry docker/ build assets for this plugin."""
    dirs: list[Path] = []
    repo_checkout = plugin_root.parent.parent
    if (repo_checkout / "docker").is_dir():
        dirs.append(repo_checkout)
    for home in _homes():
        cache = home / ".openhands" / "cache" / "extensions"
        try:
            if cache.is_dir():
                dirs.extend(
                    sorted(
                        (p for p in cache.glob("electrical-circuit-agent-*") if p.is_dir()),
                        key=lambda path: path.stat().st_mtime,
                        reverse=True,
                    )
                )
        except OSError:
            pass
    return dirs


def _lock_entry_ref(lock_path: Path, key: str | None) -> ImagePin | None:
    try:
        data: Any = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    data = cast(dict[str, Any], data)
    entry = data.get(key) if key else data
    if not isinstance(entry, dict):
        return None
    entry = cast(dict[str, Any], entry)
    image = entry.get("image")
    if not isinstance(image, str) or not image:
        return None
    digest = entry.get("digest")
    digest = digest if isinstance(digest, str) and digest else None
    tag = entry.get("tag")
    tag = tag if isinstance(tag, str) and tag else None
    if digest is None and tag is None:
        return None
    attestation = entry.get("attestation")
    return {
        "ref": f"{image}@{digest}" if digest else f"{image}:{tag}",
        "image": image,
        "digest": digest,
        "attestation": attestation if isinstance(attestation, str) and attestation else None,
    }


def _image_from_lock(plugin_root: Path) -> ImagePin | None:
    plugin_json = plugin_root / ".plugin" / "plugin.json"
    repo = plugin_root.parents[1]
    development = _checkout_layout(plugin_root)
    if plugin_json.is_file():
        try:
            release = (
                circuit_release_image.resolve_checkout(plugin_json, repo)
                if development
                else circuit_release_image.resolve_if_released(plugin_json)
            )
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            raise RuntimeError(f"cannot verify release image pair: {exc}") from exc
        if release is not None:
            package, _, digest = release.tools.partition("@")
            return {
                "ref": release.tools,
                "image": package,
                "digest": digest,
                "attestation": None,
                "release_verified": True,
            }
    pin = _lock_entry_ref(plugin_root / "tools-image.json", None)
    if pin:
        return pin
    try:
        skill_pins = sorted(plugin_root.glob("skills/*/tools-image.json"))
    except OSError:
        skill_pins = []
    for pin in skill_pins:
        lock_pin = _lock_entry_ref(pin, None)
        if lock_pin:
            return lock_pin
    for repo_dir in _repo_dirs(plugin_root):
        lock_pin = _lock_entry_ref(repo_dir / "docker" / "image-digests.json", "circuit_tools")
        if lock_pin:
            return lock_pin
    return None


def _docker() -> str | None:
    return shutil.which("docker")


def _inside_conversation_container() -> bool:
    """True when running inside an OpenHands docker conversation runtime.

    The runtime injects ``OH_PERSISTENCE_DIR``/``OH_RUNTIME_LAUNCHED_PROFILE``
    into each ``agent-server-conversation-*`` container, which carries no
    docker client — circuit tools then have nowhere to launch the pinned
    tools image. ``OH_CONVERSATION_RUNTIME`` is not usable as the signal:
    the runtime sets it to ``local`` inside the container itself.
    """
    if os.environ.get("OH_PERSISTENCE_DIR") or os.environ.get("OH_RUNTIME_LAUNCHED_PROFILE"):
        return True
    with contextlib.suppress(OSError):
        return Path.home() == Path("/var/openhands/.openhands")
    return False


def _attestation_mode() -> str:
    mode = os.environ.get(_VERIFY_ENV, "auto")
    if mode not in {"auto", "require", "off"}:
        raise ValueError(
            f"{_VERIFY_ENV} must be auto, require, or off (got {mode!r}); "
            f"usage: {_VERIFY_ENV}=auto|require|off"
        )
    return mode


def _run_timed(
    command: list[str],
    operation: str,
    timeout: int,
    **kwargs: Any,
) -> subprocess.CompletedProcess[str]:
    try:
        return cast(
            subprocess.CompletedProcess[str],
            subprocess.run(command, timeout=timeout, **kwargs),
        )
    except OSError as exc:
        raise RuntimeError(f"{operation} failed: {exc}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{operation} timed out after {timeout}s") from exc


def _verify_attestation(pin: ImagePin, *, override: bool) -> None:
    if pin.get("release_verified"):
        return
    mode = _attestation_mode()
    if mode == "off":
        return
    reason: str | None = None
    gh = shutil.which("gh")
    if override:
        reason = "tools image override has no lock attestation context"
    elif not pin["attestation"]:
        reason = "lock entry has no attestation"
    elif not pin["image"] or not pin["digest"]:
        reason = "lock entry has no digest"
    elif gh is None:
        reason = "gh is not on PATH"
    else:
        try:
            auth = _run_timed(
                [gh, "auth", "status"],
                "gh auth status",
                _GH_AUTH_TIMEOUT_S,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        except RuntimeError:
            reason = "gh auth status failed"
        else:
            if auth.returncode != 0:
                reason = "gh auth status failed"
    if reason is not None:
        if mode == "require":
            raise RuntimeError(f"attestation verification required but {reason}")
        print(f"circuit_launcher: attestation verification skipped: {reason}", file=sys.stderr)
        return
    assert gh is not None
    assert pin["image"] is not None and pin["digest"] is not None
    result = _run_timed(
        [
            gh,
            "attestation",
            "verify",
            f"oci://{pin['image']}@{pin['digest']}",
            "--repo",
            _REPOSITORY,
            "--signer-workflow",
            f"{_REPOSITORY}/{_PUBLISH_FILE}",
        ],
        "gh attestation verify",
        _ATTEST_TIMEOUT_S,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"attestation verification failed for {pin['image']}@{pin['digest']}")


def _ensure_image(plugin_root: Path, *, pull: bool = True, prewarm: bool = False) -> str:
    """Resolve the pinned tools image ref; fail when none is available.

    ``pull=False`` reports a missing local image without pulling it — the
    SessionStart doctor hook (--warn) must stay lightweight."""
    docker = _docker()
    if docker is None:
        detail = "docker not found on PATH (circuit runs docker-only)"
        if _inside_conversation_container():
            detail += (
                " — this appears to be an OpenHands docker conversation "
                "container, which cannot launch tool containers; set the "
                "conversation runtime to local (Agent Canvas -> Settings -> "
                "Application) and start a new conversation"
            )
        raise RuntimeError(detail)

    override_ref = os.environ.get("CIRCUIT_TOOLS_IMAGE")
    pin: ImagePin | None = (
        {"ref": override_ref, "image": None, "digest": None, "attestation": None}
        if override_ref
        else _image_from_lock(plugin_root)
    )
    if pin is None:
        raise RuntimeError(
            "no circuit tools image resolvable: set CIRCUIT_TOOLS_IMAGE or pin "
            "image+digest in tools-image.json / docker/image-digests.json"
        )
    ref = pin["ref"]
    if prewarm:
        _verify_attestation(pin, override=bool(override_ref))
    try:
        inspect_result = subprocess.run(
            [docker, "image", "inspect", ref],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=_INSPECT_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"docker image inspect timed out after {_INSPECT_TIMEOUT_S} seconds"
        ) from exc
    if inspect_result.returncode == 0:
        return ref
    if not pull:
        raise RuntimeError(
            f"circuit tools image {ref} not pulled locally; "
            "run 'circuit_launcher.py prewarm' to fetch it"
        )
    if not prewarm:
        _verify_attestation(pin, override=bool(override_ref))
    print(f"circuit_launcher: pulling tools image {ref}", file=sys.stderr)
    try:
        pull_result = subprocess.run(
            [docker, "pull", ref],
            check=False,
            stdout=subprocess.DEVNULL,
            timeout=_PULL_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"docker pull timed out after {_PULL_TIMEOUT_S} seconds") from exc
    if pull_result.returncode == 0:
        return ref
    raise RuntimeError(f"circuit tools image {ref} not present locally and pull failed")


def _socket_mounts() -> list[str]:
    """Bind-mount the KiCad API socket (or its dedicated parent dir) into the container."""
    url = os.environ.get("KICAD_API_SOCKET", f"ipc://{_API_SOCKET_PATH}")
    path = url[len("ipc://") :] if url.startswith("ipc://") else url
    socket_path = Path(path)
    parent = socket_path.parent
    if parent == Path("/tmp/circuit-kicad"):
        parent.mkdir(parents=True, exist_ok=True)
        return ["-v", f"{parent}:{parent}"]
    if socket_path.exists():
        return ["-v", f"{socket_path}:{socket_path}"]
    if parent not in {Path("/"), Path("/tmp"), Path(".")}:
        parent.mkdir(parents=True, exist_ok=True)
        return ["-v", f"{parent}:{parent}"]
    return []


def _broker_socket_mount(workspace: Path) -> list[str]:
    base = Path(f"/tmp/vibebb-circuit-ipc-{os.getuid()}")
    digest = hashlib.sha256(os.fsencode(workspace)).hexdigest()
    directory = base / digest
    for path in (base, directory):
        path.mkdir(mode=0o700, exist_ok=True)
        status = path.lstat()
        if (
            not stat.S_ISDIR(status.st_mode)
            or status.st_uid != os.getuid()
            or status.st_mode & 0o077
        ):
            raise RuntimeError("KiCad IPC directory must be a private directory owned by this user")
    return [
        "--mount",
        f"type=bind,source={directory},target={_BROKER_SOCKET_DIR}",
        "-e",
        f"KICAD_API_SOCKET=ipc://{_BROKER_SOCKET_DIR}/api.sock",
        "-e",
        "CIRCUIT_STATE_DIR=/tmp/circuit",
    ]


def _resolve_llm_model() -> None:
    profile = os.environ.get("CIRCUIT_LLM_PROFILE")
    if not profile or os.environ.get("CIRCUIT_LLM_MODEL"):
        return
    model = "unknown"
    if Path(profile).name == profile:
        profile_path = Path.home() / ".openhands" / "profiles" / f"{profile}.json"
        try:
            value = json.loads(profile_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            value = None
        if isinstance(value, dict):
            profile_data = cast(dict[str, object], value)
            profile_model = profile_data.get("model")
            if isinstance(profile_model, str):
                model = profile_model
    os.environ["CIRCUIT_LLM_MODEL"] = model


def _docker_info_security_options() -> str | None:
    """Return `docker info` security options, or None when unavailable."""
    docker = _docker()
    if docker is None:
        return None
    try:
        result = subprocess.run(
            [docker, "info", "-f", "{{json .SecurityOptions}}"],
            capture_output=True,
            text=True,
            timeout=_DOCKER_INFO_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout if result.returncode == 0 else None


def _container_user() -> str:
    """uid:gid to run the tools container as.

    On rootless Docker the host uid maps to an unmapped subuid inside the
    container user namespace, so bind-mounted workspace writes fail. There
    container root (0:0) maps back to the daemon's owner — the invoking
    user — so 0:0 keeps writes working without weakening isolation (the
    container stays read-only/cap-dropped). On rootful Docker keep the host
    uid so artifacts stay user-owned.
    """
    if "name=rootless" in (_docker_info_security_options() or ""):
        return "0:0"
    return f"{os.getuid()}:{os.getgid()}"


def _docker_argv(
    image: str,
    source: Path | None,
    inner_argv: list[str],
    *,
    broker: bool = False,
    workspace_path: Path | None = None,
    kicad_ipc: bool = False,
) -> list[str]:
    workdir = os.environ.get("OPENHANDS_PROJECT_DIR") or os.getcwd()
    argv = [
        "docker",
        "run",
        "--rm",
        "--init",
        "-i",
        "--network",
        "none",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--user",
        _container_user(),
        *(
            workspace_broker.workspace_args(workspace_path)
            if broker
            else [
                "-v",
                f"{workdir}:{workdir}",
                "-w",
                workdir,
            ]
        ),
    ]
    if not broker:
        argv += _socket_mounts()
    if source is not None:
        argv += ["-v", f"{source}:{_CONTAINER_SRC}:ro", "-e", f"PYTHONPATH={_CONTAINER_SRC}"]
    for key, value in os.environ.items():
        if (
            (not kicad_ipc or key not in {"KICAD_API_SOCKET", "CIRCUIT_STATE_DIR"})
            and (key != "OPENHANDS_PROJECT_DIR")
            and (key in _ENV_KEYS or any(key.startswith(p) for p in _ENV_PREFIXES))
        ):
            argv += ["-e", f"{key}={value}"]
    if kicad_ipc and workspace_path is not None:
        argv += _broker_socket_mount(workspace_path)
    if not broker:
        argv += ["-e", f"OPENHANDS_PROJECT_DIR={workdir}"]
    for key, value in _CONTAINER_ENV.items():
        argv += ["-e", f"{key}={value}"]
    argv.append(image)
    argv += inner_argv
    return argv


def _warn_or_die(message: str, module_args: list[str]) -> int:
    if "--warn" in module_args:
        print(f"warn: {message}", file=sys.stderr)
        print(json.dumps({"status": "fail", "detail": message}))
        return 0
    print(f"circuit_launcher: {message}", file=sys.stderr)
    return 1


def _serve_mcp() -> int:
    plugin_root = Path(__file__).resolve().parents[1]
    source = (
        resolve_source(plugin_root, prefer_checkout=True) if _checkout_layout(plugin_root) else None
    )

    def command(
        workspace: Path | None, *, persistent: bool = False, kicad_ipc: bool = False
    ) -> list[str]:
        _resolve_llm_model()
        image = _ensure_image(plugin_root)
        module = _MODULES["mcp_server"]
        return _docker_argv(
            image,
            source,
            ["python3", "-P", "-c", _API_WORKER]
            if persistent
            else ["python3", *workspace_broker.worker_args(module)],
            broker=True,
            workspace_path=workspace,
            kicad_ipc=kicad_ipc,
        )

    with ExitStack() as stack:
        sessions: dict[Path, MCPSession] = {}

        def call(workspace: Path, params: dict[str, Any]) -> dict[str, Any]:
            name = params.get("name")
            if isinstance(name, str) and name in _API_LIFECYCLE_TOOLS:
                session = sessions.get(workspace)
                if session is None:
                    session = MCPSession(command(workspace, persistent=True, kicad_ipc=True))
                    stack.callback(session.close)
                    sessions[workspace] = session
                arguments = cast(dict[str, Any], params["arguments"])
                if name != "circuit_api_server_start":
                    arguments = {
                        key: value for key, value in arguments.items() if key != "workspace"
                    }
                return session.request("tools/call", {**params, "arguments": arguments})
            return workspace_broker.run_worker(
                command(workspace, kicad_ipc=name == "circuit_konnect_call"),
                {"method": "tools/call", "params": params},
            )

        return workspace_broker.serve(
            "circuit", workspace_broker.plugin_version(plugin_root), command, call_worker=call
        )


def _serve_konnect() -> int:
    plugin_root = Path(__file__).resolve().parents[1]
    selected: Path | None = None
    session: MCPSession | None = None
    discovery: dict[str, Any] | None = None

    def command(workspace: Path | None) -> list[str]:
        _resolve_llm_model()
        return _docker_argv(
            _ensure_image(plugin_root),
            None,
            ["konnect"],
            broker=True,
            workspace_path=workspace,
            kicad_ipc=workspace is not None,
        )

    def listing(params: dict[str, Any]) -> dict[str, Any]:
        nonlocal discovery
        if session is not None:
            return session.request("tools/list", params)
        if discovery is not None and not params:
            return discovery
        worker = MCPSession(command(None))
        try:
            result = worker.request("tools/list", params)
        finally:
            worker.close()
        if not params:
            discovery = result
        return result

    def call(workspace: Path, params: dict[str, Any]) -> dict[str, Any]:
        nonlocal selected, session
        if selected is not None and selected != workspace:
            raise workspace_broker.WorkspaceError(
                "Konnect session is bound to a different workspace"
            )
        if session is None:
            session = MCPSession(command(workspace))
            selected = workspace
        raw_arguments = cast(dict[str, Any], params["arguments"])
        arguments = {key: value for key, value in raw_arguments.items() if key != "workspace"}
        return session.request("tools/call", {**params, "arguments": arguments})

    try:
        return workspace_broker.serve(
            "konnect",
            workspace_broker.plugin_version(plugin_root),
            command,
            list_worker=listing,
            call_worker=call,
        )
    finally:
        if session is not None:
            session.close()


def main() -> int:
    argv = sys.argv[1:]
    if argv and argv[0] == "mcp_server":
        return _serve_mcp()
    if argv == ["konnect"]:
        return _serve_konnect()
    if not argv:
        print(
            "usage: circuit_launcher.py {mcp_server|doctor|connectivity|"
            "author|intake|sch-lint|prewarm|<module>}",
            file=sys.stderr,
        )
        return 2

    _resolve_llm_model()
    try:
        _attestation_mode()
    except ValueError as exc:
        print(f"circuit_launcher: {exc}", file=sys.stderr)
        return 2

    plugin_root = Path(__file__).resolve().parents[1]
    try:
        if argv[0] == "prewarm":
            image = _ensure_image(plugin_root, pull="--warn" not in argv, prewarm=True)
        else:
            image = _ensure_image(plugin_root, pull="--warn" not in argv)
    except RuntimeError as exc:
        return _warn_or_die(str(exc), argv)
    if argv[0] == "prewarm":
        print(f"circuit_launcher: tools image ready: {image}")
        return 0

    source = resolve_source(plugin_root)
    if argv[0] == "konnect":
        inner = ["konnect", *argv[1:]]
    elif argv[0] in _CLI_SUBCOMMANDS:
        inner = ["python3", "-m", "circuit", *argv]
    elif argv[0] in _MODULES:
        inner = ["python3", "-m", _MODULES[argv[0]], *argv[1:]]
    elif _MODULE_NAME.match(argv[0]):
        inner = ["python3", "-m", f"circuit.{argv[0]}", *argv[1:]]
    else:
        print(f"circuit_launcher: unknown module {argv[0]}", file=sys.stderr)
        return 2
    os.execvp("docker", _docker_argv(image, source, inner))
    return 0


if __name__ == "__main__":
    sys.exit(main())
