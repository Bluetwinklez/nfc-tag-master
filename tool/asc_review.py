#!/usr/bin/env python3
"""Checks the App Store version being edited, or submits it for review.

  asc_review.py check            read-only readiness report
  asc_review.py submit VERSION   submit that version if nothing is missing

Contact details are never printed, only whether they are filled in.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from asc_metadata import editable_version  # noqa: E402
from asc_provision import Api  # noqa: E402


def get(api, path, **query):
    """Data of a resource, or None when it does not exist or is not allowed."""
    try:
        return (api.call("GET", path, query=query or None, allow_forbidden=True) or {}).get("data")
    except SystemExit as error:
        if "(404)" in str(error):
            return None
        raise


def report(api, version):
    """Prints the state of the version and returns what blocks a submission."""
    vid, a = version["id"], version["attributes"]
    app_id = get(api, "/apps", **{"filter[bundleId]": os.environ["IOS_BUNDLE_ID"]})[0]["id"]
    missing = []
    print(f"Version {a['versionString']}: {a.get('appVersionState')}, "
          f"release: {a.get('releaseType')}, earliest: {a.get('earliestReleaseDate')}, "
          f"copyright: {a.get('copyright')}")

    build = get(api, f"/appStoreVersions/{vid}/build")
    if build:
        b = build["attributes"]
        print(f"Build attached: {b['version']} {b['processingState']} expired={b['expired']} "
              f"nonExemptEncryption={b.get('usesNonExemptEncryption')}")
        if b["processingState"] != "VALID" or b["expired"]:
            missing.append("usable build")
        if b.get("usesNonExemptEncryption") is None:
            missing.append("export compliance answer")
    else:
        print("Build attached: none")
        missing.append("build")
    for b in get(api, "/builds", **{"filter[app]": app_id, "sort": "-uploadedDate", "limit": "5"}) or []:
        x = b["attributes"]
        print(f"  available build {x['version']} {x['uploadedDate'][:10]} {x['processingState']} "
              f"expired={x['expired']} nonExemptEncryption={x.get('usesNonExemptEncryption')}")

    for loc in get(api, f"/appStoreVersions/{vid}/appStoreVersionLocalizations", limit="50") or []:
        x = loc["attributes"]
        empty = [f for f in ("description", "keywords", "supportUrl", "whatsNew") if not x.get(f)]
        print(f"[{x['locale']}] empty: {empty or 'none'}; support: {x.get('supportUrl')}")
        missing += [f"{x['locale']} {f}" for f in empty]
        for s in get(api, f"/appStoreVersionLocalizations/{loc['id']}/appScreenshotSets", limit="50") or []:
            shots = get(api, f"/appScreenshotSets/{s['id']}/appScreenshots", limit="20") or []
            print(f"  {s['attributes']['screenshotDisplayType']}: {len(shots)}")
            for shot in shots:
                y = shot["attributes"]
                state = (y.get("assetDeliveryState") or {}).get("state")
                print(f"    {y['fileName']} {state} {(y.get('imageAsset') or {}).get('templateUrl')}")

    for info in get(api, f"/apps/{app_id}/appInfos") or []:
        x = info["attributes"]
        print(f"App info {x.get('state') or x.get('appStoreState')}: age rating {x.get('appStoreAgeRating')}")
        for loc in get(api, f"/appInfos/{info['id']}/appInfoLocalizations", limit="50") or []:
            y = loc["attributes"]
            print(f"  [{y['locale']}] {y.get('name')} | {y.get('subtitle')} | privacy: {y.get('privacyPolicyUrl')}")
    detail = get(api, f"/appStoreVersions/{vid}/appStoreReviewDetail")
    if detail:
        x = detail["attributes"]
        for f in ("contactFirstName", "contactLastName", "contactPhone", "contactEmail"):
            if not x.get(f):
                missing.append(f)
        print(f"Review contact filled in: {not any(m.startswith('contact') for m in missing)}; "
              f"notes: {len(x.get('notes') or '')} chars; demo account required: {x.get('demoAccountRequired')}")
    else:
        missing.append("review contact")
    phased = get(api, f"/appStoreVersions/{vid}/appStoreVersionPhasedRelease")
    print(f"Phased release: {phased['attributes'] if phased else 'off'}")
    for s in submissions(api, app_id):
        items = get(api, f"/reviewSubmissions/{s['id']}/items", limit="20") or []
        print(f"Submission {s['attributes']['state']}: {len(items)} item(s) "
              f"{[i['attributes'].get('state') for i in items]}")
    print(f"Missing: {missing or 'nothing found'}")
    return app_id, missing


def submissions(api, app_id):
    return get(api, "/reviewSubmissions", **{"filter[app]": app_id, "filter[platform]": "IOS", "limit": "10"}) or []


def submit(api, version, app_id):
    drafts = [s for s in submissions(api, app_id) if s["attributes"]["state"] == "READY_FOR_REVIEW"]
    if drafts:
        sub = drafts[0]
    else:
        sub = api.call("POST", "/reviewSubmissions", {"data": {
            "type": "reviewSubmissions", "attributes": {"platform": "IOS"},
            "relationships": {"app": {"data": {"type": "apps", "id": app_id}}}}})["data"]
    items = (api.call("GET", f"/reviewSubmissions/{sub['id']}/items",
                      query={"include": "appStoreVersion", "limit": "20"}))["data"]
    ids = [((i.get("relationships", {}).get("appStoreVersion") or {}).get("data") or {}).get("id") for i in items]
    if any(i != version["id"] for i in ids):
        raise SystemExit("::error::The draft submission holds something else; nothing was submitted")
    if not items:
        api.call("POST", "/reviewSubmissionItems", {"data": {
            "type": "reviewSubmissionItems", "relationships": {
                "reviewSubmission": {"data": {"type": "reviewSubmissions", "id": sub["id"]}},
                "appStoreVersion": {"data": {"type": "appStoreVersions", "id": version["id"]}}}}})
    api.call("PATCH", f"/reviewSubmissions/{sub['id']}", {"data": {
        "type": "reviewSubmissions", "id": sub["id"], "attributes": {"submitted": True}}})
    time.sleep(10)
    state = api.call("GET", f"/reviewSubmissions/{sub['id']}")["data"]["attributes"]
    after = api.call("GET", f"/appStoreVersions/{version['id']}")["data"]["attributes"]
    print(f"Submitted: {state['state']} at {state.get('submittedDate')}; version {after.get('appVersionState')}")


def main():
    env = os.environ
    api = Api(env["ASC_API_KEY_ID"], env["ASC_API_ISSUER_ID"], env["ASC_API_PRIVATE_KEY_PATH"])
    version = editable_version(api, env["IOS_BUNDLE_ID"])
    if version is None:
        raise SystemExit("::error::No version is being edited")
    app_id, missing = report(api, version)
    if sys.argv[1:2] == ["submit"]:
        if version["attributes"]["versionString"] != sys.argv[2]:
            raise SystemExit("::error::Another version is being edited; nothing was submitted")
        if missing:
            raise SystemExit("::error::Something is missing; nothing was submitted")
        submit(api, version, app_id)


if __name__ == "__main__":
    main()
