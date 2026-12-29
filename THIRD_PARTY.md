# Third-party notices and provenance

Copyright © 2026 Paul Smits. [ACSL 1.4](LICENSE) covers the original code and documentation of Shelf2Pocket. It grants no rights to external services, client credentials or third-party materials.

## Dependencies

| Component | License and purpose |
| --- | --- |
| [Requests](https://pypi.org/project/requests/) | Apache-2.0. HTTP client installed separately. |
| [lxml](https://lxml.de/) | BSD license. Parses XML and EPUB metadata. Installed separately. |
| [Python](https://docs.python.org/3/license.html) | The host supplies the interpreter and standard library. |
| [actions/checkout](https://github.com/actions/checkout) and [actions/setup-python](https://github.com/actions/setup-python) | The optional test workflow references these actions. Their code is not bundled. |

This source distribution does not bundle these dependencies. If you distribute a container, executable or prebuilt environment, check the license and notice requirements of all included components and transitive dependencies.

## References and interoperability

- The [PocketBook Cloud API](https://cloud.pocketbook.digital/api.php) documents authentication, inventory and uploads. The multipart file identifier follows the format used by the PocketBook web client. The Python implementation uses the standard library. No PocketBook JavaScript bundle or SDK is included.
- [micronull/pocketbook-cloud-sync](https://github.com/micronull/pocketbook-cloud-sync) is a separate Go application for downloading cloud books, licensed under [GPLv3](https://github.com/micronull/pocketbook-cloud-sync/blob/master/LICENSE). Its README was the source of the example client settings used during prototyping. This release does not include or fetch those values. It does not import, invoke or bundle that program. See [API access](docs/API-ACCESS.md).
- The [pocketbook-cloud-skill project description](https://github.com/LTDigor/pocketbook-cloud-skill) and a [MobileRead community discussion](https://www.mobileread.com/forums/showthread.php?t=373958) were consulted during initial research. No plugin or source code from those projects is included.
- AI tools assisted in creating the scripts and documentation.

PocketBook operates independently of this project. No endorsement or official partnership is claimed.
