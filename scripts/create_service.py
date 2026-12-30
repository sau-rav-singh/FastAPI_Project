"""Create a new FastAPI service from the repository's skeleton project."""

from __future__ import annotations

import argparse
import keyword
import re
import shutil
from pathlib import Path

NAME_PATTERN = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*\Z")
IGNORED_NAMES = (
    "__pycache__",
    ".ruff_cache",
    ".pytest_cache",
    ".mypy_cache",
    ".venv",
    ".git",
    "*.pyc",
    "*.egg-info",
    "build",
    "dist",
)
ACRONYMS = {"api": "API", "http": "HTTP", "id": "ID"}


def normalize_name(value: str) -> str:
    name = value.strip().lower().replace("-", "_")
    if not NAME_PATTERN.fullmatch(name):
        raise ValueError(
            "Use a project name beginning with a letter and containing only "
            "letters, numbers, underscores, or hyphens."
        )
    if any(keyword.iskeyword(part) for part in name.split("_")):
        raise ValueError("Project name components cannot be Python keywords.")
    return name


def display_name(package_name: str) -> str:
    return " ".join(
        ACRONYMS.get(part, part.capitalize())
        for part in package_name.split("_")
    )


def replace_template_tokens(target: Path, package_name: str, title: str) -> None:
    distribution_name = package_name.replace("_", "-")
    api_title = title if title == "API" or title.endswith(" API") else f"{title} API"
    replacements = (
        ("Skeleton Project API", api_title),
        ("Skeleton Project", title),
        ("skeleton_project", package_name),
        ("skeleton-project", distribution_name),
    )

    for path in target.rglob("*"):
        if path.is_file():
            contents = path.read_bytes()
            for old, new in replacements:
                contents = contents.replace(old.encode(), new.encode())
            path.write_bytes(contents)

    for path in sorted(
        target.rglob("*"),
        key=lambda item: len(item.relative_to(target).parts),
        reverse=True,
    ):
        renamed = path.name
        for old, new in replacements:
            renamed = renamed.replace(old, new)
        if renamed != path.name:
            path.rename(path.with_name(renamed))


def create_service(package_name: str, root: Path) -> Path:
    template = root / "projects" / "skeleton_project"
    destination = root / "projects" / package_name
    if not template.is_dir():
        raise FileNotFoundError(f"Service template was not found: {template}")
    if destination.exists():
        raise FileExistsError(f"Destination already exists: {destination}")

    shutil.copytree(
        template,
        destination,
        ignore=shutil.ignore_patterns(*IGNORED_NAMES),
    )
    replace_template_tokens(destination, package_name, display_name(package_name))
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a service from projects/skeleton_project."
    )
    parser.add_argument(
        "name",
        help="new project name in snake_case or kebab-case (for example, movie_api)",
    )
    args = parser.parse_args()

    try:
        package_name = normalize_name(args.name)
        root = Path(__file__).resolve().parents[1]
        destination = create_service(package_name, root)
    except (FileExistsError, FileNotFoundError, ValueError) as error:
        parser.error(str(error))

    distribution_name = package_name.replace("_", "-")
    print(f"Created {display_name(package_name)} at {destination.relative_to(root)}")
    print(
        "Run it from the repository root with: "
        f"uv run --project projects\\{package_name} {distribution_name}"
    )


if __name__ == "__main__":
    main()
