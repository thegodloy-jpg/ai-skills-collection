"""Format the evidenced acceleration features of one benchmark scenario."""

import argparse
import json
from pathlib import Path
import re
import unicodedata


WINGS_NAMES = ("SmartDecoding", "SmartKVCache", "SmartKVSparse")
_WINGS_LIKE = re.compile(r"smart[\s_-]*(?:kv|spec|deco|spars)", re.IGNORECASE)


def render_features(scenario: dict) -> str:
    """Return column I text. One input entry describes one evidenced feature."""
    if not isinstance(scenario, dict):
        raise ValueError("scenario must be an object")
    entries = scenario.get("features", [])
    if not isinstance(entries, list):
        raise ValueError("features must be a list")

    wings = []
    lines = []
    wings_position = None
    seen = set()
    for index, entry in enumerate(entries):
        field = f"features[{index}]"
        if not isinstance(entry, dict) or set(entry) != {"name", "basis", "source"}:
            raise ValueError(f"{field} must contain name, basis and source")
        if entry["basis"] not in ("runtime", "user"):
            raise ValueError(f"{field}.basis must be runtime or user")
        if not isinstance(entry["source"], str) or not entry["source"].strip():
            raise ValueError(f"{field}.source must identify the evidence or user instruction")
        if not isinstance(entry["name"], str):
            raise ValueError(f"{field}.name must be a string")
        name = entry["name"].strip()
        if not name or name.startswith("=") or any(
            unicodedata.category(char) in {"Cc", "Cs", "Zl", "Zp"} for char in name
        ):
            raise ValueError(f"{field}.name must be a single printable feature label")
        if name not in WINGS_NAMES and _WINGS_LIKE.search(name):
            raise ValueError(f"{field}.name: use one exact Wings name per entry: {', '.join(WINGS_NAMES)}")

        key = " ".join(name.split()).casefold()
        if key in seen:
            raise ValueError(f"{field}.name duplicates {name!r}")
        seen.add(key)
        if name in WINGS_NAMES:
            if wings_position is None:
                wings_position = len(lines)
            wings.append(name)
        else:
            lines.append(name)

    if wings_position is not None:
        lines.insert(wings_position, "+".join(wings))
    text = "\n".join(lines)
    if len(text.encode("utf-16-le")) // 2 > 32767:
        raise ValueError("features exceed Excel's cell text limit")
    return text


def resolve_presentation_features(presentation: dict) -> None:
    """Resolve structured features in place for the legacy Excel formatter."""
    if not isinstance(presentation, dict) or not isinstance(presentation.get("sheets"), list):
        raise ValueError("presentation.sheets must be a list")
    for sheet in presentation["sheets"]:
        if not isinstance(sheet, dict) or not isinstance(sheet.get("scenarios", []), list):
            raise ValueError("each sheet must be an object with an optional scenarios list")
        for scenario in sheet.get("scenarios", []):
            if not isinstance(scenario, dict):
                raise ValueError("each scenario must be an object")
            if "features" in scenario:
                if "feature_text" in scenario:
                    raise ValueError("supply either features or feature_text for a scenario")
                scenario["feature_text"] = render_features(scenario)
                del scenario["features"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Resolve scenario features for the Excel formatter.")
    parser.add_argument("--presentation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        with args.presentation.open(encoding="utf-8-sig") as src:
            presentation = json.load(src)
        resolve_presentation_features(presentation)
        serialized = json.dumps(presentation, ensure_ascii=False, indent=2, allow_nan=False)
        with args.output.open("x", encoding="utf-8-sig") as dst:
            dst.write(serialized)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
