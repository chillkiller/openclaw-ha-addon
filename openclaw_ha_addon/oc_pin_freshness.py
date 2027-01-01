#!/usr/bin/env python3
"""Check release pins against their upstream registry ``latest``.

Multi-ecosystem release-time freshness gate:

- npm (registry.npmjs.org): the OpenClaw runtime pin, the ACPX/harness CLI
  declarations parsed from the helper, and every image-global npm pin.
- PyPI (pypi.org): every ``uv pip install`` requirement in the Dockerfile.
  Exact pins (``==``) drift-check against PyPI ``latest``; floor pins
  (``>=``) are validated against the curated ``PYPI_SECURITY_RELEASE_FLOORS``
  table below, analogous to the runtime's NODE_SECURITY_RELEASE_FLOORS.
- Go (go.dev): the Dockerfile ``GO_VERSION`` toolchain pin against the
  current stable release list.
- GitHub releases: every ``releases/download/<tag>/`` URL in the Dockerfile
  (bun, uv, ttyd) is checked against the repository's latest release tag;
  an unpinned ``releases/latest/download`` URL fails the gate.
- ACP adapters: the adapter packages the ACPX plugin spawns (Codex/Claude ACP
  adapters) are pinned transitively by the installed ``@openclaw/acpx`` version;
  the gate reads those exact pins from the npm metadata and reports their drift
  as WARN (FAIL only with ``--strict``) because adapters cannot be bumped
  independently of the ACPX release.
- Homebrew is report-only: the image installs from the installer's HEAD, so
  the current Homebrew release is printed for information and never gates.
- ``--analysis`` additionally prints, for every drifted npm/GitHub pin, the
  upstream GitHub release notes between pinned and latest (release tags
  resolved through the registry ``repository`` field; packages without a
  repository get a one-line notice instead of failing).

Runtime-family (OpenClaw, ACPX) drift fails; every other drift warns unless
``--strict`` is set. A failed lookup of a gating ecosystem makes freshness
unknown and refuses to pass. This is a release-time maintenance command. It
is deliberately not imported or executed by the image build or application
startup, so the runtime remains pinned and reproducible. Only the Python
standard library is used.
"""

import argparse
import ast
import json
import re
import shlex
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence, TextIO

ADDON_DIR = Path(__file__).resolve().parent
HELPER_PATH = ADDON_DIR / "oc_acpx_helper.py"
DOCKERFILE_PATH = ADDON_DIR / "Dockerfile"
REGISTRY_ROOT = "https://registry.npmjs.org"
PYPI_ROOT = "https://pypi.org/pypi"
GO_DOWNLOADS_URL = "https://go.dev/dl/?mode=json"
GITHUB_API_ROOT = "https://api.github.com/repos"
DEFAULT_TIMEOUT_SECONDS = 10.0

EXIT_OK = 0
EXIT_DRIFT = 1
EXIT_REGISTRY_ERROR = 2
EXIT_PIN_ERROR = 3

RUNTIME_FAMILY = "runtime"
HARNESS_FAMILY = "harness"
IMAGE_FAMILY = "image"
REPORT_FAMILY = "report"
ACP_ADAPTER_FAMILY = "acp-adapter"

NPM_ECOSYSTEM = "npm"
PYPI_ECOSYSTEM = "pypi"
GO_ECOSYSTEM = "go"
GITHUB_ECOSYSTEM = "github"

IMAGE_PIN_PACKAGES = ("node-llama-cpp", "mcporter", "pnpm")

# Curated Python security floors, analogous to the Node.js
# NODE_SECURITY_RELEASE_FLOORS table shipped by the OpenClaw runtime (read by
# oc_node_version.py). Survey 2026-11-28: crawl4ai 0.9.6 was the security
# release covering 11 advisories (among them the high-severity Brotli
# CVE-2026-111497); playwright>=1.64.1, patchright>=1.64.2 and brotli>=1.2.1
# are exactly the minimums crawl4ai requires (0.9.7, 2026-12-24, is current). Keys are PEP 503
# normalized names. load_pins() fails closed when a floor package disappears
# from the Dockerfile; a declared requirement below its floor fails the gate.
PYPI_SECURITY_RELEASE_FLOORS = {
    "crawl4ai": "0.9.7",
    "playwright": "1.64.1",
    "patchright": "1.64.2",
    "brotli": "1.2.1",
}

