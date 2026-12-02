---
title: Standard library
description: Live Protos library source and separately published D064 API data.
---

# Standard library

**Current source:** [Browse the Standard Library](/docs/live/?family=library).
The live reader follows `protos/lib` on the development `main` branch,
resolves it to an exact immutable commit, and shows that commit for each file.
New source modules require no website rebuild.

## Published API model (D064)

The [published API reference](/reference/standard-library/api/) and its
[D064 JSON](/api/live/docs/d064) are read by the website service from the
independently published GHCR OCI artifact. The service verifies the exact
manifest and content SHA-256 digests and shows the publication's
`sourceRevision` provenance on every API page.

**The active D064 publication may lag `main`.** It must not be called the
current-main API when the returned `publication.sourceRevision` does not
match the commit shown by the [live source catalog](/docs/live/?family=library).
An absent or lagging D064 publication does not change the authoritative
Protos source or the specification.

For normative language behavior, open the
[language specification](/docs/live/?family=spec).
