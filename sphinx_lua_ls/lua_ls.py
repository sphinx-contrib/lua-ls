"""
Wrapper around the Lua-LS executable; able to download lua-ls if it's not installed.

"""

from __future__ import annotations

import dataclasses
import datetime
import json
import os
import pathlib
import platform
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import typing as _t

import github
import github.Auth
import github.GitReleaseAsset
import requests
import requests.adapters
import urllib3
from sphinx.errors import SphinxError
from sphinx.util import logging
from sphinx.util.console import bold, red  # type: ignore

KNOWN_BROKEN_LUA_LS_RELEASES = ["3.16.0"]
KNOWN_BROKEN_EMMYLUA_RELEASES = []


_PathLike: _t.TypeAlias = str | os.PathLike[str]


_logger = logging.getLogger("sphinx_lua_ls")


class LuaLsError(SphinxError):
    """
    Raised when LuaLs is unavailable, or when installation fails.

    """

    category = "Can't find Lua Language Server (see the message above)"


class LuaLsRunError(LuaLsError, subprocess.CalledProcessError):
    """
    Raised when LuaLs process fails.

    """

    category = "Lua Language Server run failed (see the message above)"

    def __str__(self):
        if self.returncode and self.returncode < 0:
            try:
                returncode = f"signal {signal.Signals(-self.returncode)}"
            except ValueError:
                returncode = f"unknown signal {self.returncode}"
        else:
            returncode = f"code {self.returncode}"

        msg = f"LuaLs run failed with {returncode}"
        stderr = self.stderr
        if self.stderr:
            if isinstance(stderr, bytes):
                stderr = stderr.decode("utf-8", errors="replace")
            msg += f"\n\nStderr:\n{stderr}"
        stdout = self.stdout
        if self.stdout:
            if isinstance(stdout, bytes):
                stdout = stdout.decode("utf-8", errors="replace")
            msg += f"\n\nStdout:\n{stdout}"
        return msg


@_t.final
class LuaLs:
    """
    Interface for a lua-language-server installation.

    Do not create directly, use :func:`resolve` instead.

    """

    def __init__(
        self,
        *,
        _backend: _t.Literal["emmylua", "luals"],
        _bin_path: pathlib.Path,
        _path: str,
        _quiet: bool = True,
        _env: dict[str, str] | None = None,
        _cwd: _PathLike | None = None,
    ):
        self._backend = _backend
        self._bin_path = _bin_path
        self._path = _path
        self._quiet = _quiet
        self._env = _env
        self._cwd = _cwd

    def run(
        self,
        input_path: _PathLike,
        *,
        quiet: bool | None = None,
        env: dict[str, str] | None = None,
        cwd: _PathLike | None = None,
        configs: list[_PathLike] | None = None,
    ) -> _t.Any:
        """
        Run lua ls.

        :param input_path:
            path to the directory/file that needs documentation.
        :param quiet:
            redefine `quiet` for this invocation. (see :func:`resolve`).
        :param env:
            redefine `env` for this invocation. (see :func:`resolve`).
        :param cwd:
            redefine `cmd` for this invocation. (see :func:`resolve`).
        :return:
            parsed documentation.

        :raises LuaLsRunError: Lua ls process failed with non-zero return code.

        """

        if quiet is None:
            quiet = self._quiet

        if env is None:
            env = self._env
        if env is None:
            env = os.environ.copy()
        else:
            env = env.copy()
        env["PATH"] = self._path

        if cwd is None:
            cwd = self._cwd

        if cwd is None:
            cwd = os.getcwd()

        with tempfile.TemporaryDirectory() as output_path:
            args: list[str | _PathLike]
            if self._backend == "emmylua":
                args = [
                    self._bin_path,
                    "-f",
                    "json",
                    "-o",
                    output_path,
                ]
                if configs:
                    args.append("-c")
                    args.extend(configs)
                args.append(input_path)
            else:
                args = [
                    self._bin_path,
                    "--doc",
                    input_path,
                    "--doc_out_path",
                    output_path,
                ]

            try:
                _logger.debug(
                    "running lua-language-server with args %r", args, type="lua-ls"
                )
                subprocess.run(
                    args,
                    capture_output=quiet,
                    env=env,
                    cwd=cwd,
                    check=True,
                )
            except subprocess.CalledProcessError as e:
                err = LuaLsRunError(
                    e.returncode,
                    e.cmd,
                    e.output,
                    e.stderr,
                )
                _logger.error("%s", err, type="lua-ls")
                raise err from None

            return json.loads(
                pathlib.Path(output_path, "doc.json").read_text(encoding="utf-8")
            )


