import io
import os
import pathlib
import shutil
import sys
import time
import types

import github
import github.Auth
import pytest
import requests
import requests.adapters
import urllib3

from sphinx_lua_ls import lua_ls

unix_only = pytest.mark.skipif(
    sys.platform == "win32", reason="fake binaries are shell scripts"
)


@pytest.fixture(autouse=True)
def linux_x64(monkeypatch):
    monkeypatch.setattr(lua_ls, "_current_platform", lambda: ("linux", "x64"))


@pytest.fixture
def empty_path(tmp_path):
    path = tmp_path / "empty-path"
    path.mkdir()
    return str(path)


def _fake_script(path: pathlib.Path, script: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{script}\n")
    path.chmod(0o755)


def _fake_binary(path: pathlib.Path, output: str):
    _fake_script(path, f"echo '{output}'")


def _fake_cache(cache_path: pathlib.Path, tool, versions):
    for version in versions:
        tool_dir = cache_path / f"{tool.name}-{version}-linux-x64"
        _fake_binary(tool.bin_path(tool_dir, "linux"), version)


def _fake_system(tmp_path: pathlib.Path, tool, output: str | None) -> str:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    if output is not None:
        _fake_binary(bin_dir / tool.name, output)
    return str(bin_dir)


_LUALS_CACHED = ["2.6.0", "3.0.0", "3.15.0", "3.16.0", "4.0.0"]
_EMMYLUA_CACHED = ["0.10.0", "0.11.0", "0.25.1", "2.0.0"]


@pytest.mark.parametrize(
    ("backend", "kwargs", "expected"),
    [
        ("luals", {}, "3.15.0"),
        ("luals", {"max_version": None}, "4.0.0"),
        ("luals", {"skip_versions": []}, "3.16.0"),
        ("luals", {"skip_versions": ["3.15", "3.16"]}, "3.0.0"),
        ("luals", {"min_version": "2", "max_version": "3"}, "2.6.0"),
        ("luals", {"version": "v3.16"}, "3.16.0"),
        ("emmylua", {}, "0.25.1"),
        ("emmylua", {"version": "0.11"}, "0.11.0"),
    ],
)
def test_cached_newest_matching(tmp_path, empty_path, backend, kwargs, expected):
    cache_path = (tmp_path / "cache").resolve()
    _fake_cache(cache_path, lua_ls._LUALS, _LUALS_CACHED)
    _fake_cache(cache_path, lua_ls._EMMYLUA, _EMMYLUA_CACHED)
    tool = lua_ls._TOOLS[backend]

    runner = lua_ls.resolve(
        backend=backend, cache_path=cache_path, env={"PATH": empty_path}, **kwargs
    )

    assert runner._bin_path == tool.bin_path(
        cache_path / f"{tool.name}-{expected}-linux-x64", "linux"
    )
    assert runner._path == empty_path


def test_cached_ignores_unusable_entries(tmp_path, empty_path):
    cache_path = (tmp_path / "cache").resolve()
    _fake_cache(cache_path, lua_ls._LUALS, ["3.14.0"])
    for name in [
        "lua-language-server-3.15.0-linux-arm64/bin/lua-language-server",
        "lua-language-server-3.15.1-win32-x64/bin/lua-language-server.exe",
        "lua-language-server-3.15.2-linux-x64/bin/main.lua",
        "lua-language-server-3.15.3/bin/lua-language-server",
    ]:
        _fake_binary(cache_path / name, "3.15.0")

    runner = lua_ls.resolve(
        backend="luals", cache_path=cache_path, env={"PATH": empty_path}
    )

    assert runner._bin_path == lua_ls._LUALS.bin_path(
        cache_path / "lua-language-server-3.14.0-linux-x64", "linux"
    )


@unix_only
def test_cached_binary_made_executable(tmp_path, empty_path):
    cache_path = (tmp_path / "cache").resolve()
    _fake_cache(cache_path, lua_ls._EMMYLUA, ["0.25.1"])
    binary = cache_path / "emmylua_doc_cli-0.25.1-linux-x64" / "emmylua_doc_cli"
    binary.chmod(0o644)

    runner = lua_ls.resolve(
        backend="emmylua", cache_path=cache_path, env={"PATH": empty_path}
    )

    assert runner._bin_path == binary
    assert os.access(binary, os.X_OK)


@unix_only
@pytest.mark.parametrize(
    ("backend", "output", "kwargs"),
    [
        ("luals", "3.15.0", {}),
        ("luals", "3.16.0", {"skip_versions": []}),
        ("emmylua", "emmylua_doc_cli 0.25.1", {}),
    ],
)
def test_system(tmp_path, backend, output, kwargs):
    tool = lua_ls._TOOLS[backend]
    path = _fake_system(tmp_path, tool, output)

    runner = lua_ls.resolve(
        backend=backend, cache_path=tmp_path / "cache", env={"PATH": path}, **kwargs
    )

    assert runner._bin_path == (tmp_path / "bin" / tool.name).resolve()
    assert runner._path == path
    assert not (tmp_path / "cache").exists()


@unix_only
@pytest.mark.parametrize(
    ("output", "kwargs", "expected"),
    [
        (None, {}, "3.15.0"),
        ("2.6.0", {}, "3.15.0"),
        ("3.16.0", {}, "3.15.0"),
        ("4.0.0", {}, "3.15.0"),
        ("<Unknown>", {}, "3.15.0"),
        ("3.15.0", {"version": "3.0.0"}, "3.0.0"),
    ],
)
def test_system_unusable(tmp_path, output, kwargs, expected):
    path = _fake_system(tmp_path, lua_ls._LUALS, output)
    cache_path = (tmp_path / "cache").resolve()
    _fake_cache(cache_path, lua_ls._LUALS, ["3.0.0", "3.15.0"])

    runner = lua_ls.resolve(
        backend="luals", cache_path=cache_path, env={"PATH": path}, **kwargs
    )

    assert runner._bin_path == lua_ls._LUALS.bin_path(
        cache_path / f"lua-language-server-{expected}-linux-x64", "linux"
    )


@unix_only
def test_system_unknown_version_without_install(tmp_path):
    path = _fake_system(tmp_path, lua_ls._LUALS, "<Unknown>")

    runner = lua_ls.resolve(
        backend="luals",
        cache_path=tmp_path / "cache",
        env={"PATH": path},
        install=False,
    )

    assert runner._bin_path == (tmp_path / "bin" / "lua-language-server").resolve()


@unix_only
@pytest.mark.parametrize(
    ("output", "kwargs", "error"),
    [
        (
            None,
            {},
            r"^lua-language-server is not installed on your system; "
            r"see installation instructions at https://luals\.github\.io/#other-install$",
        ),
        (
            "2.6.0",
            {},
            r"^you have lua-language-server 2\.6\.0, but a version between 3\.0\.0 "
            r"and 4\.0\.0, and not 3\.16\.0 is required; see upgrade instructions at ",
        ),
        (
            "4.0.0",
            {},
            r"^you have lua-language-server 4\.0\.0, but .* is required; "
            r"see installation instructions at ",
        ),
        (
            "3.15.0",
            {"version": "3.14.0"},
            r"^you have lua-language-server 3\.15\.0, but version 3\.14\.0 "
            r"is required; see installation instructions at ",
        ),
    ],
)
def test_system_errors(tmp_path, output, kwargs, error):
    path = _fake_system(tmp_path, lua_ls._LUALS, output)

    with pytest.raises(lua_ls.LuaLsError, match=error):
        lua_ls.resolve(
            backend="luals",
            cache_path=tmp_path / "cache",
            env={"PATH": path},
            install=False,
            **kwargs,
        )
    assert not (tmp_path / "cache").exists()


@unix_only
def test_system_doesnt_run(tmp_path):
    _fake_script(tmp_path / "bin" / "emmylua_doc_cli", "exit 1")

    with pytest.raises(
        lua_ls.LuaLsError,
        match=r"^emmylua_doc_cli at .*/bin/emmylua_doc_cli doesn't run; "
        r"see upgrade instructions at https://github\.com/EmmyLuaLs/",
    ):
        lua_ls.resolve(
            backend="emmylua",
            cache_path=tmp_path / "cache",
            env={"PATH": str(tmp_path / "bin")},
            install=False,
        )


def test_unsupported_platform(tmp_path, monkeypatch, empty_path):
    monkeypatch.setattr(lua_ls, "_current_platform", lambda: ("linux", "riscv64"))

    with pytest.raises(
        lua_ls.LuaLsError, match=r"^lua-language-server is not installed"
    ):
        lua_ls.resolve(
            backend="luals", cache_path=tmp_path / "cache", env={"PATH": empty_path}
        )
    assert not (tmp_path / "cache").exists()


def _remove_home(monkeypatch):
    import pwd

    for name in ["HOME", "XDG_CACHE_HOME", "LUA_LS_CACHE_PATH"]:
        monkeypatch.delenv(name, raising=False)

    def getpwuid(uid):
        raise KeyError(uid)

    monkeypatch.setattr(pwd, "getpwuid", getpwuid)


@pytest.mark.parametrize(
    "cause",
    [
        pytest.param("no_home", marks=unix_only),
        "file_in_the_way",
    ],
)
def test_unusable_cache_path(tmp_path, monkeypatch, empty_path, cause):
    if cause == "no_home":
        _remove_home(monkeypatch)
        cache_path = None
    else:
        (tmp_path / "file").touch()
        cache_path = tmp_path / "file" / "cache"

    with pytest.raises(
        lua_ls.LuaLsError,
        match=r"^cache directory is unusable: .+; set \$LUA_LS_CACHE_PATH "
        r"or lua_ls_auto_install_location to use another one$",
    ):
        lua_ls.resolve(backend="luals", cache_path=cache_path, env={"PATH": empty_path})


_ASSETS = {
    "luals": ("3.19.2", "lua-language-server-3.19.2-linux-x64.tar.gz"),
    "emmylua": ("0.25.1", "emmylua_doc_cli-linux-x64.tar.gz"),
}


def _fake_asset(monkeypatch, backend, script: str | None, platform="linux"):
    tool = lua_ls._TOOLS[backend]
    version, name = _ASSETS[backend]
    if platform == "win32":
        name = name.replace("linux-x64.tar.gz", "win32-x64.zip")
    base_name, _, ext = name.partition("-x64.")
    asset = types.SimpleNamespace(
        name=name, browser_download_url="https://example.invalid/"
    )
    monkeypatch.setattr(lua_ls, "_find_release_asset", lambda *_: (version, asset))

    def download(asset, dest, *_):
        src = dest / "src"
        (src / "LICENSE").parent.mkdir(parents=True)
        (src / "LICENSE").touch()
        if script is not None:
            binary = tool.bin_path(src, platform)
            _fake_script(binary, script)
            binary.chmod(0o644)
        archive_format = "zip" if ext == "zip" else "gztar"
        return pathlib.Path(
            shutil.make_archive(str(dest / f"{base_name}-x64"), archive_format, src)
        )

    monkeypatch.setattr(lua_ls, "_download_asset", download)
    return tool, version


@unix_only
@pytest.mark.parametrize("backend", ["luals", "emmylua"])
def test_install(tmp_path, monkeypatch, empty_path, backend):
    tool, version = _fake_asset(monkeypatch, backend, f"echo 'v{_ASSETS[backend][0]}'")
    cache_path = (tmp_path / "cache").resolve()

    runner = lua_ls.resolve(
        backend=backend, cache_path=cache_path, env={"PATH": empty_path}
    )

    tool_dir = cache_path / f"{tool.name}-{version}-linux-x64"
    assert runner._bin_path == tool.bin_path(tool_dir, "linux")
    assert os.access(runner._bin_path, os.X_OK)
    assert (tool_dir / "LICENSE").exists()
    assert [entry.name for entry in cache_path.iterdir()] == [tool_dir.name]


@unix_only
@pytest.mark.parametrize(
    ("script", "error"),
    [
        (
            "echo '2.6.0'",
            r"^lua-language-server install failed: downloaded binary has version "
            r"2\.6\.0, but a version between 3\.0\.0 and 4\.0\.0, and not 3\.16\.0 "
            r"is required; please install it manually -- see https://luals\.github\.io/",
        ),
        (
            "exit 1",
            r"^lua-language-server install failed: downloaded binary doesn't run; ",
        ),
        (
            None,
            r"^lua-language-server install failed: downloaded archive doesn't "
            r"contain bin/lua-language-server; ",
        ),
    ],
)
def test_install_rejects_bad_binary(tmp_path, monkeypatch, empty_path, script, error):
    _fake_asset(monkeypatch, "luals", script)
    cache_path = tmp_path / "cache"

    with pytest.raises(lua_ls.LuaLsError, match=error):
        lua_ls.resolve(backend="luals", cache_path=cache_path, env={"PATH": empty_path})

    assert list(cache_path.iterdir()) == []


def test_install_for_other_platform(tmp_path, monkeypatch):
    tool, version = _fake_asset(monkeypatch, "luals", "exit 1", platform="win32")
    spec = lua_ls._VersionSpec.make(tool, None, None, "__auto__", None)

    tool_dir = lua_ls._find_cached_or_install(
        tool,
        spec,
        None,  # type: ignore
        15,
        urllib3.Retry(0),
        tmp_path,
        lua_ls.ProgressReporter(),
        "win32",
        "x64",
        verify=False,
    )

    assert tool_dir == tmp_path / f"lua-language-server-{version}-win32-x64"
    assert (tool_dir / "bin" / "lua-language-server.exe").is_file()


def _set_age(path: pathlib.Path, days: int):
    timestamp = time.time() - days * 24 * 60 * 60
    os.utime(path, (timestamp, timestamp))


def test_resolve_sweeps_cache(tmp_path, empty_path):
    cache_path = (tmp_path / "cache").resolve()
    _fake_cache(cache_path, lua_ls._LUALS, ["3.0.0", "3.14.0", "3.15.0"])
    _fake_cache(cache_path, lua_ls._EMMYLUA, ["0.24.0", "0.25.1"])
    for name in [
        ".tmp-new",
        ".tmp-old",
        "bin",
        "lua-language-server-3.19.2-linux-arm64",
        "emmylua_doc_cli-0.25.1-win32-x64",
    ]:
        (cache_path / name).mkdir()
    _set_age(cache_path / ".tmp-old", days=2)
    for name in [
        "lua-language-server-3.14.0-linux-x64",
        "emmylua_doc_cli-0.25.1-linux-x64",
        "emmylua_doc_cli-0.25.1-win32-x64",
    ]:
        _set_age(cache_path / name, days=5)
    for name in [
        "lua-language-server-3.0.0-linux-x64",
        "lua-language-server-3.15.0-linux-x64",
        "lua-language-server-3.19.2-linux-arm64",
        "emmylua_doc_cli-0.24.0-linux-x64",
        "bin",
    ]:
        _set_age(cache_path / name, days=40)

    runner = lua_ls.resolve(
        backend="luals", cache_path=cache_path, env={"PATH": empty_path}
    )

    used = cache_path / "lua-language-server-3.15.0-linux-x64"
    assert runner._bin_path == lua_ls._LUALS.bin_path(used, "linux")
    assert sorted(entry.name for entry in cache_path.iterdir()) == [
        ".tmp-new",
        "bin",
        "emmylua_doc_cli-0.25.1-linux-x64",
        "emmylua_doc_cli-0.25.1-win32-x64",
        "lua-language-server-3.14.0-linux-x64",
        "lua-language-server-3.15.0-linux-x64",
    ]
    assert time.time() - used.stat().st_mtime < 60


def _release(tag, *names, draft=False, prerelease=False):
    assets = [
        types.SimpleNamespace(
            name=name, browser_download_url=f"https://example.invalid/{tag}/{name}"
        )
        for name in names
    ]
    return types.SimpleNamespace(
        tag_name=tag, draft=draft, prerelease=prerelease, assets=assets
    )


def _luals_release(version, *platforms, **kwargs):
    return _release(
        version,
        *[f"lua-language-server-{version}-{platform}" for platform in platforms],
        f"lua-language-server-{version}-submodules.zip",
        **kwargs,
    )


_LUALS_RELEASES = [
    _luals_release("3.20.0", "linux-x64.tar.gz", draft=True),
    _luals_release("3.19.3", "linux-x64.tar.gz", prerelease=True),
    _luals_release("4.0.0", "linux-x64.tar.gz", "win32-x64.zip"),
    _luals_release("3.15.1", "linux-x64.tar.gz"),
    _luals_release(
        "3.19.2",
        "linux-arm64.tar.gz",
        "linux-x64.tar.gz",
        "win32-ia32.zip",
        "win32-x64.zip",
    ),
    _luals_release("3.16.0", "linux-x64.tar.gz", "win32-x64.zip"),
    _luals_release("3.15.0", "darwin-arm64.tar.gz", "linux-x64.tar.gz"),
]

_EMMYLUA_RELEASES = [
    _release("0.26.0", "emmylua_doc_cli-linux-x64.tar.gz", prerelease=True),
    _release(
        "0.25.1",
        "emmylua_ls-linux-x64.tar.gz",
        "emmylua_doc_cli-linux-aarch64-glibc.2.17.tar.gz",
        "emmylua_doc_cli-linux-x64-glibc.2.17.tar.gz",
        "emmylua_doc_cli-linux-x64.tar.gz",
        "emmylua_doc_cli-win32-x64.zip",
    ),
    _release(
        "0.25.0",
        "emmylua_doc_cli-darwin-arm64.tar.gz",
        "emmylua_doc_cli-linux-x64.tar.gz",
    ),
]


def _fake_api():
    releases = {
        "LuaLS/lua-language-server": _LUALS_RELEASES,
        "EmmyLuaLs/emmylua-analyzer-rust": _EMMYLUA_RELEASES,
    }
    return types.SimpleNamespace(
        get_repo=lambda name: types.SimpleNamespace(get_releases=lambda: releases[name])
    )


def _spec(tool, version=None, min_version=None, max_version="__auto__", skip=None):
    return lua_ls._VersionSpec.make(tool, version, min_version, max_version, skip)


@pytest.mark.parametrize(
    ("backend", "platform", "kwargs", "expected_version", "expected_name"),
    [
        (
            "luals",
            "linux-x64",
            {},
            "3.19.2",
            "lua-language-server-3.19.2-linux-x64.tar.gz",
        ),
        (
            "luals",
            "linux-arm64",
            {},
            "3.19.2",
            "lua-language-server-3.19.2-linux-arm64.tar.gz",
        ),
        (
            "luals",
            "win32-x64",
            {},
            "3.19.2",
            "lua-language-server-3.19.2-win32-x64.zip",
        ),
        (
            "luals",
            "darwin-arm64",
            {},
            "3.15.0",
            "lua-language-server-3.15.0-darwin-arm64.tar.gz",
        ),
        (
            "luals",
            "linux-x64",
            {"max_version": None},
            "4.0.0",
            "lua-language-server-4.0.0-linux-x64.tar.gz",
        ),
        (
            "luals",
            "linux-x64",
            {"max_version": "3.16"},
            "3.15.1",
            "lua-language-server-3.15.1-linux-x64.tar.gz",
        ),
        (
            "luals",
            "linux-x64",
            {"version": "3.16"},
            "3.16.0",
            "lua-language-server-3.16.0-linux-x64.tar.gz",
        ),
        ("emmylua", "linux-x64", {}, "0.25.1", "emmylua_doc_cli-linux-x64.tar.gz"),
        (
            "emmylua",
            "linux-arm64",
            {},
            "0.25.1",
            "emmylua_doc_cli-linux-aarch64-glibc.2.17.tar.gz",
        ),
        (
            "emmylua",
            "darwin-arm64",
            {},
            "0.25.0",
            "emmylua_doc_cli-darwin-arm64.tar.gz",
        ),
    ],
)
def test_find_release_asset(backend, platform, kwargs, expected_version, expected_name):
    tool = lua_ls._TOOLS[backend]

    version, asset = lua_ls._find_release_asset(
        _fake_api(),  # type: ignore
        tool,
        _spec(tool, **kwargs),
        *platform.split("-"),
    )

    assert version == expected_version
    assert asset.name == expected_name
    assert asset.browser_download_url.startswith(
        f"https://example.invalid/{expected_version}/"
    )


@pytest.mark.parametrize(
    ("platform", "kwargs", "error"),
    [
        (
            "linux-x64",
            {"min_version": "3.17", "max_version": "3.19"},
            r"^unable to find lua-language-server release for linux-x64 with a "
            r"version between 3\.17 and 3\.19, and not 3\.16\.0$",
        ),
        (
            "linux-riscv64",
            {},
            r"^unable to find lua-language-server release for linux-riscv64 with ",
        ),
    ],
)
def test_find_release_asset_none_matching(platform, kwargs, error):
    with pytest.raises(lua_ls.LuaLsError, match=error):
        lua_ls._find_release_asset(
            _fake_api(),  # type: ignore
            lua_ls._LUALS,
            _spec(lua_ls._LUALS, **kwargs),
            *platform.split("-"),
        )


def test_download(tmp_path, monkeypatch):
    asset = types.SimpleNamespace(
        name="emmylua_doc_cli-linux-x64.tar.gz",
        browser_download_url="https://example.invalid/emmylua_doc_cli.tar.gz",
    )
    used_retries = []

    def send(self, request, **kwargs):
        used_retries.append(self.max_retries)
        response = requests.Response()
        response.status_code = 200
        response.raw = io.BytesIO(b"data")
        response.request = request
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)

    total_sizes = []

    class Reporter(lua_ls.ProgressReporter):
        def progress(self, desc, dl_size, total_size, speed, /):
            total_sizes.append(total_size)

    retry = urllib3.Retry(3)
    lua_ls._download_asset(asset, tmp_path, "emmylua_doc_cli", 15, retry, Reporter())  # type: ignore

    assert used_retries == [retry]
    assert total_sizes == [0]
    assert (tmp_path / asset.name).read_bytes() == b"data"


