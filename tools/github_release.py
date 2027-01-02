#!/usr/bin/env python3
"""Prepare release and upload Windows and macOS artifacts."""

import argparse
import glob
import hashlib
import os
import sys
import zipfile

import magic  # use python-magic (not compatible with filemagic)
import requests
from github3 import login
from jinja2 import Template


def debug_requests():
    """Turn requests debug on."""
    # These two lines enable debugging at httplib level (requests->urllib3->http.client)
    # You will see the REQUEST, including HEADERS and DATA, and RESPONSE with HEADERS but without DATA.
    # The only thing missing will be the response.body which is not logged.
    import http.client as http_client
    import logging

    http_client.HTTPConnection.debuglevel = 1

    # You must initialize logging, otherwise you'll not see debug output.
    logging.basicConfig()
    logging.getLogger().setLevel(logging.DEBUG)
    requests_log = logging.getLogger("requests.packages.urllib3")
    requests_log.setLevel(logging.DEBUG)
    requests_log.propagate = True


def error_exit(msg, code=1):
    """Print msg and exit with code."""
    print(msg, file=sys.stderr)
    sys.exit(code)


def download_items(urls, prefix):
    print(f"D: downloading {urls}")
    for url in urls:
        print(f"I: downloading {url}")
        filename = url.split("/")[-1]
        output = os.path.join("_build", f"{prefix}-{filename}")
        with requests.get(url, stream=True) as r, open(output, "wb") as f:
            f.writelines(r.iter_content(chunk_size=1000000))


def download_mac_github(github_workflow, prefix):
    """Download mac workflow artifacts from github and exit."""
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"token {github_token}",
    }

    print(f"I: downloading release artifacts for workflow {github_workflow}")
    r = requests.get(
        "https://api.github.com/repos/gpodder/gpodder/actions/artifacts",
        headers=headers,
    )
    if not r.ok:
        error_exit(f"ERROR: API fetch failed {r.status_code} {r.reason}")
    artifacts = r.json()
    artifact = [
        (a["id"], a["name"], a["archive_download_url"])
        for a in artifacts["artifacts"]
        if a["workflow_run"]["id"] == github_workflow
    ]
    if len(artifact) != 2:
        error_exit(f"Didn't find 2 macos artifacts to download ({artifact!r})")
    input_checksums = {}
    for artifact_id, name, url in artifact:
        print(f"I: found artifact {artifact_id} {name}")

        print(f"I: downloading {url}")
        output = os.path.join("_build", f"{prefix}-artifact.zip")
        with requests.get(url, stream=True, headers=headers) as r:
            if not r.ok:
                error_exit(f"ERROR: artifact fetch failed {r.status_code} {r.reason}")
            with open(output, "wb") as f:
                f.writelines(r.iter_content(chunk_size=1000000))
        print(f"I: unzipping {output}")
        with zipfile.ZipFile(output, "r") as z:
            z.extractall("_build")
        os.remove(output)
        checksum_files = glob.glob(
            f"{prefix}-gPodder-*" ".zip.md5", root_dir="_build"
        ) + glob.glob(f"{prefix}-gPodder-*" ".zip.sha256", root_dir="_build")
        for cf in checksum_files:
            p = os.path.join("_build", cf)
            if cf.endswith("sha256"):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        csum, fname = f.read().strip().split()
                        input_checksums[fname] = csum
                except Exception:
                    error_exit(f"Unable to read checksum from {p}")
            os.remove(p)
    compute_checksums = checksums()
    for fn, csums in compute_checksums.items():
        if fn in input_checksums and csums["sha256"] != input_checksums[fn]:
            error_exit(f"Bad checksum for {fn}: computed {csums['sha256']} expected {input_checksums[fn]}")


def download_appveyor(appveyor_build, prefix):
    """Download build artifacts from appveyor and exit."""
    print("I: downloading release artifacts from appveyor")
    build = requests.get(
        f"https://ci.appveyor.com/api/projects/elelay/gpodder/build/{appveyor_build}"
    ).json()
    job_id = build.get("build", {}).get("jobs", [{}])[0].get("jobId")
    if job_id:
        job_url = f"https://ci.appveyor.com/api/buildjobs/{job_id}/artifacts"
        artifacts = requests.get(job_url).json()
        items = [
            "{}/{}".format(job_url, f["fileName"])
            for f in artifacts
            if f["type"] == "File"
        ]
        if len(items) == 0:
            error_exit("Nothing found to download")
        download_items(items, prefix)
    else:
        error_exit(f"no jobId in {build}")


def checksums():
    """Compute artifact checksums."""
    ret = {}
    for f in os.listdir("_build"):
        archive = os.path.join("_build", f)
        m = hashlib.md5()
        s = hashlib.sha256()
        with open(archive, "rb") as f:
            block = f.read(4096)
            while block:
                m.update(block)
                s.update(block)
                block = f.read(4096)
        ret[os.path.basename(archive)] = {"md5": m.hexdigest(), "sha256": s.hexdigest()}
    return ret