class ProgressReporter:
    """
    Interface for reporting installation progress.

    """

    def start(self):
        """
        Called when installation starts.

        """

    def progress(self, desc: str, dl_size: int, total_size: int, speed: float, /):
        """
        Called to update current progress.

        :param desc:
            description of the currently performed operation.
        :param dl_size:
            when the installer downloads files, this number indicates
            number of bytes downloaded so far. Otherwise, it is set to zero.
        :param total_size:
            when the installer downloads files, this number indicates
            total number of bytes to download. Otherwise, it is set to zero.
        :param speed:
            when the installer downloads files, this number indicates
            current downloading speed, in bytes per second. Otherwise,
            it is set to zero.

        """

    def finish(self, exc_type, exc_val, exc_tb):
        """
        Called when installation finishes.

        """


class DefaultProgressReporter(ProgressReporter):
    """
    Default reporter that prints progress to stderr.

    """

    _prev_len = 0

    def __init__(self, stream: _t.TextIO | None = None):
        self.stream = stream or sys.stderr

    def progress(self, desc: str, dl_size: int, total_size: int, speed: float, /):
        desc = self.format_desc(desc)

        if total_size:
            desc += self.format_progress(dl_size, total_size, speed)

        self.write(desc.ljust(self._prev_len) + "\r")

        self._prev_len = len(desc)

    def finish(self, exc_type, exc_val, exc_tb):
        if exc_val:
            self.progress(f"installation failed: {red(exc_val)}", 0, 0, 0)
            self.write("\n")
        elif self._prev_len > 0:
            self.progress("installed", 0, 0, 0)
            self.write("\n")

    def format_desc(self, desc: str) -> str:
        return desc

    def format_progress(self, dl_size: int, total_size: int, speed: float) -> str:
        dl_size_mb = dl_size / 1024**2
        total_size_mb = total_size / 1024**2
        speed_mb = speed / 1024**2

        return f": {dl_size_mb:.1f}/{total_size_mb:.1f}MB - {speed_mb:.2f}MB/s"

    def write(self, msg: str):
        self.stream.write(msg)
        self.stream.flush()


class SphinxProgressReporter(DefaultProgressReporter):
    _prev_desc = None
    _prev_len = 0

    def __init__(self, verbosity: int):
        super().__init__()

        self._verbosity = verbosity

    def progress(self, desc: str, dl_size: int, total_size: int, speed: float, /):
        if self._verbosity:
            if desc != self._prev_desc:
                _logger.info("%s", desc, type="lua-ls")
        else:
            super().progress(desc, dl_size, total_size, speed)

        self._prev_desc = desc

    def format_desc(self, desc: str) -> str:
        return bold(desc + "...")

    def format_progress(self, dl_size: int, total_size: int, speed: float) -> str:
        dl_size_mb = dl_size / 1024**2
        total_size_mb = total_size / 1024**2
        speed_mb = speed / 1024**2
        progress = dl_size / total_size

        return f" [{progress: >3.0%}] {dl_size_mb:.1f}/{total_size_mb:.1f}MB ({speed_mb:.1f}MB/s)"

    def write(self, msg: str):
        _logger.info(msg, nonl=True, type="lua-ls")


_NULL_REPORTER = ProgressReporter()


