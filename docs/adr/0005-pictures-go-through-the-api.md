# 0005. Pictures are uploaded through the API

Status: proposed, 2026-12-19

## Decision

Phones send a picture to `PUT /api/v1/media/uploads/{id}`, and the API stores it. The architecture has
phones upload straight to S3 with a signed link, and the worker clean the file afterwards.

## Why

A delivery photo holds the place it was taken inside the file, and the plan says that must never be
stored. Through the API, the picture is redrawn before it is stored, so no copy with hidden data ever
exists. A delivery can also be accepted in the same moment, because its proof is known to be good.

The phone chooses the id. Sending the same picture again after a lost reply changes nothing, which
the rider's offline queue depends on.

Pictures are small: the phone shrinks them to about 500 KB, and the API refuses more than 10 MB. If
the API ever struggles with them, signed uploads can be added without changing the rest.

Reading is as planned: product photos are public, and private pictures open through a signed link
that lasts five minutes, with every look written to the audit log.
