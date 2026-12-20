#!/bin/sh
# Storage buckets for development. Safe to run again. The `migrate` service adds the table rows.
set -eu

mcli alias set dev http://minio:9000 minioadmin minioadmin
mcli mb --ignore-existing dev/divimart-dev-media-public dev/divimart-dev-media-private dev/divimart-dev-exports
mcli anonymous set download dev/divimart-dev-media-public