def resolve(
    *,
    backend: _t.Literal["emmylua", "luals"],
    version: str | None = None,
    min_version: str | None = None,
    max_version: str | None = "__auto__",
    skip_versions: list[str] | None = None,
    cache_path: _PathLike | None = None,
    quiet: bool = True,
    env: dict[str, str] | None = None,
    cwd: _PathLike | None = None,
    install: bool = True,
    reporter: ProgressReporter = _NULL_REPORTER,
    timeout: int = 15,
    retry: urllib3.Retry | None = None,
    auth: github.Auth.Auth | None = None,
) -> LuaLs:
    """
    Find a system LuaLs/EmmyLua installation or download it from GitHub.

    A pre-installed language server is used if its version fits. Otherwise,
    use the newest suitable version from `cache_path`, or download it there.

    :param backend:
        which language server to use.
    :param version:
        exact version to use. Can't be combined with `min_version`,
        `max_version` or `skip_versions`.
    :param min_version:
        minimal version required. Defaults to 3.0.0 for LuaLs
        and 0.11.0 for EmmyLua.
    :param max_version:
        version must be lower than this one. Defaults to 4.0.0 for LuaLs
        and 2.0.0 for EmmyLua. Version is not limited if `None`.
    :param skip_versions:
        list of known broken versions. ``"3.16"`` skips all ``3.16.x``
        releases. Defaults to known broken releases.
    :param cache_path:
        directory where language servers are downloaded to, see
        :func:`default_cache_path` for the default. It must be used only
        by Sphinx-LuaLs: versions that weren't used for 30 days, and leftovers
        of interrupted downloads, are removed from it.
    :param quiet:
        if true (default), any output from the LuaLs binary is hidden.
    :param env:
        overrides environment variables for the LuaLs process.
    :param cwd:
        overrides current working directory for the LuaLs process.
    :param install:
        if false, disables installing LuaLs from GitHub.
    :param reporter:
        a hook that will be called to inform user about installation
        progress. See :class:`ProgressReporter` for API documentation,
        and :class:`DefaultProgressReporter` for an example.
    :param timeout:
        timeout in seconds for connecting to GitHub APIs.
    :param retry:
        retry policy for reading from GitHub and downloading releases.
        The default retry polity uses exponential backoff
        to avoid rate limiting.
    :param auth:
        authentication method for downloading releases from GitHub.
        If set to `None`, uses ``$GITHUB_TOKEN`` if it's set. Otherwise,
        requests to GitHub's API will be rate limited.
    :return:
        resolved LuaLs installation.
    :raises LuaLsError:
        LuaLs not available or installation failed.

    """

    tool = _TOOLS[backend]
    spec = _VersionSpec.make(tool, version, min_version, max_version, skip_versions)

    if retry is None:
        retry = urllib3.Retry(10, backoff_factor=0.1)

    path = _get_path(env)

    reporter.start()
    try:
        bin_path = _check_and_install(
            tool,
            spec,
            cache_path,
            path,
            install,
            reporter,
            timeout,
            retry,
            auth,
        )
    finally:
        reporter.finish(*sys.exc_info())

    return LuaLs(
        _backend=backend,
        _bin_path=bin_path,
        _path=path,
        _quiet=quiet,
        _env=env,
        _cwd=cwd,
    )


def default_cache_path() -> pathlib.Path:
    """
    Return default path where LuaLs binaries should be downloaded to.

    This is ``$LUA_LS_CACHE_PATH`` if it's set. Otherwise, it's ``sphinx-lua-ls``
    in the user's cache directory, which is ``$XDG_CACHE_HOME`` if it's set,
    ``%LOCALAPPDATA%`` on Windows, or ``~/.cache``.

    """

    if path := os.environ.get("LUA_LS_CACHE_PATH", None):
        return pathlib.Path(path)
    cache_home = os.environ.get("XDG_CACHE_HOME", "")
    if os.path.isabs(cache_home):
        return pathlib.Path(cache_home) / "sphinx-lua-ls"
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if sys.platform == "win32" and os.path.isabs(local_app_data):
        return pathlib.Path(local_app_data) / "sphinx-lua-ls"
    return pathlib.Path.home() / ".cache" / "sphinx-lua-ls"


def _get_path(env: dict[str, str] | None) -> str:
    path = (env or {}).get("PATH", None)
    if path is None:
        path = os.environ.get("PATH", None)
    if path is None:
        try:
            path = os.confstr("CS_PATH")
        except (AttributeError, ValueError):
            pass
    if path is None:
        path = os.defpath or ""
    return path