# Homebrew is installed from the installer's HEAD and has no build-time pin;
# the gate only reports the current Homebrew release and never gates on it.
HOMEBREW_REPO = "Homebrew/brew"


class PinParseError(ValueError):
    """A declared package pin could not be read without importing the helper."""


class RegistryError(RuntimeError):
    """The current upstream ``latest`` version could not be determined."""


@dataclass(frozen=True)
class PackagePin:
    package: str
    pin: str
    family: str
    ecosystem: str = NPM_ECOSYSTEM
    operator: str = "=="


# Package names are constants too, so renamed scoped packages cannot silently
# evade the release gate. Versions are read from the default argument of the
# existing os.environ.get(...) declarations; environment overrides do not
# change the source pin that is shipped in a release.
HELPER_PIN_DECLARATIONS = (
    ("ACPX_PACKAGE", "OPENCLAW_ACPX_VERSION", RUNTIME_FAMILY),
    ("OPENCODE_PACKAGE", "OPENCODE_VERSION", HARNESS_FAMILY),
    ("PI_PACKAGE", "PI_VERSION", HARNESS_FAMILY),
    ("COPILOT_PACKAGE", "COPILOT_VERSION", HARNESS_FAMILY),
    ("KILO_PACKAGE", "KILO_VERSION", HARNESS_FAMILY),
    ("QWEN_PACKAGE", "QWEN_VERSION", HARNESS_FAMILY),
    ("GEMINI_PACKAGE", "GEMINI_VERSION", HARNESS_FAMILY),
    ("DROID_PACKAGE", "DROID_VERSION", HARNESS_FAMILY),
    ("IFLOW_PACKAGE", "IFLOW_VERSION", HARNESS_FAMILY),
)

PYPI_SPEC_RE = re.compile(
    r"(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)"
    r"(?:\[[^\]]*\])?"
    r"(?P<operator>==|>=)"
    r"(?P<version>[0-9][0-9A-Za-z.+_-]*)"
)
GO_VERSION_RE = re.compile(r"\bGO_VERSION=([0-9]+(?:\.[0-9]+)+)")
GITHUB_RELEASE_URL_RE = re.compile(
    r"https://github\.com/"
    r"(?P<repo>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)"
    r"/releases/(?:(?P<latest>latest)/download|download/(?P<tag>[^/\"'\s]+))"
    r"/(?P<asset>[A-Za-z0-9_.+-]+)"
)
# A `releases/download/` URL whose tag segment is empty is malformed and must
# fail closed instead of being silently ignored.
GITHUB_BROKEN_DOWNLOAD_RE = re.compile(
    r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+"
    r"/releases/download/(?=[/\"'\s]|$)"
)


# uv/pip flags that consume the following token as their value. Anything not
# listed here and not self-contained via `--flag=value` is rejected with a
# targeted error instead of a misleading "unsupported requirement" message.
_UV_VALUE_FLAGS = frozenset({
    "--python", "--python-version",
    "--index-url", "--extra-index-url", "--find-links", "-f",
    "--constraint", "-c",
    "--requirement", "-r",
    "--target", "--prefix",
    "--index-strategy",
    "--resolution",
    "--torch-backend",
    "--prerelease",
})
_UV_VALUELESS_FLAGS = frozenset({
    "--system", "--break-system-packages", "--no-deps", "--no-cache", "--no-index",
    "--no-cache-dir", "--upgrade", "-U", "--quiet", "-q", "--verbose",
    "--no-compile", "--no-sources", "--no-build-isolation",
    "--reinstall", "--force-reinstall", "--upgrade-strategy",
})


