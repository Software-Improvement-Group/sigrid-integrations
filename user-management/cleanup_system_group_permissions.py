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
import sys
import urllib.request
from argparse import ArgumentParser
from collections import defaultdict
from typing import Any

ROLE_RANK = {"VIEWER": 1, "CONTRIBUTOR": 2, "OWNER": 3}


def callSigridAPI(path: str, method: str = "GET", body: Any = None) -> Any:
    if body is not None:
        body = json.dumps(body).encode("utf8")

    request = urllib.request.Request(f"{args.sigridurl}/rest{path}", body, method=method)
    request.add_header("Accept", "application/json")
    if body is not None:
        request.add_header("Content-Type", "application/json")
    request.add_header("Authorization", f"Bearer {os.environ['SIGRID_CI_TOKEN']}".encode("utf8"))
    with urllib.request.urlopen(request) as response:
        content = response.read()
        return json.loads(content) if content else None


def asList(response: Any, key: str) -> list[dict]:
    return response if isinstance(response, list) else response[key]


def rank(role: str) -> int:
    return ROLE_RANK[role]


def fetchSystemGroups() -> dict[str, dict]:
    response = callSigridAPI(f"/auth/api/system-groups/{args.customer}")
    return {group["id"]: group for group in response["systemGroups"]}


def fetchUserGroupMembers() -> dict[str, set[str]]:
    response = callSigridAPI(f"/auth/api/user-management/{args.customer}/groups")
    return {group["id"]: set(group["users"]) for group in asList(response, "groups")}


def fetchNames() -> dict[str, str]:
    users = asList(callSigridAPI(f"/auth/api/user-management/{args.customer}/users"), "users")
    names = {user["id"]: f"{user['firstName']} {user['lastName']} <{user['email']}>" for user in users}

    groups = asList(callSigridAPI(f"/auth/api/user-management/{args.customer}/groups"), "groups")
    names.update({group["id"]: f"user group '{group['name']}'" for group in groups})
    return names


def findScopeGroup(groups: dict[str, dict], idOrName: str) -> dict:
    for group in groups.values():
        if idOrName in (group["id"], group["name"]):
            return group
    sys.exit(f"No system group found with ID or name '{idOrName}'. Note that the Display Name doesn't work for this script.")


def systemsBelow(groups: dict[str, dict], root: dict) -> list[dict]:
    if root["type"] == "SYSTEM":
        return [root]
    children = [group for group in groups.values() if group["parentId"] == root["id"]]
    return [system for child in children for system in systemsBelow(groups, child)]


def ancestorsOf(groups: dict[str, dict], group: dict) -> list[dict]:
    ancestors = []
    while group["parentId"]:
        group = groups[group["parentId"]]
        ancestors.append(group)
    return ancestors


def highestRoleOfUser(userId: str, node: dict, members: dict[str, set[str]]) -> int:
    """Highest role the user gets on this node, directly or through a user group. 0 if none."""
    direct = [rank(grant["role"]) for grant in node["users"] if grant["id"] == userId]
    viaGroup = [rank(grant["role"]) for grant in node["userGroups"] if userId in members.get(grant["id"], set())]
    return max(direct + viaGroup, default=0)


def highestRoleOfUserGroup(userGroupId: str, node: dict) -> int:
    return max((rank(grant["role"]) for grant in node["userGroups"] if grant["id"] == userGroupId), default=0)


def redundantUsers(system: dict, ancestors: list[dict], members: dict[str, set[str]]) -> list[dict]:
    """Direct user grants on the system that are already covered by an equal or higher role elsewhere."""
    redundant = []
    for grant in system["users"]:
        # Own node: only user group grants count, the direct grant is the one being judged.
        ownViaGroup = highestRoleOfUser(grant["id"], {"users": [], "userGroups": system["userGroups"]}, members)
        inherited = max((highestRoleOfUser(grant["id"], node, members) for node in ancestors), default=0)
        if max(ownViaGroup, inherited) >= rank(grant["role"]):
            redundant.append(grant)
    return redundant