@dataclasses.dataclass(frozen=True, eq=False)
class _Tool:
    name: str
    repo: str
    # Asset file name pattern for each (platform, machine).
    assets: dict[tuple[str, str], str]
    bin_subdir: str
    install_url: str
    default_min_version: str
    default_max_version: str
    default_skip_versions: list[str]

    def asset_re(self, platform: str, machine: str) -> re.Pattern[str] | None:
        if asset := self.assets.get((platform, machine)):
            return re.compile(asset)
        return None

    def bin_path(self, tool_dir: pathlib.Path, platform: str) -> pathlib.Path:
        name = f"{self.name}.exe" if platform == "win32" else self.name
        return tool_dir / self.bin_subdir / name


_LUALS = _Tool(
    name="lua-language-server",
    repo="LuaLS/lua-language-server",
    assets={
        ("darwin", "arm64"): r"lua-language-server-[\d.]+-darwin-arm64\.tar\.gz",
        ("darwin", "x64"): r"lua-language-server-[\d.]+-darwin-x64\.tar\.gz",
        ("linux", "arm64"): r"lua-language-server-[\d.]+-linux-arm64\.tar\.gz",
        ("linux", "x64"): r"lua-language-server-[\d.]+-linux-x64\.tar\.gz",
        ("win32", "x64"): r"lua-language-server-[\d.]+-win32-x64\.zip",
    },
    bin_subdir="bin",
    install_url="https://luals.github.io/#other-install",
    default_min_version="3.0.0",
    default_max_version="4.0.0",
    default_skip_versions=KNOWN_BROKEN_LUA_LS_RELEASES,
)

_EMMYLUA = _Tool(
    name="emmylua_doc_cli",
    repo="EmmyLuaLs/emmylua-analyzer-rust",
    assets={
        ("darwin", "arm64"): r"emmylua_doc_cli-darwin-arm64\.tar\.gz",
        ("darwin", "x64"): r"emmylua_doc_cli-darwin-x64\.tar\.gz",
        ("linux", "arm64"): r"emmylua_doc_cli-linux-aarch64-glibc\.2\.17\.tar\.gz",
        ("linux", "x64"): r"emmylua_doc_cli-linux-x64\.tar\.gz",
        ("win32", "x64"): r"emmylua_doc_cli-win32-x64\.zip",
    },
    bin_subdir="",
    install_url=(
        "https://github.com/EmmyLuaLs/emmylua-analyzer-rust"
        "?tab=readme-ov-file#-installation"
    ),
    default_min_version="0.11.0",
    default_max_version="2.0.0",
    default_skip_versions=KNOWN_BROKEN_EMMYLUA_RELEASES,
)

_TOOLS = {"luals": _LUALS, "emmylua": _EMMYLUA}

_MACHINES = {
    "x86_64": "x64",
    "amd64": "x64",
    "aarch64": "arm64",
    "arm64": "arm64",
    "arm": "arm64",
}


def _normalize_machine(machine: str) -> str:
    machine = machine.lower()
    return _MACHINES.get(machine, machine)


def _current_platform() -> tuple[str, str]:
    return sys.platform, _normalize_machine(platform.machine())


_VERSION_RE = re.compile(r"\d+(?:\.\d+)*")
_RELEASE_VERSION_RE = re.compile(r"\d+\.\d+\.\d+")


def _version_tuple(version: str) -> tuple[int, ...]:
    parts = [int(c) for c in version.split(".")]
    # So that 3.16 == 3.16.0.
    while parts and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def _normalize_version(name: str, version: str) -> str:
    normalized = version.removeprefix("v")
    if not _VERSION_RE.fullmatch(normalized):
        raise LuaLsError(f"invalid {name}: {version!r}")
    return normalized


