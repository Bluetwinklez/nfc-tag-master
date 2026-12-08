#!/usr/bin/env python3
"""Check the Runner scene manifest in source or an unsigned compiled app."""

import argparse
import plistlib
from pathlib import Path


def check(path, *, built_app):
    with path.open("rb") as source:
        info = plistlib.load(source)
    manifest = info.get("UIApplicationSceneManifest", {})
    configurations = manifest.get("UISceneConfigurations", {})
    scenes = configurations.get("UIWindowSceneSessionRoleApplication", [])
    if manifest.get("UIApplicationSupportsMultipleScenes") is not False or len(scenes) != 1:
        raise ValueError("Expected a single application scene")
    scene = scenes[0]
    if scene.get("UISceneStoryboardFile") != "Main" or info.get("UILaunchStoryboardName") != "LaunchScreen":
        raise ValueError("Expected the Main scene and LaunchScreen storyboards")
    delegate = scene.get("UISceneDelegateClassName", "")
    if (built_app and ("$(" in delegate or not delegate.endswith(".SceneDelegate"))) or (
        not built_app and delegate != "$(PRODUCT_MODULE_NAME).SceneDelegate"
    ):
        raise ValueError("Unexpected UIScene delegate class")
    if built_app and info.get("MinimumOSVersion") != "16.0":
        raise ValueError("Runner must retain iOS 16.0 as its minimum deployment target")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, help="Path to a compiled Runner.app")
    args = parser.parse_args()
    path = args.app / "Info.plist" if args.app else Path("ios/Runner/Info.plist")
    try:
        check(path, built_app=bool(args.app))
    except (OSError, ValueError, plistlib.InvalidFileException) as error:
        parser.exit(1, f"iOS scene check failed: {error}\n")
    print(f"iOS scene manifest OK: {path}")


if __name__ == "__main__":
    main()
