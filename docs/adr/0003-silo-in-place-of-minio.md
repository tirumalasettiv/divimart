# 0003. Silo replaces MinIO on the laptop

Status: proposed, 2026-12-19

## Decision

The local stack runs `pgsty/silo`, pinned to a release, wherever the docs say MinIO. The service keeps
the name `minio`.

## Why

The MinIO project is archived and its official images can no longer be downloaded. Silo is a
maintained fork that keeps the same S3 API and settings. Staging and production use Amazon S3, so this
affects local development only, and any S3-compatible server could replace it.