@dataclasses.dataclass(frozen=True)
class _VersionSpec:
    exact: str | None = None
    min_version: str | None = None
    max_version: str | None = None
    skip_versions: tuple[str, ...] = ()

    @classmethod
    def make(
        cls,
        tool: _Tool,
        exact: str | None,
        min_version: str | None,
        max_version: str | None,
        skip_versions: list[str] | None,
    ) -> _VersionSpec:
        if exact is not None:
            if (
                min_version is not None
                or max_version != "__auto__"
                or skip_versions is not None
            ):
                raise LuaLsError(
                    "lua_ls_version can't be combined with lua_ls_min_version, "
                    "lua_ls_max_version or lua_ls_skip_versions"
                )
            return cls(exact=_normalize_version("lua_ls_version", exact))

        if min_version is None:
            min_version = tool.default_min_version
        if max_version == "__auto__":
            max_version = tool.default_max_version
        if skip_versions is None:
            skip_versions = tool.default_skip_versions

        min_version = _normalize_version("lua_ls_min_version", min_version)
        if max_version is not None:
            max_version = _normalize_version("lua_ls_max_version", max_version)
            if _version_tuple(max_version) <= _version_tuple(min_version):
                raise LuaLsError(
                    "lua_ls_min_version must be less than lua_ls_max_version, "
                    f"got {min_version} and {max_version}"
                )
        skip = tuple(
            _normalize_version("lua_ls_skip_versions", version)
            for version in skip_versions
        )
        return cls(None, min_version, max_version, skip)

    def matches(self, version: str) -> bool:
        version_tuple = _version_tuple(version)
        if self.exact:
            return version_tuple == _version_tuple(self.exact)
        if self.min_version and version_tuple < _version_tuple(self.min_version):
            return False
        if self.max_version and version_tuple >= _version_tuple(self.max_version):
            return False
        return not _should_skip(
            _raw_version_tuple(version),
            [_raw_version_tuple(skip) for skip in self.skip_versions],
        )

    def is_too_new(self, version: str) -> bool:
        if not _VERSION_RE.fullmatch(version):
            return False
        version_tuple = _version_tuple(version)
        if self.exact:
            return version_tuple > _version_tuple(self.exact)
        if self.max_version:
            return version_tuple >= _version_tuple(self.max_version)
        return False

    def describe(self) -> str:
        if self.exact:
            return f"version {self.exact}"
        if self.max_version:
            msg = f"a version between {self.min_version} and {self.max_version}"
        else:
            msg = f"version {self.min_version} or newer"
        if self.skip_versions:
            msg += ", and not " + ", ".join(self.skip_versions)
        return msg


def _raw_version_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(c) for c in version.split("."))


def _should_skip(version: tuple[int, ...], skip_versions: list[tuple[int, ...]]):
    for skip_version in skip_versions:
        if len(version) < len(skip_version):
            version += (0,) * (len(skip_version) - len(version))
        if skip_version == version[: len(skip_version)]:
            return True
    return False


def _check_version(spec: _VersionSpec, bin_path: _PathLike) -> tuple[bool, str | None]:
    try:
        _logger.debug("checking version of %a", bin_path, type="lua-ls")
        output = subprocess.check_output([bin_path, "--version"]).decode()
    except (subprocess.SubprocessError, OSError, UnicodeDecodeError):
        _logger.debug(
            "%s failed to print its version", bin_path, exc_info=True, type="lua-ls"
        )
        return False, None

    match = _RELEASE_VERSION_RE.search(output)
    if not match:
        first_line = output.strip().partition("\n")[0]
        _logger.debug(
            "%s printed invalid version %r", bin_path, first_line, type="lua-ls"
        )
        return False, first_line

    version = match.group(0)
    if not spec.matches(version):
        _logger.debug(
            "%s has version %s, but %s is required",
            bin_path,
            version,
            spec.describe(),
            type="lua-ls",
        )
        return False, version

    return True, version


def _find_system(
    tool: _Tool, spec: _VersionSpec, path: str, install: bool
) -> tuple[pathlib.Path | None, str]:
    bin_path = shutil.which(tool.name, path=path)
    if not bin_path:
        return None, (
            f"{tool.name} is not installed on your system; "
            f"see installation instructions at {tool.install_url}"
        )

    ok, version = _check_version(spec, bin_path)
    if ok:
        return pathlib.Path(bin_path).expanduser().resolve(), ""
    # LuaLs built from source doesn't know its version.
    if not install and version == "<Unknown>":
        _logger.warning(
            "found %s at %s, but its version is %r; "
            "trying to use it anyway because lua_ls_auto_install=False",
            tool.name,
            bin_path,
            version,
            type="lua-ls",
        )
        return pathlib.Path(bin_path).expanduser().resolve(), ""

    if version is None:
        problem = f"{tool.name} at {bin_path} doesn't run"
    else:
        problem = f"you have {tool.name} {version}, but {spec.describe()} is required"
    kind = "installation" if version and spec.is_too_new(version) else "upgrade"
    return None, f"{problem}; see {kind} instructions at {tool.install_url}"


