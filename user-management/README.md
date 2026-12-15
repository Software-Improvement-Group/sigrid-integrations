# Migrate your Sigrid metadata to system groups

Sigrid introduced [system groups](https://docs.sigrid-says.com/organization-integration/system-groups.html) 
in December 2026. Sigrid *also* has metadata fields for "division" and "team". The metadata fields are only used
to structure your dashboards, while system groups control which people are allowed to see and edit which systems.

SIG provides a migration script that you can use to automatically create system groups for all divisions in your
Sigrid portfolio. In more detail:

- Check all divisions in the portfolio.
- For each division, check if a system group already exists.
- If not, create the system group and add all system in the division to the system group.
- Systems *without* division metadata are not touched.

## Prerequisites

- You need Python 3.9+.
- You have a Sigrid authentication token as the environment variable `SIGRID_CI_TOKEN`.
- Your token has the rights to create system groups.

## Usage

    ./migrate_metadata_to_system_groups.py --customer mycompany --per [division | team]

The script will *always* ask you for permission before it will change anything.

### Clean up system group permissions

After you have created system groups and assigned people to
them, there can still be a list of people that have access rights on the individual systems. This script cleans up
those rights on the lowest level of the system group tree, which is the systems themselves. It can either:

- remove **all** permissions that are granted directly on a system, or
- (recommended) only remove the **redundant** permissions: those that are already covered by an equal or higher role
  from somewhere else.
  
    ./cleanup_system_group_permissions.py --customer mycompany (--group <id or name> | --portfolio) --mode [all | redundant] [--dry-run]

| Option | Description |
| --- | --- |
| `--customer` | Your Sigrid customer name. |
| `--group` | Clean up all systems below this system group. Use the ID or the technical name of the system group, not the display name. If the group is a system itself, only that system is cleaned up. |
| `--portfolio` | Clean up all systems in the portfolio. Use either `--group` or `--portfolio`. |
| `--mode all` | Remove every permission that is granted directly on a system. |
| `--mode redundant` | Only remove permissions that are already covered by an equal or higher role. |
| `--dry-run` | Only list what would be removed, without changing anything. |

We recommend that you first run the script with `--dry-run` to review the changes. For example:

    ./cleanup_system_group_permissions.py --customer mycompany --portfolio --mode redundant --dry-run

Without `--dry-run`, the script will *always* ask you for permission (Y/N) per system before it removes anything.

### What counts as redundant?

A role granted directly on a system is redundant if the same user (or user group) already gets an equal or higher role
(`VIEWER` < `CONTRIBUTOR` < `OWNER`) through another route:

- The user is part of a user group that has access to the same system.
- The user, or a user group they are part of, has access on a higher level (a subgroup or the portfolio). Roles
  apply to everything below the group they are granted on.
- For a user group: the same user group has an equal or higher role on a higher level.

Lower roles on a system than the user already inherits are *not* redundant and are never removed. Permissions on
subgroups and the portfolio are never touched, only permissions on systems.

## License

Copyright Software Improvement Group

    Licensed under the Apache License, Version 2.0 (the "License");
    you may not use this file except in compliance with the License.
    You may obtain a copy of the License at

        http://www.apache.org/licenses/LICENSE-2.0

    Unless required by applicable law or agreed to in writing, software
    distributed under the License is distributed on an "AS IS" BASIS,
    WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
    See the License for the specific language governing permissions and
    limitations under the License.
