# Changelog

Both releases are published from this repository by tag (`v*`) through PyPI's trusted publisher.

## 0.1.2

- **Follows `docket-sdk` 0.2.0.** The dependency was pinned to `<0.2`, which made a pip install of
  this package beside `docket-server` 0.9+ resolve the old SDK and an older server. It now requires
  `docket-sdk>=0.2.0,<0.3`; the 34 tests pass against 0.2.0.

## 0.1.1

Metadata only — no code change. The 0.1.0 uploads carried no project links, so an installer
landing on PyPI had no path back to the source, the issues, or the docs. Added `[project.urls]`,
classifiers, keywords, and this file.

## 0.1.0

First public release. Eval harness that produces the evidence the gate accepts: content-addressed dataset, pinned harness, regression gate.