def _make_api(
    timeout: int, retry: urllib3.Retry, auth: github.Auth.Auth | None
) -> github.Github:
    if auth is None and (token := os.environ.get("GITHUB_TOKEN", "").strip()):
        auth = github.Auth.Token(token)
    # Releases are scanned in full; bigger pages mean fewer rate-limited requests.
    return github.Github(retry=retry, timeout=timeout, auth=auth, per_page=100)


def _find_release_asset(
    api: github.Github,
    tool: _Tool,
    spec: _VersionSpec,
    platform: str,
    machine: str,
) -> tuple[str, github.GitReleaseAsset.GitReleaseAsset]:
    asset_re = tool.asset_re(platform, machine)
    best = None
    if asset_re is not None:
        for release in api.get_repo(tool.repo).get_releases():
            if release.draft or release.prerelease:
                continue
            match = _RELEASE_VERSION_RE.search(release.tag_name)
            if not match or not spec.matches(match.group(0)):
                continue
            version = match.group(0)
            if best and _version_tuple(version) <= _version_tuple(best[0]):
                continue
            for asset in release.assets:
                if asset_re.fullmatch(asset.name):
                    _logger.debug(
                        "found %s asset %s", tool.name, asset.name, type="lua-ls"
                    )
                    best = version, asset
                    break
            if best and spec.exact:
                break

    if best is None:
        raise LuaLsError(
            f"unable to find {tool.name} release for {platform}-{machine} "
            f"with {spec.describe()}"
        )
    return best


def _download_asset(
    asset: github.GitReleaseAsset.GitReleaseAsset,
    dest: pathlib.Path,
    name: str,
    timeout: int,
    retry: urllib3.Retry,
    reporter: ProgressReporter,
) -> pathlib.Path:
    _logger.debug(
        "downloading %s from %s", name, asset.browser_download_url, type="lua-ls"
    )

    with requests.Session() as session:
        adapter = requests.adapters.HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)

        with session.get(
            asset.browser_download_url, stream=True, timeout=timeout
        ) as stream:
            stream.raise_for_status()

            try:
                size = int(stream.headers["content-length"])
            except (KeyError, ValueError):
                size = 0
            downloaded = 0

            reporter.progress(f"downloading {name}", downloaded, size, 0)

            start = datetime.datetime.now()

            with open(dest / asset.name, "wb") as dest_file:
                for chunk in stream.iter_content(64 * 1024):
                    dest_file.write(chunk)
                    if size:
                        # note: this does not take content-encoding into account.
                        # our contents are not encoded, though, so this is fine.
                        elapsed = (datetime.datetime.now() - start).total_seconds()
                        downloaded += len(chunk)
                        speed = downloaded / elapsed if elapsed else 0
                        reporter.progress(
                            f"downloading {name}", downloaded, size, speed
                        )

    return dest / asset.name


_TMP_PREFIX = ".tmp-"
_TMP_MAX_AGE = 24 * 60 * 60
_UNUSED_MAX_AGE = 30 * 24 * 60 * 60


def _staging_dir(cache_path: pathlib.Path):
    # Inside the cache, so that the result can be renamed into place atomically.
    return tempfile.TemporaryDirectory(
        dir=cache_path, prefix=_TMP_PREFIX, ignore_cleanup_errors=True
    )


def _mark_used(path: pathlib.Path):
    try:
        os.utime(path)
    except OSError:
        _logger.debug(
            "failed to update mtime of %s", path, exc_info=True, type="lua-ls"
        )


def _cache_entry(
    cache_path: pathlib.Path, tool: _Tool, version: str, platform: str, machine: str
) -> pathlib.Path:
    # Platform is in the name, so that a cache can be shared between machines.
    return cache_path / f"{tool.name}-{version}-{platform}-{machine}"


def _parse_cache_entry(tool: _Tool, entry: pathlib.Path) -> tuple[str, str, str] | None:
    match = re.fullmatch(
        rf"{re.escape(tool.name)}-({_VERSION_RE.pattern})-(\w+)-(\w+)", entry.name
    )
    return (match[1], match[2], match[3]) if match else None


