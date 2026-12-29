# Changelog

## [0.6.0](https://github.com/bedrock-python/clientwright/compare/clientwright-v0.5.3...clientwright-v0.6.0) (2026-12-29)


### Features

* support Python 3.15 ([#116](https://github.com/bedrock-python/clientwright/issues/116)) ([ecc0e02](https://github.com/bedrock-python/clientwright/commit/ecc0e02682271a7501b8b180d3c5804f2bc720ea))

## [0.5.3](https://github.com/bedrock-python/clientwright/compare/clientwright-v0.5.2...clientwright-v0.5.3) (2026-12-24)


### Bug Fixes

* end the wait for a per-host slot at the total deadline ([#107](https://github.com/bedrock-python/clientwright/issues/107)) ([40bfa25](https://github.com/bedrock-python/clientwright/commit/40bfa25b45475f7af1700c5d9380844029fbf85c))
* ignore a Retry-After value with digits outside ASCII ([#111](https://github.com/bedrock-python/clientwright/issues/111)) ([18c68a8](https://github.com/bedrock-python/clientwright/commit/18c68a874733d4b64a8b6c916a4fe3c5a88c8397))
* ignore circuit results from calls admitted before a state change ([#108](https://github.com/bedrock-python/clientwright/issues/108)) ([db721d9](https://github.com/bedrock-python/clientwright/commit/db721d9ff176540d8c7677eada4b3d6b40e40c43))
* keep the cookies a redirect hop sets ([#106](https://github.com/bedrock-python/clientwright/issues/106)) ([0b5ca46](https://github.com/bedrock-python/clientwright/commit/0b5ca460c4f8f865030b7b1aeb2f0762fea0fd1e))
* keep the per-call flag, Retry-After cap and total deadline in delegated retries ([#109](https://github.com/bedrock-python/clientwright/issues/109)) ([51a94a4](https://github.com/bedrock-python/clientwright/commit/51a94a48e96dc5eb1780e390dc7c7981cf8c6a32))
* raise the error of a failing request body in the httpx adapters ([#110](https://github.com/bedrock-python/clientwright/issues/110)) ([1bf7c8f](https://github.com/bedrock-python/clientwright/commit/1bf7c8fd62d581c77fb8b8018b06c630155ea043))
* send a file body again after a 307 or 308 redirect ([#105](https://github.com/bedrock-python/clientwright/issues/105)) ([3e3e3c1](https://github.com/bedrock-python/clientwright/commit/3e3e3c1d150f7564afe28eb6fb29d89d10e0bdff))

## [0.5.2](https://github.com/bedrock-python/clientwright/compare/clientwright-v0.5.1...clientwright-v0.5.2) (2026-12-24)


### Bug Fixes

* return the connection to the pool when a redirect ends in an error ([#102](https://github.com/bedrock-python/clientwright/issues/102)) ([8cd3d97](https://github.com/bedrock-python/clientwright/commit/8cd3d97f026e917624b06e3279c0addee68a2c54))
* strip credentials on a cross-origin redirect in the urllib3 adapter ([#103](https://github.com/bedrock-python/clientwright/issues/103)) ([4b1f0c4](https://github.com/bedrock-python/clientwright/commit/4b1f0c4d22b0dfdb1d835c85ed32da522c4bb500))

## [0.5.1](https://github.com/bedrock-python/clientwright/compare/clientwright-v0.5.0...clientwright-v0.5.1) (2026-10-16)


### Performance Improvements

* import clientwright and capabilities_matrix() without loading asyncio ([#63](https://github.com/bedrock-python/clientwright/issues/63)) ([02a2827](https://github.com/bedrock-python/clientwright/commit/02a282774e89e8aad969a28f03235447dddbd998)), closes [#62](https://github.com/bedrock-python/clientwright/issues/62)

## [0.5.0](https://github.com/bedrock-python/clientwright/compare/clientwright-v0.4.1...clientwright-v0.5.0) (2026-09-15)


### Features

* clientwright.contrib.servicewright behind a [servicewright] extra ([777c5f3](https://github.com/bedrock-python/clientwright/commit/777c5f3d0fb3cf35f2c3d08ede87058fa022b4f2)), closes [#41](https://github.com/bedrock-python/clientwright/issues/41)

## [0.4.1](https://github.com/bedrock-python/clientwright/compare/clientwright-v0.4.0...clientwright-v0.4.1) (2026-09-14)


### Bug Fixes

* client_config_from_settings passes a BaseClientSettings through to to_config ([fc3af5e](https://github.com/bedrock-python/clientwright/commit/fc3af5e21821c8c506f10c43733aa4d66c563c39)), closes [#38](https://github.com/bedrock-python/clientwright/issues/38)

## [0.4.0](https://github.com/bedrock-python/clientwright/compare/clientwright-v0.3.0...clientwright-v0.4.0) (2026-09-14)


### Features

* component= and client_type= on ClientwrightProvider, and the circuit-state gauge on its runtime ([0ac6cdf](https://github.com/bedrock-python/clientwright/commit/0ac6cdfd179e1e5bd57ba3d4a49c95892cf6d844)), closes [#35](https://github.com/bedrock-python/clientwright/issues/35)

## [0.3.0](https://github.com/bedrock-python/clientwright/compare/clientwright-v0.2.2...clientwright-v0.3.0) (2026-09-14)


### Features

* pydantic settings models for ClientConfig behind the settings extra ([3c5006f](https://github.com/bedrock-python/clientwright/commit/3c5006f3b61e50266d6f266ea1e997dbc80d5535))

## [0.2.2](https://github.com/bedrock-python/clientwright/compare/clientwright-v0.2.1...clientwright-v0.2.2) (2026-09-06)


### Bug Fixes

* bound the response body by the total on the httpx family ([#28](https://github.com/bedrock-python/clientwright/issues/28)) ([5767b89](https://github.com/bedrock-python/clientwright/commit/5767b891595c7385887ecb40f2bdbf01ee615977)), closes [#25](https://github.com/bedrock-python/clientwright/issues/25)
* give the attempt ceiling its own retryable kind and adapter error ([#26](https://github.com/bedrock-python/clientwright/issues/26)) ([e36beeb](https://github.com/bedrock-python/clientwright/commit/e36beeba169355cb7b94a1484c032a77a12995b6)), closes [#24](https://github.com/bedrock-python/clientwright/issues/24)

## [0.2.1](https://github.com/bedrock-python/clientwright/compare/clientwright-v0.2.0...clientwright-v0.2.1) (2026-09-06)


### Bug Fixes

* retry gating, native override reporting and connection metrics ([#21](https://github.com/bedrock-python/clientwright/issues/21)) ([b82e2dd](https://github.com/bedrock-python/clientwright/commit/b82e2dd886fd049f1f5d4ae8c169bdabe599d585))

## [0.2.0](https://github.com/bedrock-python/clientwright/compare/clientwright-v0.1.0...clientwright-v0.2.0) (2026-08-14)


### ⚠ BREAKING CHANGES

* add url_masker seam for value-level PII masking, drop dead sensitive_headers knob

### Features

* add url_masker seam for value-level PII masking, drop dead sensitive_headers knob ([90f74fb](https://github.com/bedrock-python/clientwright/commit/90f74fbecaafb77b2405c4d06804e3d7dad91b34))

## 0.1.0 (2026-08-14)


### Features

* initial release ([14d4ee6](https://github.com/bedrock-python/clientwright/commit/14d4ee6eba85e6bfb5445b75393891f45cd9878d))

## Changelog

All notable changes to this project are documented in this file.

This file is generated by [Release Please](https://github.com/googleapis/release-please)
from [Conventional Commits](https://www.conventionalcommits.org/) — do not edit it by hand.
The project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html); while the
version is `0.x`, minor releases may contain breaking changes.