def _declared_string(node: ast.AST, constant_name: str) -> str:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "get"
        and isinstance(node.func.value, ast.Attribute)
        and node.func.value.attr == "environ"
        and isinstance(node.func.value.value, ast.Name)
        and node.func.value.value.id == "os"
        and len(node.args) == 2
        and isinstance(node.args[1], ast.Constant)
        and isinstance(node.args[1].value, str)
    ):
        return node.args[1].value
    raise PinParseError(f"{constant_name} is not a literal package name or defaulted version")


def extract_helper_pins(path: Path = HELPER_PATH) -> list[PackagePin]:
    """Extract declared helper package/version pairs through AST inspection."""

    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    required = {name for declaration in HELPER_PIN_DECLARATIONS for name in declaration[:2]}
    constants: dict[str, str] = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if isinstance(target, ast.Name) and target.id in required:
            constants[target.id] = _declared_string(node.value, target.id)

    missing = sorted(required - constants.keys())
    if missing:
        raise PinParseError(f"missing package pin declarations: {', '.join(missing)}")
    return [
        PackagePin(constants[package_name], constants[version_name], family)
        for package_name, version_name, family in HELPER_PIN_DECLARATIONS
    ]


def _dockerfile_instructions(path: Path) -> list[str]:
    """Join continuations and return the Dockerfile's logical instructions.

    Docker lines are joined at continuations, not executed. Malformed input
    fails closed through PinParseError.
    """

    instructions: list[str] = []
    logical = ""
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        if not logical:
            stripped = raw_line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            logical = raw_line.lstrip()
        else:
            logical += " " + raw_line.strip()
        if logical.rstrip().endswith("\\"):
            logical = logical.rstrip()[:-1]
            continue
        instructions.append(logical)
        logical = ""
    if logical:
        raise PinParseError("unterminated Dockerfile continuation")
    return instructions


def _tokenize_run_instructions(path: Path) -> list[list[str]]:
    """Shell-tokenize every RUN instruction of a Dockerfile, fail closed."""

    tokenized: list[list[str]] = []
    for instruction in _dockerfile_instructions(path):
        if instruction[:4].upper() != "RUN ":
            continue
        try:
            tokenized.append(shlex.split(instruction[4:], posix=True))
        except ValueError as error:
            raise PinParseError(f"could not tokenize Dockerfile RUN command: {error}") from error
    return tokenized


def extract_dockerfile_pins(path: Path = DOCKERFILE_PATH) -> list[PackagePin]:
    """Extract every global npm pin from tokenized Dockerfile RUN commands.

    This is the Dockerfile counterpart of the helper's AST parsing: adding
    another bundled global npm package automatically adds a gate row, while
    malformed or duplicate package specifications fail closed.
    """

    pins: list[PackagePin] = []
    seen: set[str] = set()
    for tokens in _tokenize_run_instructions(path):
        for index in range(len(tokens) - 3):
            if tokens[index:index + 3] != ["npm", "install", "-g"]:
                continue
            spec = tokens[index + 3]
            package, separator, pin = spec.rpartition("@")
            if (
                not separator
                or not re.fullmatch(r"(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*", package)
                or not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z.+_-]*", pin)
            ):
                raise PinParseError(f"invalid global npm package pin: {spec!r}")
            if package in seen:
                raise PinParseError(f"duplicate global npm package pin: {package}")
            seen.add(package)
            family = RUNTIME_FAMILY if package == "openclaw" else IMAGE_FAMILY
            pins.append(PackagePin(package, pin, family))
    return pins


def extract_runtime_pin(path: Path = DOCKERFILE_PATH) -> PackagePin:
    """Read the actual image install pin rather than maintaining a duplicate."""

    matches = [pin for pin in extract_dockerfile_pins(path) if pin.package == "openclaw"]
    if len(matches) != 1:
        raise PinParseError(f"expected exactly one OpenClaw image pin, found {len(matches)}")
    return matches[0]