@pytest.mark.parametrize(
    ("env_token", "explicit", "expected"),
    [
        (" env-token\n", None, "env-token"),
        (" env-token\n", "explicit-token", "explicit-token"),
        ("", None, None),
    ],
)
def test_auth(tmp_path, monkeypatch, empty_path, env_token, explicit, expected):
    cache_path = (tmp_path / "cache").resolve()
    _fake_cache(cache_path, lua_ls._LUALS, ["3.15.0"])
    monkeypatch.setenv("GITHUB_TOKEN", env_token)
    used_auth = []
    monkeypatch.setattr(
        github, "Github", lambda **kwargs: used_auth.append(kwargs["auth"])
    )

    lua_ls.resolve(
        backend="luals",
        cache_path=cache_path,
        env={"PATH": empty_path},
        auth=github.Auth.Token(explicit) if explicit else None,
    )

    [auth] = used_auth
    if expected is None:
        assert auth is None
    else:
        assert isinstance(auth, github.Auth.Token)
        assert auth.token == expected


def test_move_into_place_lost_race(tmp_path):
    binary = pathlib.Path("bin", "lua-language-server")
    dst = tmp_path / "lua-language-server-3.15.0-linux-x64"
    _fake_binary(dst / binary, "3.15.0")
    src = tmp_path / "staged"
    _fake_binary(src / binary, "3.15.0-other")

    lua_ls._move_into_place(src, dst, binary)

    assert "3.15.0-other" not in (dst / binary).read_text()