def _find_cached(
    cache_path: pathlib.Path,
    tool: _Tool,
    spec: _VersionSpec,
    platform: str,
    machine: str,
) -> pathlib.Path | None:
    candidates = []
    for entry in cache_path.glob(f"{tool.name}-*"):
        parsed = _parse_cache_entry(tool, entry)
        if (
            parsed
            and parsed[1:] == (platform, machine)
            and spec.matches(parsed[0])
            and tool.bin_path(entry, platform).is_file()
        ):
            candidates.append((_version_tuple(parsed[0]), entry))
    return max(candidates)[1] if candidates else None


def _sweep_cache(cache_path: pathlib.Path, keep: _t.Collection[pathlib.Path]):
    now = time.time()
    for entry in list(cache_path.iterdir()):
        is_tmp = entry.name.startswith(_TMP_PREFIX)
        if is_tmp:
            max_age = _TMP_MAX_AGE
        elif entry not in keep and any(
            _parse_cache_entry(tool, entry) for tool in _TOOLS.values()
        ):
            max_age = _UNUSED_MAX_AGE
        else:
            continue

        try:
            if now - entry.stat().st_mtime < max_age:
                continue
            _logger.debug("removing %s from cache", entry, type="lua-ls")
            if is_tmp:
                shutil.rmtree(entry)
            else:
                # Rename first, so that lookups never see a half-deleted version.
                with _staging_dir(cache_path) as trash:
                    os.rename(entry, pathlib.Path(trash) / entry.name)
        except OSError:
            _logger.debug("failed to remove %s", entry, exc_info=True, type="lua-ls")


def _unpack(archive: pathlib.Path, dest: pathlib.Path) -> pathlib.Path:
    shutil.unpack_archive(archive, dest)
    name = archive.name
    for ext in (".zip", ".tar.gz", ".tar.xz"):
        name = name.removesuffix(ext)
    return dest / name if (dest / name).is_dir() else dest


def _make_executable(path: pathlib.Path):
    if not os.access(path, os.X_OK):
        path.chmod(path.stat().st_mode | stat.S_IEXEC)


def _move_into_place(src: pathlib.Path, dst: pathlib.Path, binary: pathlib.Path):
    _logger.debug("moving %s -> %s", src, dst, type="lua-ls")
    try:
        os.rename(src, dst)
    except OSError:
        if not (dst / binary).is_file():
            raise
        _logger.debug("%s was installed by another process", dst, type="lua-ls")


def _install(
    tool: _Tool,
    spec: _VersionSpec,
    api: github.Github,
    timeout: int,
    retry: urllib3.Retry,
    cache_path: pathlib.Path,
    reporter: ProgressReporter,
    platform: str,
    machine: str,
    verify: bool,
) -> pathlib.Path:
    try:
        with _staging_dir(cache_path) as tmp_dir_s:
            tmp_dir = pathlib.Path(tmp_dir_s)

            reporter.progress(f"resolving {tool.name}", 0, 0, 0)
            version, asset = _find_release_asset(api, tool, spec, platform, machine)
            archive = _download_asset(
                asset, tmp_dir, tool.name, timeout, retry, reporter
            )

            reporter.progress(f"processing {tool.name}", 0, 0, 0)

            _logger.debug("unpacking %s", tool.name, type="lua-ls")

            src = _unpack(archive, tmp_dir / "unpacked")
            binary = tool.bin_path(src, platform)
            if not binary.is_file():
                raise LuaLsError(
                    f"downloaded archive doesn't contain {binary.relative_to(src)}"
                )
            _make_executable(binary)

            if verify:
                ok, reported = _check_version(spec, binary)
                if not ok:
                    if reported is None:
                        raise LuaLsError("downloaded binary doesn't run")
                    raise LuaLsError(
                        f"downloaded binary has version {reported}, "
                        f"but {spec.describe()} is required"
                    )

            dst = _cache_entry(cache_path, tool, version, platform, machine)
            _move_into_place(src, dst, binary.relative_to(src))
    except Exception as e:
        raise LuaLsError(
            f"{tool.name} install failed: {e}; "
            f"please install it manually -- see {tool.install_url}"
        ) from e

    return dst