def extract_image_pins(path: Path = DOCKERFILE_PATH) -> list[PackagePin]:
    """Return every non-runtime global npm pin shipped by the image."""

    image_pins = [
        pin for pin in extract_dockerfile_pins(path)
        if pin.package != "openclaw"
    ]
    present = {pin.package for pin in image_pins}
    missing = sorted(set(IMAGE_PIN_PACKAGES) - present)
    if missing:
        raise PinParseError(f"missing image npm pins: {', '.join(missing)}")
    return image_pins


def extract_pypi_pins(path: Path = DOCKERFILE_PATH) -> list[PackagePin]:
    """Extract every ``uv pip install`` requirement from the Dockerfile.

    Only ``==`` (exact pin) and ``>=`` (floor) operators are accepted; both the
    operator and the version are preserved because floors are validated against
    PYPI_SECURITY_RELEASE_FLOORS instead of being drift-checked. Unpinned or
    otherwise unsupported requirement specifications fail closed.
    """

    pins: list[PackagePin] = []
    seen: set[str] = set()
    for tokens in _tokenize_run_instructions(path):
        for index in range(len(tokens) - 2):
            if tokens[index:index + 3] != ["uv", "pip", "install"]:
                continue
            specs = tokens[index + 3:]
            i = 0
            while i < len(specs):
                spec = specs[i]
                if spec in ("&&", "||", ";"):
                    break
                if spec == "-r" or spec == "--requirement":
                    raise PinParseError(
                        "requirement files (-r/--requirement) are not supported; "
                        "pin every requirement inline in the Dockerfile"
                    )
                if spec.startswith("-"):
                    if "=" in spec:
                        i += 1
                        continue
                    if spec in _UV_VALUE_FLAGS:
                        if i + 1 >= len(specs):
                            raise PinParseError(f"{spec} requires a value")
                        i += 2
                        continue
                    if spec in _UV_VALUELESS_FLAGS:
                        i += 1
                        continue
                    raise PinParseError(
                        f"unrecognized flag {spec!r} in 'uv pip install'; "
                        "add it to _UV_VALUE_FLAGS or _UV_VALUELESS_FLAGS"
                    )
                match = PYPI_SPEC_RE.fullmatch(spec)
                if not match:
                    raise PinParseError(f"unsupported or unpinned PyPI requirement: {spec!r}")
                name = match.group("name")
                key = _normalize_pypi_name(name)
                if key in seen:
                    raise PinParseError(f"duplicate PyPI requirement: {name}")
                seen.add(key)
                pins.append(
                    PackagePin(
                        name,
                        match.group("version"),
                        IMAGE_FAMILY,
                        ecosystem=PYPI_ECOSYSTEM,
                        operator=match.group("operator"),
                    )
                )
                i += 1
    return pins


def extract_go_pin(path: Path = DOCKERFILE_PATH) -> PackagePin:
    """Read the ``GO_VERSION`` toolchain pin from the Dockerfile."""

    versions: list[str] = []
    for instruction in _dockerfile_instructions(path):
        if instruction[:4].upper() != "RUN ":
            continue
        versions.extend(GO_VERSION_RE.findall(instruction))
    unique = sorted(set(versions))
    if len(unique) != 1:
        raise PinParseError(f"expected exactly one GO_VERSION pin, found {len(versions)}")
    return PackagePin("go", unique[0], IMAGE_FAMILY, ecosystem=GO_ECOSYSTEM)


