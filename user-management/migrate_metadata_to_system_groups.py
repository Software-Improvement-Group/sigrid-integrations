#!/usr/bin/env python3

# Copyright Software Improvement Group
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import json
import os
import re
import sys
import urllib.request
from argparse import ArgumentParser
from collections import defaultdict
from typing import Any, Literal


def normalizeSystemGroupName(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def callSigridAPI(path: str, method: str = "GET", body: Any = None) -> Any:
    if body:
        body = json.dumps(body).encode("utf8")

    request = urllib.request.Request(f"{args.sigridurl}/rest{path}", body, method=method)
    request.add_header("Accept", "application/json")
    if body:
        request.add_header("Content-Type", "application/json")
    request.add_header("Authorization", f"Bearer {os.environ['SIGRID_CI_TOKEN']}".encode("utf8"))
    with urllib.request.urlopen(request) as response:
        if method == "PUT":
            return
        return json.load(response)


def createSystemGroup(parentId: str, displayName: str) -> str:
    body = {
        "name" : normalizeSystemGroupName(displayName),
        "displayName" : displayName,
        "description" : "",
        "parentId" : parentId
    }

    response = callSigridAPI(f"/auth/api/system-groups/{args.customer}", "POST", body)
    return response["id"]


def registerSystem(systemGroupId: str, systemId: str) -> None:
    body = {"parentId" : systemGroupId}
    callSigridAPI(f"/auth/api/system-groups/{args.customer}/{systemId}/parent", "PUT", body)


def gatherRequestedSystemGroups(per: Literal["division", "team"]) -> dict[str, list[str]]:
    requestedSystemGroups = defaultdict(list)

    for system in callSigridAPI(f"/analysis-results/api/v1/system-metadata/{args.customer}"):
        if per == "division":
            if system["divisionName"]:
                requestedSystemGroups[system["divisionName"]].append(system["systemName"])
        elif per == "team":
            for team in system["teamNames"][0:1]:
                requestedSystemGroups[team].append(system["systemName"])

    return requestedSystemGroups


if __name__ == "__main__":
    parser = ArgumentParser(description="Create system groups based on the divisions in your metadata.")
    parser.add_argument("--customer", type=str, required=True, help="Sigrid customer name.")
    parser.add_argument("--per", type=str, choices=["division", "team"], required=True)
    parser.add_argument("--sigridurl", type=str, default="https://sigrid-says.com")
    args = parser.parse_args()

    if not os.environ.get("SIGRID_CI_TOKEN"):
        print("Missing Sigrid API token in environment variable SIGRID_CI_TOKEN")
        sys.exit(1)

    requestedSystemGroups = gatherRequestedSystemGroups(args.per)

    groupResponse = callSigridAPI(f"/auth/api/system-groups/{args.customer}")
    portfolioGroupId = next(group["id"] for group in groupResponse["systemGroups"] if group["type"] == "PORTFOLIO")
    systemGroupNames = [group["name"] for group in groupResponse["systemGroups"] if group["type"] == "SUBGROUP"]
    systemIds = {group["name"]: group["id"] for group in groupResponse["systemGroups"] if group["type"] == "SYSTEM"}

    missing = [name for name in requestedSystemGroups if not normalizeSystemGroupName(name) in systemGroupNames]

    if len(missing) == 0:
        print(f"All {args.per}s already have a matching system group")
        sys.exit(0)

    print("\nThe following system groups will be created based on divisions:\n")
    for name in sorted(missing):
        print(f"    - {name}")
        for system in sorted(requestedSystemGroups[name]):
            print(f"        - {system} (ID {systemIds[system]})")

        if input("    \nAre you sure you want to create this group? (Y/N)\n").lower().startswith("y"):
            systemGroupId = createSystemGroup(portfolioGroupId, name)
            for system in sorted(requestedSystemGroups[name]):
                registerSystem(systemGroupId, systemIds[system])
    print("")
