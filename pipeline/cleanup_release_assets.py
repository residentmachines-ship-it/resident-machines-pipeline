"""cleanup_release_assets.py - deletes the temporary ig-tmp-* releases and tags.

They exist only when Instagram could not take a resumable upload and the Reel went through a public
release asset for a few minutes. Runs at the end of every publish job, success or failure.
"""
import os
import sys

import requests


def main():
    repo, tok = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GH_TOKEN", "")
    if not repo or not tok:
        print("cleanup: no repository or token; nothing to do")
        return 0
    h = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}
    api = f"https://api.github.com/repos/{repo}"
    n, bad = 0, 0
    for page in range(1, 6):
        r = requests.get(f"{api}/releases", headers=h, params={"per_page": 100, "page": page}, timeout=60)
        if r.status_code != 200:
            print(f"cleanup: could not list releases ({r.status_code})")
            return 1
        rels = r.json()
        for rel in rels:
            tag = rel.get("tag_name", "")
            if not tag.startswith("ig-tmp-"):
                continue
            a = requests.delete(f"{api}/releases/{rel['id']}", headers=h, timeout=60)
            b = requests.delete(f"{api}/git/refs/tags/{tag}", headers=h, timeout=60)
            if a.status_code == 204 and b.status_code in (204, 422):
                n += 1
            else:
                bad += 1
        if len(rels) < 100:
            break
    print(f"cleanup: removed {n} temporary release(s)" + (f", {bad} could not be removed" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