def _find_cached_or_install(
    tool: _Tool,
    spec: _VersionSpec,
    api: github.Github,
    timeout: int,
    retry: urllib3.Retry,
    cache_path: pathlib.Path,
    reporter: ProgressReporter,
    platform: str,
    machine: str,
    verify: bool = True,
) -> pathlib.Path:
    if tool_dir := _find_cached(cache_path, tool, spec, platform, machine):
        _logger.debug("using cached %s at %s", tool.name, tool_dir, type="lua-ls")
        # Copying the cache around, e.g. through CI artifacts, loses permissions.
        _make_executable(tool.bin_path(tool_dir, platform))
        return tool_dir
    _logger.debug("downloading %s", tool.name, type="lua-ls")
    return _install(
        tool,
        spec,
        api,
        timeout,
        retry,
        cache_path,
        reporter,
        platform,
        machine,
        verify,
    )


def _prepare_cache(cache_path: _PathLike | None) -> pathlib.Path:
    try:
        if cache_path is None:
            cache_path = default_cache_path()
        cache_path = pathlib.Path(cache_path).expanduser().resolve()
        cache_path.mkdir(parents=True, exist_ok=True)
    except (OSError, RuntimeError) as e:
        raise LuaLsError(
            f"cache directory is unusable: {str(e).rstrip('.')}; "
            "set $LUA_LS_CACHE_PATH or lua_ls_auto_install_location "
            "to use another one"
        ) from e
    _logger.debug("using cache path: %s", cache_path, type="lua-ls")
    return cache_path


def _check_and_install(
    tool: _Tool,
    spec: _VersionSpec,
    cache_path: _PathLike | None,
    path: str,
    install: bool,
    reporter: ProgressReporter,
    timeout: int,
    retry: urllib3.Retry,
    auth: github.Auth.Auth | None,
) -> pathlib.Path:
    bin_path, problem = _find_system(tool, spec, path, install)
    if bin_path:
        _logger.debug(
            "using pre-installed %s at %s", tool.name, bin_path, type="lua-ls"
        )
        return bin_path
    _logger.debug("can't use pre-installed %s: %s", tool.name, problem, type="lua-ls")

    platform, machine = _current_platform()
    if not install or tool.asset_re(platform, machine) is None:
        raise LuaLsError(problem)

    cache_path = _prepare_cache(cache_path)
    api = _make_api(timeout, retry, auth)

    tool_dir = _find_cached_or_install(
        tool, spec, api, timeout, retry, cache_path, reporter, platform, machine
    )

    _mark_used(tool_dir)
    _sweep_cache(cache_path, keep={tool_dir})

    return tool.bin_path(tool_dir, platform)


if __name__ == "__main__":

    def main():
        import argparse

        parser = argparse.ArgumentParser(
            description="Download a language server into a cache directory, "
            "possibly for another platform."
        )
        parser.add_argument("--runtime", choices=["luals", "emmylua"], default="luals")
        parser.add_argument("platform", help="linux, darwin or win32")
        parser.add_argument("machine", help="x64 or arm64")
        parser.add_argument("--version", default=None)
        parser.add_argument("--min", default=None)
        parser.add_argument("--max", default="__auto__")
        parser.add_argument("--skip", action="append", default=None)
        parser.add_argument("path", type=pathlib.Path)

        _logger.setLevel("DEBUG")
        _logger.logger.addHandler(
            logging.NewLineStreamHandler(logging.SafeEncodingWriter(sys.stderr))
        )

        args = parser.parse_args()

        tool = _TOOLS[args.runtime]
        machine = _normalize_machine(args.machine)
        if tool.asset_re(args.platform, machine) is None:
            parser.error(f"{tool.name} is not available for {args.platform}-{machine}")
        spec = _VersionSpec.make(tool, args.version, args.min, args.max, args.skip)
        retry = urllib3.Retry(10, backoff_factor=0.1)

        reporter = DefaultProgressReporter()
        reporter.start()
        try:
            # Binaries for another platform can't be run to check their version.
            _find_cached_or_install(
                tool,
                spec,
                _make_api(15, retry, None),
                15,
                retry,
                _prepare_cache(args.path),
                reporter,
                args.platform,
                machine,
                verify=False,
            )
        finally:
            reporter.finish(*sys.exc_info())

    main()
