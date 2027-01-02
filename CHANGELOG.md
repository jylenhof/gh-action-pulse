# Changelog

## [1.6.3](https://github.com/jylenhof/gh-action-pulse/compare/v1.6.2...v1.6.3) (2027-01-02)


### Miscellaneous Chores

* add cooldown option to uv config ([a59d7ca](https://github.com/jylenhof/gh-action-pulse/commit/a59d7cade3a7a67e8565eb55305e62b09ce22f5a))
* add mise branching to commit-checks ([72ff74c](https://github.com/jylenhof/gh-action-pulse/commit/72ff74cb3f159711e9f0894da3afdc8b01d43106))
* add more mise branching to commit-checks ([3c2f171](https://github.com/jylenhof/gh-action-pulse/commit/3c2f171a5e5dedc4bfc125b4e86b8e64b74b9114))
* **deps:** bump https://github.com/commit-check/commit-check from v2.28.0 to 2.29.0 ([#533](https://github.com/jylenhof/gh-action-pulse/issues/533)) ([7b91e68](https://github.com/jylenhof/gh-action-pulse/commit/7b91e68cc590c8927cce17223584a4a520cb5cdd))
* **deps:** bump jdx/mise-action from 5.6.2 to 5.7.0 in the deps-external group ([#536](https://github.com/jylenhof/gh-action-pulse/issues/536)) ([57c049b](https://github.com/jylenhof/gh-action-pulse/commit/57c049b8e0e548be19170d2be6adeb76990d6f44))
* **deps:** bump the deps-external group with 2 updates ([#532](https://github.com/jylenhof/gh-action-pulse/issues/532)) ([df64e25](https://github.com/jylenhof/gh-action-pulse/commit/df64e253aca635566ab32511e9de8a642b7fd004))
* **deps:** update GitHub Actions ([#547](https://github.com/jylenhof/gh-action-pulse/issues/547)) ([10c1edd](https://github.com/jylenhof/gh-action-pulse/commit/10c1edd9456450d376bf616b46ec4259c999d3ee))
* **deps:** update mise tools ([#542](https://github.com/jylenhof/gh-action-pulse/issues/542)) ([50ad596](https://github.com/jylenhof/gh-action-pulse/commit/50ad596466410a28948b59e7daac35502b67dfe8))
* **deps:** update mise tools ([#546](https://github.com/jylenhof/gh-action-pulse/issues/546)) ([65229b1](https://github.com/jylenhof/gh-action-pulse/commit/65229b1672cbb0ef15c2dc9401b65194d3c8ae83))
* make mise configuration work with uv ([#545](https://github.com/jylenhof/gh-action-pulse/issues/545)) ([c7beb2d](https://github.com/jylenhof/gh-action-pulse/commit/c7beb2d5b55502198fa449ce82233029332b25d4))
* update GitHub Actions references ([#534](https://github.com/jylenhof/gh-action-pulse/issues/534)) ([e91df1a](https://github.com/jylenhof/gh-action-pulse/commit/e91df1a0c7abfe0af7a7b4dca1314e54a9ebcfbb))
* update mise configuration and add mise-upgrade workflow ([#541](https://github.com/jylenhof/gh-action-pulse/issues/541)) ([986def0](https://github.com/jylenhof/gh-action-pulse/commit/986def04ab0ce82d3cc032428b546324ecead3a1))


### Continuous Integration

* harden workflow alerts and rename jactionlint to arbitre ([#537](https://github.com/jylenhof/gh-action-pulse/issues/537)) ([1dce68f](https://github.com/jylenhof/gh-action-pulse/commit/1dce68ff3f65a66f02da9a04f0245bafdb1db73a))

## [1.6.2](https://github.com/jylenhof/gh-action-pulse/compare/v1.6.1...v1.6.2) (2026-12-28)


### Bug Fixes

* **ci:** load release-please config so chore commits release a patch ([#530](https://github.com/jylenhof/gh-action-pulse/issues/530)) ([8fa57c4](https://github.com/jylenhof/gh-action-pulse/commit/8fa57c4b8b9f0181bbcbb8968c8168c5b65076af))


### Miscellaneous Chores

* **pylint:** use auto-detected job count ([26cfbde](https://github.com/jylenhof/gh-action-pulse/commit/26cfbde49e31c775659befa93ee1cd0d8f11c1a9))

## [1.6.1](https://github.com/jylenhof/gh-action-pulse/compare/v1.6.0...v1.6.1) (2026-12-25)


### Miscellaneous Chores

* release 1.6.1 ([8f672e6](https://github.com/jylenhof/gh-action-pulse/commit/8f672e67c7b0bcefe00fc7bf5ef984b0fd9e8363))

## [1.6.0](https://github.com/jylenhof/gh-action-pulse/compare/v1.5.4...v1.6.0) (2026-12-23)


### Features

* migrate to githubkit and parallelize GitHub API lookups ([#517](https://github.com/jylenhof/gh-action-pulse/issues/517)) ([5476a0a](https://github.com/jylenhof/gh-action-pulse/commit/5476a0aa82e8c7bb0f0d41bc6e3e17d68d1ed5c3))

## [1.5.4](https://github.com/jylenhof/gh-action-pulse/compare/v1.5.3...v1.5.4) (2026-10-10)


### Documentation

* add AI agent instructions for mise-managed tooling ([#289](https://github.com/jylenhof/gh-action-pulse/issues/289)) ([960dea3](https://github.com/jylenhof/gh-action-pulse/commit/960dea39d1f7246907b83f76aa3a78cac93016d8))

## [1.5.3](https://github.com/jylenhof/gh-action-pulse/compare/v1.5.2...v1.5.3) (2026-09-26)


### Bug Fixes

* **actions:** prefer containing tag and default branch for bare SHA pins ([#261](https://github.com/jylenhof/gh-action-pulse/issues/261)) ([#262](https://github.com/jylenhof/gh-action-pulse/issues/262)) ([c1acb21](https://github.com/jylenhof/gh-action-pulse/commit/c1acb2111dc5f38105c4683a46f3702f0d6bbaa4))

## [1.5.2](https://github.com/jylenhof/gh-action-pulse/compare/v1.5.1...v1.5.2) (2026-09-26)


### Bug Fixes

* **actions:** handle quoted uses, missing repos & branch SHA lookup ([#258](https://github.com/jylenhof/gh-action-pulse/issues/258)) ([#259](https://github.com/jylenhof/gh-action-pulse/issues/259)) ([b4c4c56](https://github.com/jylenhof/gh-action-pulse/commit/b4c4c56f1a02d2da07e583ea28bbb2ab0db8493c))

## [1.5.1](https://github.com/jylenhof/gh-action-pulse/compare/v1.5.0...v1.5.1) (2026-09-25)


### Bug Fixes

* **actions:** degrade gracefully when no SemVer tag is usable ([#256](https://github.com/jylenhof/gh-action-pulse/issues/256)) ([1dca47a](https://github.com/jylenhof/gh-action-pulse/commit/1dca47a81adce2047da28ba95cf90985df7a8a86))


### Performance Improvements

* **actions:** avoid redundant commit fetch & update codeql-action ([#254](https://github.com/jylenhof/gh-action-pulse/issues/254)) ([4f54306](https://github.com/jylenhof/gh-action-pulse/commit/4f543065e99808d5816a831acd276cd2214f79b4))

## [1.5.0](https://github.com/jylenhof/gh-action-pulse/compare/v1.4.1...v1.5.0) (2026-09-21)


### Features

* **constants:** bump default mage age ([#247](https://github.com/jylenhof/gh-action-pulse/issues/247)) ([3207f39](https://github.com/jylenhof/gh-action-pulse/commit/3207f39923aa03ebeb8ba1d51250d6ff174b999d))


### Documentation

* add GitHub Actions policy and scheduled PR recipes ([#243](https://github.com/jylenhof/gh-action-pulse/issues/243)) ([075e8e1](https://github.com/jylenhof/gh-action-pulse/commit/075e8e1c6323fd4fa87f090e8f8a939515fafb99))

## [1.4.1](https://github.com/jylenhof/gh-action-pulse/compare/v1.4.0...v1.4.1) (2026-09-19)


### Performance Improvements

* **github:** override from default 30 to 100 results request to boost ([#241](https://github.com/jylenhof/gh-action-pulse/issues/241)) ([0a4699a](https://github.com/jylenhof/gh-action-pulse/commit/0a4699ad0d67f3c10809d923cc5725c0ee11a9b2))

## [1.4.0](https://github.com/jylenhof/gh-action-pulse/compare/v1.3.0...v1.4.0) (2026-08-22)


### Features

* honor per-line override hints on uses lines ([#173](https://github.com/jylenhof/gh-action-pulse/issues/173)) ([5e33374](https://github.com/jylenhof/gh-action-pulse/commit/5e33374082179246d88f9a5f1a184272cbcb724c))

## [1.3.0](https://github.com/jylenhof/gh-action-pulse/compare/v1.2.0...v1.3.0) (2026-08-21)


### Features

* honor per-line ignore hints on uses lines ([#171](https://github.com/jylenhof/gh-action-pulse/issues/171)) ([fd5a0ca](https://github.com/jylenhof/gh-action-pulse/commit/fd5a0ca0e2c2f0156e2b2f8c230fa3e41f43e47c))

## [1.2.0](https://github.com/jylenhof/gh-action-pulse/compare/v1.1.0...v1.2.0) (2026-08-16)


### Features

* preserve extra trailing comments on uses lines ([#153](https://github.com/jylenhof/gh-action-pulse/issues/153)) ([2562dd6](https://github.com/jylenhof/gh-action-pulse/commit/2562dd6531bf33b1e8886d297556aa33c735b75c))


### Bug Fixes

* prefer SemVer tag comments when a branch tip matches the tag ([63be62d](https://github.com/jylenhof/gh-action-pulse/commit/63be62dffefd38c8a244660be03a21b5a2be7c5e))
* Prefer tag annotation when a branch tip matches a SemVer tag ([#156](https://github.com/jylenhof/gh-action-pulse/issues/156)) ([63be62d](https://github.com/jylenhof/gh-action-pulse/commit/63be62dffefd38c8a244660be03a21b5a2be7c5e))

## [1.1.0](https://github.com/jylenhof/gh-action-pulse/compare/v1.0.0...v1.1.0) (2026-08-01)


### Features

* add Rich progress, phase status, and run summaries to the CLI ([#110](https://github.com/jylenhof/gh-action-pulse/issues/110)) ([4fe1476](https://github.com/jylenhof/gh-action-pulse/commit/4fe1476148d0c1bd96489e4c89aba01ea58de628))


### Bug Fixes

* update mise-update-tool version containing github mentions sanitize ([76443f9](https://github.com/jylenhof/gh-action-pulse/commit/76443f98b2c812e08dc256863ec00c3262d91378))

## [1.0.0](https://github.com/jylenhof/gh-action-pulse/compare/v0.5.2...v1.0.0) (2026-07-15)


### ⚠ BREAKING CHANGES

* **logic:** Never downgrade action version ([#66](https://github.com/jylenhof/gh-action-pulse/issues/66))

### Bug Fixes

* **logic:** Never downgrade action version ([#66](https://github.com/jylenhof/gh-action-pulse/issues/66)) ([a930c38](https://github.com/jylenhof/gh-action-pulse/commit/a930c389e001a88f745a3fabcecbb75f2fbefea4))

## [0.5.2](https://github.com/jylenhof/gh-action-pulse/compare/v0.5.1...v0.5.2) (2026-07-15)


### Bug Fixes

* **display:** skip no-op action updates when recommended matches actual ([#63](https://github.com/jylenhof/gh-action-pulse/issues/63)) ([ea848ab](https://github.com/jylenhof/gh-action-pulse/commit/ea848ab87796a04f403008739850787d9ded4711))

## [0.5.1](https://github.com/jylenhof/gh-action-pulse/compare/v0.5.0...v0.5.1) (2026-07-11)


### Bug Fixes

* **rules:** respect rules ([#52](https://github.com/jylenhof/gh-action-pulse/issues/52)) ([4eff625](https://github.com/jylenhof/gh-action-pulse/commit/4eff625f27f4991ef5168a24f6cc30ccb9e9b99d))

## [0.5.0](https://github.com/jylenhof/gh-action-pulse/compare/v0.4.0...v0.5.0) (2026-07-10)


### Features

* enhance exit code and fix main.py coverage ([#50](https://github.com/jylenhof/gh-action-pulse/issues/50)) ([89f37ce](https://github.com/jylenhof/gh-action-pulse/commit/89f37ce196941682c6ef3f6bb2e6e50310360806))

## [0.4.0](https://github.com/jylenhof/gh-action-pulse/compare/v0.3.1...v0.4.0) (2026-07-10)


### Features

* add recursive minimum Node.js version check ([#48](https://github.com/jylenhof/gh-action-pulse/issues/48)) ([47bbcb1](https://github.com/jylenhof/gh-action-pulse/commit/47bbcb1e35b77aae800806f5945eeddb16ee8e62))

## [0.3.1](https://github.com/jylenhof/gh-action-pulse/compare/v0.3.0...v0.3.1) (2026-07-07)


### Documentation

* update README.md and CONTRIBUTING.md ([#46](https://github.com/jylenhof/gh-action-pulse/issues/46)) ([295f4ab](https://github.com/jylenhof/gh-action-pulse/commit/295f4ab2c7ba7f94ad43fe013cb13b69a26ffc00))

## [0.3.0](https://github.com/jylenhof/gh-action-pulse/compare/v0.2.0...v0.3.0) (2026-07-06)


### Features

* add --version CLI option ([#41](https://github.com/jylenhof/gh-action-pulse/issues/41)) ([4be3095](https://github.com/jylenhof/gh-action-pulse/commit/4be309554af0a6643a3b17ecab5546cc842b49f6))
* archive repo detection ([#37](https://github.com/jylenhof/gh-action-pulse/issues/37)) ([4a65815](https://github.com/jylenhof/gh-action-pulse/commit/4a658159b4dbdce95772b9af89b691d14281fa29))
* update action references when GitHub redirects the repository name ([#40](https://github.com/jylenhof/gh-action-pulse/issues/40)) ([5b42eff](https://github.com/jylenhof/gh-action-pulse/commit/5b42effc2af9ed4a98a690c5510fd85353293561))


### Bug Fixes

* sha branch recommendation ([#39](https://github.com/jylenhof/gh-action-pulse/issues/39)) ([aae06bf](https://github.com/jylenhof/gh-action-pulse/commit/aae06bf4a688e9ec298f802563c57794628ef67b))

## [0.2.0](https://github.com/jylenhof/gh-action-pulse/compare/v0.1.1...v0.2.0) (2026-07-02)


### Features

* Add --max-days CLI check for stale upstream action tags. ([#31](https://github.com/jylenhof/gh-action-pulse/issues/31)) ([711c0b7](https://github.com/jylenhof/gh-action-pulse/commit/711c0b7701c024b75767bc2e253258e6a05cb39f))

## [0.1.0](https://github.com/jylenhof/gh-action-pulse/compare/v0.0.13...v0.1.0) (2026-06-17)


### Features

* add min_days CLI flag ([#19](https://github.com/jylenhof/gh-action-pulse/issues/19)) ([c76cd4f](https://github.com/jylenhof/gh-action-pulse/commit/c76cd4f559e69e946a5ba3eecaf5e9b8910993eb))


### Bug Fixes

* **ci:** 2nd tentative fix release please of workflow ([#24](https://github.com/jylenhof/gh-action-pulse/issues/24)) ([7774b11](https://github.com/jylenhof/gh-action-pulse/commit/7774b11feafff45c195383e8b786973268538a93))
* **ci:** 3rd tentative fix release please of workflow ([#25](https://github.com/jylenhof/gh-action-pulse/issues/25)) ([72a557e](https://github.com/jylenhof/gh-action-pulse/commit/72a557e85b1bdc67756814931ccdf4906e7744db))
* **ci:** 4th tentative fix release please of workflow ([#26](https://github.com/jylenhof/gh-action-pulse/issues/26)) ([b7586a5](https://github.com/jylenhof/gh-action-pulse/commit/b7586a5eed6b463612cc98c9649f728509a4352d))
* **ci:** relax config of commit-check for release_please and dependabot type branches ([#28](https://github.com/jylenhof/gh-action-pulse/issues/28)) ([e16f2e4](https://github.com/jylenhof/gh-action-pulse/commit/e16f2e45479888d3e423313dff815b0b74b9e297))
* **ci:** tentative fix release please of workflow ([#23](https://github.com/jylenhof/gh-action-pulse/issues/23)) ([d3d9ca3](https://github.com/jylenhof/gh-action-pulse/commit/d3d9ca387f43ffea5fdd1ee15e1fcc2633c046ad))
