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
