"""Resolve a successful production Pages deployment, not just a successful build."""
import argparse
import json
import os
import time
from urllib.parse import quote
from urllib.request import Request, urlopen


def api(repo, path):
    req=Request(f"https://api.github.com/repos/{repo}/{path}",
                headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],
                         "Accept":"application/vnd.github+json","User-Agent":"DORAPP-release-verification"})
    with urlopen(req, timeout=15) as result:
        return json.load(result)


def published_pair(repo, expected=None):
    rows=api(repo,"deployments?environment=github-pages&per_page=20")
    successful=[]
    for deployment in rows:
        sha=deployment["sha"]
        if sha in successful:
            continue
        statuses=api(repo,f"deployments/{deployment['id']}/statuses?per_page=20")
        if not any(s.get("state")=="success" for s in statuses):
            continue
        if not successful and expected and sha != expected:
            comparison=api(repo,f"compare/{quote(expected,safe='')}...{quote(sha,safe='')}")
            if comparison.get("status") != "ahead":
                return None
        successful.append(sha)
        if len(successful)==2:
            break
    return (successful[0],successful[1] if len(successful)>1 else "") if successful else None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected")
    parser.add_argument("--timeout",type=int,default=300)
    args=parser.parse_args()
    until=time.monotonic()+args.timeout
    while True:
        ready=published_pair(os.environ["GITHUB_REPOSITORY"],args.expected)
        if ready:
            with open(os.environ["GITHUB_OUTPUT"],"a",encoding="utf-8") as output:
                print("sha="+ready[0], "previous="+ready[1], sep="\n",file=output)
            print("Successful GitHub Pages deployment:", ready[0])
            return
        if time.monotonic()>=until:
            raise SystemExit("No successful Pages deployment contains the expected build")
        time.sleep(15)


if __name__=="__main__":
    main()
