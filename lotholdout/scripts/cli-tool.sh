#!/usr/bin/env bash
# Print the path of the pinned Databricks CLI. Azure hosted agents run Linux x86_64.
set -euo pipefail
destination=$1
if command -v databricks >/dev/null && [[ "$(databricks version)" == "Databricks CLI v1.31.0" ]]; then
    command -v databricks
    exit 0
fi
if [[ "$(uname -s)-$(uname -m)" != Linux-x86_64 ]]; then
    echo 'Install Databricks CLI v1.31.0 on PATH for this platform.' >&2
    exit 1
fi
mkdir -p "$destination"
archive="$destination/databricks.zip"
curl --fail --silent --show-error --location --retry 2 --max-time 180 \
    https://github.com/databricks/cli/releases/download/v1.31.0/databricks_cli_1.31.0_linux_amd64.zip \
    --output "$archive"
echo "cc33ba2243521c1be27996134b83e2ec974de11d45221c91a5b8af2f7a1e9fcf  $archive" | sha256sum --check >&2
unzip -oq "$archive" databricks -d "$destination"
echo "$destination/databricks"
