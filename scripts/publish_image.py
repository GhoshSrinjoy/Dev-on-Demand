"""Render and (optionally) publish a prebuilt image for a dod profile.

This populates the registry that `dod up --pull` reads from. CI runs it once per
profile; locally you can render-only (no --push) to inspect the Dockerfile.

    python scripts/publish_image.py --profile cuda124-torch25            # build only
    python scripts/publish_image.py --profile all --push                 # build + push all
    python scripts/publish_image.py --profile cuda124-minimal --print    # print tag only
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

# Allow running straight from the repo without installing the package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from dod.profiles import DEFAULT_REGISTRY, get_profile, list_profiles  # noqa: E402
from dod.renderer import render_dockerfile  # noqa: E402
from dod.resolver import resolve  # noqa: E402
from dod.schema import DodConfig  # noqa: E402


def build_image(profile_name: str, registry: str, *, push: bool, print_only: bool) -> str:
    """Build (and optionally push) the prebuilt image for one profile.

    Returns the image tag. render_dockerfile always emits the full install
    Dockerfile regardless of build strategy, so this works whether or not the
    profile is marked has_prebuilt.
    """
    profile = get_profile(profile_name)
    tag = profile.get_prebuilt_tag(registry)
    if print_only:
        return tag

    resolved = resolve(DodConfig.model_validate({"profile": profile_name}), registry=registry)
    dockerfile = render_dockerfile(resolved)

    with tempfile.TemporaryDirectory() as ctx:
        (Path(ctx) / "Dockerfile").write_text(dockerfile)
        subprocess.run(["docker", "build", "-t", tag, ctx], check=True)
        if push:
            subprocess.run(["docker", "push", tag], check=True)
    return tag


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="all", help="Profile name, or 'all'")
    parser.add_argument("--registry", default=DEFAULT_REGISTRY)
    parser.add_argument("--push", action="store_true", help="Push after building")
    parser.add_argument("--print", action="store_true", help="Only print the image tag(s)")
    args = parser.parse_args()

    if args.profile == "all":
        names = [p.name for p in list_profiles()]
    else:
        names = [args.profile]

    for name in names:
        tag = build_image(name, args.registry, push=args.push, print_only=args.print)
        print(tag)


if __name__ == "__main__":
    main()