def extract_github_release_pins(path: Path = DOCKERFILE_PATH) -> list[PackagePin]:
    """Extract pinned GitHub release download URLs from the Dockerfile.

    Every ``releases/download/<tag>/<asset>`` URL becomes a gate row checked
    against the repository's latest release, so adding another binary
    download adds its row automatically. ``RUN``, ``ENV`` and ``ARG``
    instructions are scanned. The same repository may ship multiple distinct
    assets; pinning the same asset twice fails closed. A
    ``releases/download/`` URL with an empty tag fails closed. An unpinned
    ``releases/latest/download`` URL also fails closed: `latest` is a moving
    target and would ship an unreviewed binary into the image.
    """

    pins: list[PackagePin] = []
    seen: dict[tuple[str, str], str] = {}
    unpinned: set[str] = set()
    for instruction in _dockerfile_instructions(path):
        keyword = instruction.split(None, 1)[0].upper() if instruction.split() else ""
        if keyword not in ("RUN", "ENV", "ARG"):
            continue
        if GITHUB_BROKEN_DOWNLOAD_RE.search(instruction):
            raise PinParseError(
                f"malformed 'releases/download/' URL (empty tag) in: {instruction.strip()!r}"
            )
        for match in GITHUB_RELEASE_URL_RE.finditer(instruction):
            repo = match.group("repo")
            asset = match.group("asset")
            if match.group("latest"):
                unpinned.add(repo)
                continue
            tag = match.group("tag")
            key = (repo, asset)
            if key in seen:
                raise PinParseError(
                    f"duplicate GitHub release pin for the same asset: {repo} {asset}"
                )
            seen[key] = tag
            pins.append(PackagePin(repo, tag, IMAGE_FAMILY, ecosystem=GITHUB_ECOSYSTEM))
    if unpinned:
        raise PinParseError(
            "unpinned GitHub 'latest' download URLs for: " + ", ".join(sorted(unpinned))
        )
    return pins


def _normalize_pypi_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", version))


def check_curated_floor_coverage(pins: Sequence[PackagePin]) -> None:
    """Fail closed when a curated floor package left the Dockerfile entirely.

    A floor that is deleted instead of lowered must never pass silently: the
    gate refuses to run until the requirement (or the curated table entry) is
    consciously restored or removed.
    """

    declared = {
        _normalize_pypi_name(pin.package)
        for pin in pins
        if pin.ecosystem == PYPI_ECOSYSTEM
    }
    missing = sorted(set(PYPI_SECURITY_RELEASE_FLOORS) - declared)
    if missing:
        raise PinParseError(
            "missing curated PyPI floor packages in the Dockerfile: " + ", ".join(missing)
        )