def redundantUserGroups(system: dict, ancestors: list[dict]) -> list[dict]:
    """Direct user group grants on the system that are already covered by an equal or higher role above."""
    return [
        grant for grant in system["userGroups"]
        if max((highestRoleOfUserGroup(grant["id"], node) for node in ancestors), default=0) >= rank(grant["role"])
    ]


def planRemovals(groups: dict[str, dict], system: dict, mode: str, members: dict[str, set[str]]) -> dict[str, list[dict]]:
    if mode == "all":
        return {"users": system["users"], "userGroups": system["userGroups"]}

    ancestors = ancestorsOf(groups, system)
    return {
        "users": redundantUsers(system, ancestors, members),
        "userGroups": redundantUserGroups(system, ancestors),
    }


def describeGrant(grant: dict, names: dict[str, str]) -> str:
    return f"{names.get(grant['id'], grant['id'])} ({grant['role']})"


def applyRemovals(system: dict, removals: dict[str, list[dict]]) -> None:
    base = f"/auth/api/system-groups/{args.customer}/{system['id']}/permissions"
    if removals["users"]:
        callSigridAPI(f"{base}/users:batch-delete", "POST", [grant["id"] for grant in removals["users"]])
    if removals["userGroups"]:
        callSigridAPI(f"{base}/user-groups:batch-delete", "POST", [grant["id"] for grant in removals["userGroups"]])


def groupByParent(plans: list[tuple[dict, dict]]) -> dict[str, list[tuple[dict, dict]]]:
    plansPerGroup = defaultdict(list)
    for system, removals in plans:
        plansPerGroup[system["parentId"]].append((system, removals))
    return plansPerGroup


def confirmed(question: str) -> bool:
    return input(question).lower().startswith("y")


if __name__ == "__main__":
    parser = ArgumentParser(
        description="Clean up the permissions that are granted directly on systems (the lowest level of the system group tree).")
    parser.add_argument("--customer", type=str, required=True, help="Sigrid customer name.")
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--group", type=str, help="ID or technical name of the system group to clean up.")
    scope.add_argument("--portfolio", action="store_true", help="Clean up the entire portfolio.")
    parser.add_argument("--mode", type=str, choices=["all", "redundant"], required=True,
                        help="all: remove every permission granted directly on a system. "
                             "redundant: only remove permissions that are already covered by an equal or higher "
                             "role through a user group or a higher level in the tree.")
    parser.add_argument("--dry-run", action="store_true", help="Only list the changes, do not make them.")
    parser.add_argument("--sigridurl", type=str, default="https://sigrid-says.com")
    args = parser.parse_args()

    if not os.environ.get("SIGRID_CI_TOKEN"):
        print("Missing Sigrid API token in environment variable SIGRID_CI_TOKEN")
        sys.exit(1)

    systemGroups = fetchSystemGroups()
    root = next(g for g in systemGroups.values() if g["type"] == "PORTFOLIO") if args.portfolio \
        else findScopeGroup(systemGroups, args.group)
    userGroupMembers = fetchUserGroupMembers()
    names = fetchNames()

    plans = [(system, planRemovals(systemGroups, system, args.mode, userGroupMembers))
             for system in sorted(systemsBelow(systemGroups, root), key=lambda s: s["name"])]
    plans = [(system, removals) for system, removals in plans if removals["users"] or removals["userGroups"]]

    if not plans:
        print("No permissions to remove")
        sys.exit(0)

    plansPerGroup = groupByParent(plans)

    print(f"\nThe following permissions will be removed{' (dry run)' if args.dry_run else ''}:")
    for parentId, groupPlans in sorted(plansPerGroup.items(), key=lambda item: systemGroups[item[0]]["displayName"]):
        parent = systemGroups[parentId]
        print(f"\nSystem group: {parent['displayName']} (ID {parent['id']})")
        for system, removals in groupPlans:
            print(f"    System: {system['displayName']} (ID {system['id']})")
            for grant in removals["userGroups"] + removals["users"]:
                print(f"        Remove: {describeGrant(grant, names)}")

        if args.dry_run:
            continue
        if confirmed("\nAre you sure you want to remove these permissions from all systems in this system group? (Y/N)\n"):
            for system, removals in groupPlans:
                applyRemovals(system, removals)
    print("")