def get_contributors(tag, previous_tag):
    """List contributor logins '@...' for every commit in range."""
    cmp = repo.compare_commits(previous_tag, tag)
    logins = [c.author.login for c in cmp.commits() if c.author] + [
        c.committer.login for c in cmp.commits()
    ]
    return sorted({f"@{n}" for n in logins})


def get_previous_tag():
    latest_release = repo.latest_release()
    return latest_release.tag_name


def release_text(tag, previous_tag, mac_github=None, appveyor=None):
    t = Template("""
Linux, macOS and Windows are supported.

Thanks to {{contributors[0]}}{% for c in contributors[1:-1] %}, {{c}}{% endfor %} and {{contributors[-1]}} for contributing to this release!

[Changes](https://github.com/gpodder/gpodder/compare/{{previous_tag}}...{{tag}}) since **{{previous_tag}}**:


## New features
 - ...

## Improvements
 - ...

## Bug fixes
 - ...

## Translations
 - ...

## CI references
 - macOS GitHub build [{{mac_github}}](https://github.com/gpodder/gpodder/actions/runs/{{mac_github}})
 - Windows Appveyor build [{{appveyor}}](https://ci.appveyor.com/project/elelay/gpodder/build/{{appveyor}})

## Checksums
{% for f, c in checksums.items() %}
 - {{f}} 
md5:<i>{{c.md5}}</i> 
sha256:<i>{{c.sha256}}</i>
{% endfor %}
""")
    args = {
        "contributors": get_contributors(tag, previous_tag),
        "tag": tag,
        "previous_tag": previous_tag,
        "mac_github": mac_github,
        "appveyor": appveyor,
        "checksums": checksums(),
    }
    return t.render(args)


def upload(repo, tag, previous_tag, mac_github, appveyor):
    """Create github release (draft) and upload assets."""
    print(f"I: creating release {tag}")
    items = os.listdir("_build")
    if len(items) == 0:
        error_exit("Nothing found to upload")
    try:
        release = repo.create_release(tag, name=tag, draft=True)
    except Exception as e:
        error_exit(f"Error creating release '{tag}' ({e!r})")
    print("I: updating release description from template")
    text = release_text(tag, previous_tag, mac_github=mac_github, appveyor=appveyor)
    print(text)
    if release.edit(body=text):
        print("I: updated release description")
    else:
        error_exit("E: updating release description")
    print("D: uploading items\n - {}".format("\n - ".join(items)))
    m = magic.Magic(mime=True)
    for itm in items:
        filename = os.path.join("_build", itm)
        content_type = m.from_file(filename)
        print(f"I: uploading {itm}...")
        with open(filename, "rb") as f:
            try:
                _ = release.upload_asset(content_type, itm, f)
            except Exception as e:
                error_exit(f"Error uploading asset '{itm}' ({e!r})")
    print("I: upload success")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="upload gpodder-osx-bundle artifacts to a github release\n"
        "Example usage: \n"
        "    GITHUB_TOKEN=xxx python github_release.py --download --mac-github-workflow 1234567890 --appveyor 1.0.104 3.10.4\n"
        "    GITHUB_TOKEN=xxx python github_release.py --mac-github-workflow 1234567890 --appveyor 1.0.104 3.10.4\n",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "tag", type=str, help="gPodder git tag to create a release from"
    )
    parser.add_argument("--download", action="store_true", help="download artifacts")
    parser.add_argument(
        "--mac-github-workflow", type=int, help="mac github workflow number"
    )
    parser.add_argument("--appveyor", type=str, help="appveyor build number")
    parser.add_argument("--debug", "-d", action="store_true", help="debug requests")

    args = parser.parse_args()

    if args.debug:
        debug_requests()

    github_token = os.environ.get("GITHUB_TOKEN")
    if not github_token:
        error_exit("E: set GITHUB_TOKEN environment", -1)

    gh = login(token=github_token)
    repo = gh.repository("gpodder", "gpodder")

    if args.download:
        if not args.mac_github_workflow:
            error_exit("E: --download requires --mac-github-workflow number")
        elif not args.appveyor:
            error_exit("E: --download requires --appveyor number")
        if os.path.isdir("_build"):
            error_exit("E: _build directory exists", -1)
        os.mkdir("_build")
        download_mac_github(args.mac_github_workflow, "macOS")
        download_appveyor(args.appveyor, "windows")
        print("I: download success.")
    else:
        if not os.path.exists("_build"):
            error_exit(
                "E: _build directory doesn't exist. You need to download build artifacts (see Usage)",
                -1,
            )

    previous_tag = get_previous_tag()
    upload(repo, args.tag, previous_tag, args.mac_github_workflow, args.appveyor)