def test_move_into_place_incomplete_dst(tmp_path):
    binary = pathlib.Path("bin", "lua-language-server")
    dst = tmp_path / "lua-language-server-3.15.0-linux-x64"
    (dst / "bin").mkdir(parents=True)
    (dst / "bin" / "main.lua").touch()
    src = tmp_path / "staged"
    _fake_binary(src / binary, "3.15.0")

    with pytest.raises(OSError):
        lua_ls._move_into_place(src, dst, binary)


@unix_only
@pytest.mark.parametrize(
    ("platform", "env", "expected"),
    [
        ("linux", {"LUA_LS_CACHE_PATH": "/x", "XDG_CACHE_HOME": "/y"}, "/x"),
        ("linux", {"XDG_CACHE_HOME": "/y"}, "/y/sphinx-lua-ls"),
        ("linux", {"XDG_CACHE_HOME": "y"}, "~/.cache/sphinx-lua-ls"),
        ("linux", {"LOCALAPPDATA": "/l"}, "~/.cache/sphinx-lua-ls"),
        ("linux", {}, "~/.cache/sphinx-lua-ls"),
        ("win32", {"LUA_LS_CACHE_PATH": "/x", "LOCALAPPDATA": "/l"}, "/x"),
        ("win32", {"XDG_CACHE_HOME": "/y", "LOCALAPPDATA": "/l"}, "/y/sphinx-lua-ls"),
        ("win32", {"LOCALAPPDATA": "/l"}, "/l/sphinx-lua-ls"),
        ("win32", {"LOCALAPPDATA": "l"}, "~/.cache/sphinx-lua-ls"),
        ("win32", {}, "~/.cache/sphinx-lua-ls"),
    ],
)
def test_default_cache_path(monkeypatch, platform, env, expected):
    monkeypatch.setattr(sys, "platform", platform)
    for name in ["LUA_LS_CACHE_PATH", "XDG_CACHE_HOME", "LOCALAPPDATA"]:
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)

    assert lua_ls.default_cache_path() == pathlib.Path(expected).expanduser()


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        (
            {"min_version": "3.0.0", "max_version": "v3.0.0"},
            r"^lua_ls_min_version must be less than lua_ls_max_version, "
            r"got 3\.0\.0 and 3\.0\.0$",
        ),
        (
            {"min_version": "4.0"},
            r"^lua_ls_min_version must be less than lua_ls_max_version, "
            r"got 4\.0 and 4\.0\.0$",
        ),
        (
            {"version": "3.0.0", "min_version": "3.0.0"},
            r"^lua_ls_version can't be combined with lua_ls_min_version, "
            r"lua_ls_max_version or lua_ls_skip_versions$",
        ),
        ({"version": "3.0.0", "max_version": None}, r"^lua_ls_version can't be"),
        ({"version": "3.0.0", "skip_versions": []}, r"^lua_ls_version can't be"),
        ({"version": "3.0.0-rc1"}, r"^invalid lua_ls_version: '3\.0\.0-rc1'$"),
        ({"skip_versions": ["latest"]}, r"^invalid lua_ls_skip_versions: 'latest'$"),
    ],
)
def test_invalid_versions(tmp_path, kwargs, error):
    with pytest.raises(lua_ls.LuaLsError, match=error):
        lua_ls.resolve(backend="luals", cache_path=tmp_path, **kwargs)


@pytest.mark.parametrize(
    ("machine", "expected"),
    [
        ("x86_64", "x64"),
        ("AMD64", "x64"),
        ("aarch64", "arm64"),
        ("arm64", "arm64"),
        ("riscv64", "riscv64"),
    ],
)
def test_normalize_machine(machine, expected):
    assert lua_ls._normalize_machine(machine) == expected