def load_pins(
    helper_path: Path = HELPER_PATH,
    dockerfile_path: Path = DOCKERFILE_PATH,
    adapter_lookup=None,
    adapter_lookup_timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> list[PackagePin]:
    pypi_pins = extract_pypi_pins(dockerfile_path)
    check_curated_floor_coverage(pypi_pins)
    helper_pins = extract_helper_pins(helper_path)
    pins = [
        extract_runtime_pin(dockerfile_path),
        *helper_pins,
        *extract_image_pins(dockerfile_path),
        *pypi_pins,
        extract_go_pin(dockerfile_path),
        *extract_github_release_pins(dockerfile_path),
        PackagePin(HOMEBREW_REPO, "HEAD", REPORT_FAMILY, ecosystem=GITHUB_ECOSYSTEM),
    ]
    if adapter_lookup is None:
        adapter_lookup = fetch_acpx_adapter_pins
    acpx = next((pin for pin in helper_pins if pin.package == "@openclaw/acpx"), None)
    if acpx is not None:
        try:
            adapter_pins = adapter_lookup(acpx.pin, adapter_lookup_timeout)
        except RegistryError as error:
            print(f"WARN: ACP adapter pins not checked: {error}", file=sys.stderr)
        else:
            pins.extend(
                PackagePin(package, version, ACP_ADAPTER_FAMILY)
                for package, version in adapter_pins.items()
            )
    return pins


def _registry_json(url: str, context: str, timeout: float):
    """Fetch a registry JSON document or raise RegistryError."""

    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "openclaw-ha-addon-pin-freshness"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except (
        urllib.error.HTTPError,
        urllib.error.URLError,
        TimeoutError,
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
    ) as error:
        raise RegistryError(f"{context}: registry lookup failed: {error}") from error



ACPX_ADAPTER_PACKAGES = (
    "@agentclientprotocol/codex-acp",
    "@agentclientprotocol/claude-agent-acp",
)

def fetch_acpx_adapter_pins(acpx_version: str, timeout: float = DEFAULT_TIMEOUT_SECONDS):
    """Read the exact ACP adapter pins of the pinned ACPX from its npm metadata.

    Returns {package: exact_version}. Any lookup problem raises RegistryError;
    callers that want a soft-fail should catch it.
    """
    url = f"{REGISTRY_ROOT}/{urllib.parse.quote('@openclaw/acpx', safe='')}/{acpx_version}"
    payload = _registry_json(url, "@openclaw/acpx (adapter pins)", timeout)
    deps = payload.get("dependencies") or {}
    missing = [pkg for pkg in ACPX_ADAPTER_PACKAGES if pkg not in deps]
    if missing:
        raise RegistryError(f"@openclaw/acpx@{acpx_version} does not pin {', '.join(missing)}")
    return {pkg: deps[pkg] for pkg in ACPX_ADAPTER_PACKAGES}


def _repository_from_registry(package: str, timeout: float = DEFAULT_TIMEOUT_SECONDS):
    """Return an 'owner/repo' slug from the npm registry repository field, or None."""
    url = f"{REGISTRY_ROOT}/{urllib.parse.quote(package, safe='')}"
    payload = _registry_json(url, f"{package} (repository)", timeout)
    repo = payload.get("repository")
    if isinstance(repo, dict):
        repo = repo.get("url") or ""
    repo = str(repo or "")
    match = re.search(r"github\.com[:/]+([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)", repo)
    if not match:
        return None
    owner = match.group(1)
    name = re.sub(r"\.git$", "", match.group(2))
    return f"{owner}/{name}"


def _tag_version(tag: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", tag))


def fetch_releases_between(repo: str, pinned: str, latest: str, timeout: float = DEFAULT_TIMEOUT_SECONDS):
    """Return GitHub releases with tags strictly between pinned and latest (inclusive)."""
    url = f"{GITHUB_API_ROOT}/{repo}/releases?per_page=30"
    payload = _registry_json(url, f"{repo} (releases)", timeout)
    if not isinstance(payload, list):
        return []
    pin_key, latest_key = _tag_version(pinned), _tag_version(latest)
    picked = []
    for release in payload:
        if not isinstance(release, dict):
            continue
        tag = str(release.get("tag_name") or "")
        key = _tag_version(tag)
        if not key or not pin_key or not latest_key:
            continue
        if pin_key < key <= latest_key:
            picked.append((key, release))
    return [rel for _, rel in sorted(picked, key=lambda item: item[0])]


def fetch_latest(package: str, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> str:
    """Return the npm registry ``dist-tags.latest`` value or raise RegistryError."""

    url = f"{REGISTRY_ROOT}/{urllib.parse.quote(package, safe='')}"
    payload = _registry_json(url, package, timeout)
    latest = payload.get("dist-tags", {}).get("latest")
    if not isinstance(latest, str) or not latest.strip():
        raise RegistryError(f"{package}: registry response has no dist-tags.latest string")
    return latest


def fetch_pypi_latest(package: str, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> str:
    """Return the PyPI release pinned by ``latest`` or raise RegistryError."""

    url = f"{PYPI_ROOT}/{urllib.parse.quote(package, safe='')}/json"
    payload = _registry_json(url, package, timeout)
    version = payload.get("info", {}).get("version")
    if not isinstance(version, str) or not version.strip():
        raise RegistryError(f"{package}: PyPI response has no info.version string")
    return version


def fetch_go_latest(_package: str, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> str:
    """Return the newest stable Go release or raise RegistryError."""

    payload = _registry_json(GO_DOWNLOADS_URL, "go", timeout)
    if not isinstance(payload, list) or not payload:
        raise RegistryError("go: download list response is empty or malformed")
    version = payload[0].get("version")
    if not isinstance(version, str) or not version.strip():
        raise RegistryError("go: download list response has no stable version")
    return version.removeprefix("go")


def fetch_github_latest(repo: str, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> str:
    """Return the latest GitHub release tag of a repository or raise RegistryError.

    The unauthenticated REST endpoint is rate limited (60 requests/hour); the
    release gate makes only a handful of calls per run, which stays far below
    that budget.
    """

    url = f"{GITHUB_API_ROOT}/{repo}/releases/latest"
    payload = _registry_json(url, repo, timeout)
    tag = payload.get("tag_name")
    if not isinstance(tag, str) or not tag.strip():
        raise RegistryError(f"{repo}: GitHub response has no tag_name string")
    return tag


def _display_pin(package_pin: PackagePin) -> str:
    if package_pin.ecosystem == PYPI_ECOSYSTEM and package_pin.operator != "==":
        return f"{package_pin.operator}{package_pin.pin}"
    return package_pin.pin


def _verdict(
    package_pin: PackagePin,
    latest: str,
    *,
    strict: bool,
) -> tuple[str, str | None]:
    """Return the verdict and an optional failure detail for one pin."""

    if package_pin.family == REPORT_FAMILY:
        return "INFO", None
    if package_pin.ecosystem == PYPI_ECOSYSTEM:
        curated = PYPI_SECURITY_RELEASE_FLOORS.get(_normalize_pypi_name(package_pin.package))
        if curated is not None and _version_key(package_pin.pin) < _version_key(curated):
            return (
                "FAIL",
                f"pin {package_pin.operator}{package_pin.pin} is below the curated "
                f"security floor {curated}",
            )
        if package_pin.operator == ">=":
            # A satisfied floor never drift-fails: the image build resolves the
            # newest compatible release from PyPI at build time.
            return "OK", None
    if latest == package_pin.pin:
        return "OK", None
    if package_pin.family == RUNTIME_FAMILY or strict:
        return "FAIL", f"pinned {package_pin.pin} lags behind latest {latest}"
    return "WARN", None




def print_release_analysis(
    pins,
    registry_lookup,
    *,
    go_lookup=None,
    pypi_lookup=None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    stdout: TextIO | None = None,
) -> None:
    """Print upstream release notes between pinned and latest for drifted pins.

    Never raises: any failure is reported inline, because the freshness gate
    result must not depend on GitHub availability.
    """
    out = sys.stdout if stdout is None else stdout
    drifted = []
    for pin in pins:
        if pin.family == REPORT_FAMILY:
            continue
        try:
            if pin.ecosystem == PYPI_ECOSYSTEM:
                fetch = pypi_lookup or fetch_pypi_latest
                latest = fetch(pin.package, timeout)
                if latest != pin.pin and pin.operator != ">=":
                    drifted.append((pin, latest))
                continue
            if pin.ecosystem == GO_ECOSYSTEM:
                fetch = go_lookup or fetch_go_latest
                latest = fetch(pin.package, timeout)
                if latest != pin.pin:
                    drifted.append((pin, latest))
                continue
            if pin.ecosystem == GITHUB_ECOSYSTEM:
                continue  # release pins already are release-note anchors; skip re-fetching
            latest = registry_lookup(pin.package, timeout)
            if latest != pin.pin:
                drifted.append((pin, latest))
        except Exception as error:  # noqa: BLE001 - never break the gate on notes
            print(f"RELEASE-ANALYSE: {pin.package}: Skipping ({error})", file=out)
    if not drifted:
        print("RELEASE ANALYSIS: no drift; no release notes fetched.", file=out)
        return
    print("RELEASE ANALYSIS (upstream deltas):", file=out)
    for pin, latest in drifted:
        repo = None
        try:
            repo = _repository_from_registry(pin.package, timeout)
        except Exception as error:  # noqa: BLE001
            print(f"  {pin.package}: repository not resolvable ({error})", file=out)
            continue
        if not repo:
            print(f"  {pin.package}: no GitHub repository in the registry metadata", file=out)
            continue
        try:
            releases = fetch_releases_between(repo, pin.pin, latest, timeout)
        except Exception as error:  # noqa: BLE001
            print(f"  {pin.package} ({repo}): releases not retrievable ({error})", file=out)
            continue
        print(f"  {pin.package}: {pin.pin} -> {latest} ({repo}):", file=out)
        if not releases:
            print("      no intermediate release tags found", file=out)
            continue
        for release in releases[-5:]:
            tag = release.get("tag_name", "?")
            name = (release.get("name") or "").strip()
            published = str(release.get("published_at") or "")[:10]
            body = (release.get("body") or "").strip()
            print(f"    - {tag} {name} ({published})", file=out)
            for line in body.splitlines()[:14]:
                line = line.rstrip()
                if line:
                    print(f"        {line[:160]}", file=out)
        if len(releases) > 5:
            print(f"      ... plus {len(releases) - 5} more releases", file=out)

def check_pins(
    pins: Sequence[PackagePin],
    *,
    strict: bool = False,
    registry_lookup: Callable[[str, float], str] = fetch_latest,
    pypi_lookup: Callable[[str, float], str] = fetch_pypi_latest,
    go_lookup: Callable[[str, float], str] = fetch_go_latest,
    github_lookup: Callable[[str, float], str] = fetch_github_latest,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Print one verdict per package and return the process-style exit code."""

    out = sys.stdout if stdout is None else stdout
    err = sys.stderr if stderr is None else stderr
    drift = False
    registry_failed = False
    for package_pin in pins:
        try:
            if package_pin.ecosystem == PYPI_ECOSYSTEM:
                latest = pypi_lookup(package_pin.package, timeout)
            elif package_pin.ecosystem == GO_ECOSYSTEM:
                latest = go_lookup(package_pin.package, timeout)
            elif package_pin.ecosystem == GITHUB_ECOSYSTEM:
                latest = github_lookup(package_pin.package, timeout)
            else:
                latest = registry_lookup(package_pin.package, timeout)
        except Exception as error:  # A failed lookup must never become a silent pass.
            report_only = package_pin.family == REPORT_FAMILY
            if not report_only:
                registry_failed = True
            print(
                f"{package_pin.package} | pin={_display_pin(package_pin)} "
                "| latest=unavailable | ERROR",
                file=out,
            )
            label = "ERROR (report-only):" if report_only else "ERROR:"
            print(f"{label} {error}", file=err)
            continue

        verdict, detail = _verdict(package_pin, latest, strict=strict)
        if verdict == "FAIL":
            drift = True
        print(
            f"{package_pin.package} | pin={_display_pin(package_pin)} | latest={latest} | {verdict}",
            file=out,
        )
        if detail:
            print(f"ERROR: {package_pin.package}: {detail}", file=err)

    if registry_failed:
        print("ERROR: registry freshness is unknown; refusing to pass the release gate.", file=err)
        return EXIT_REGISTRY_ERROR
    return EXIT_DRIFT if drift else EXIT_OK


def main(
    argv: Sequence[str] | None = None,
    *,
    registry_lookup: Callable[[str, float], str] = fetch_latest,
    pypi_lookup: Callable[[str, float], str] = fetch_pypi_latest,
    go_lookup: Callable[[str, float], str] = fetch_go_latest,
    github_lookup: Callable[[str, float], str] = fetch_github_latest,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--strict",
        action="store_true",
        help="fail on any non-runtime drift as well as runtime-family drift",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=f"timeout in seconds for each registry request (default: {DEFAULT_TIMEOUT_SECONDS:g})",
    )
    parser.add_argument(
        "--analysis",
        action="store_true",
        help="print an upstream release-notes digest for drifted pins (npm + GitHub release tags)",
    )
    args = parser.parse_args(argv)
    if args.timeout <= 0:
        parser.error("--timeout must be greater than zero")
    try:
        pins = load_pins()
    except (OSError, SyntaxError, PinParseError) as error:
        print(f"ERROR: could not load release pins: {error}", file=stderr or sys.stderr)
        return EXIT_PIN_ERROR
    exit_code = check_pins(
        pins,
        strict=args.strict,
        registry_lookup=registry_lookup,
        pypi_lookup=pypi_lookup,
        go_lookup=go_lookup,
        github_lookup=github_lookup,
        timeout=args.timeout,
        stdout=stdout,
        stderr=stderr,
    )
    if args.analysis:
        print_release_analysis(
            pins,
            registry_lookup,
            go_lookup=go_lookup,
            pypi_lookup=pypi_lookup,
            timeout=args.timeout,
            stdout=stdout,
        )
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
