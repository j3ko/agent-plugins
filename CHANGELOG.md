# Changelog

## [0.15.0](https://github.com/j3ko/agent-plugins/compare/v0.14.0...v0.15.0) (2026-12-21)


### Features

* **dev-team:** require reviewer evidence and verify it in orchestrate ([#111](https://github.com/j3ko/agent-plugins/issues/111)) ([55004ee](https://github.com/j3ko/agent-plugins/commit/55004eea8c26c9ec8d7df990c30c6bd5d5c611a2))
* **orchestrate:** add re-review selection and reviewer resume rules ([#112](https://github.com/j3ko/agent-plugins/issues/112)) ([2a94bdc](https://github.com/j3ko/agent-plugins/commit/2a94bdc00687315120142c049f22c5df33ec91ac))
* **orchestrate:** allow effort changes and inherit defaults on --resume ([#107](https://github.com/j3ko/agent-plugins/issues/107)) ([f191599](https://github.com/j3ko/agent-plugins/commit/f19159930d73d25b8ba328346fc0a28c157d2be3))

## [0.14.0](https://github.com/j3ko/agent-plugins/compare/v0.13.2...v0.14.0) (2026-12-09)


### Features

* **dev-team:** add Antigravity host support ([#100](https://github.com/j3ko/agent-plugins/issues/100)) ([e96a775](https://github.com/j3ko/agent-plugins/commit/e96a7755f8cb2390a8bac52989e97e98868cc1bc))


### Bug Fixes

* **release:** bump Antigravity plugin version in release-please ([#102](https://github.com/j3ko/agent-plugins/issues/102)) ([6b3c3c6](https://github.com/j3ko/agent-plugins/commit/6b3c3c6495136be0a1a2a62cb772975c8e705168))

## [0.13.2](https://github.com/j3ko/agent-plugins/compare/v0.13.1...v0.13.2) (2026-12-07)


### Bug Fixes

* **dev-team:** give every host and role one wait rule ([#96](https://github.com/j3ko/agent-plugins/issues/96)) ([90a7a15](https://github.com/j3ko/agent-plugins/commit/90a7a152c454ec366cf38367ae66ca2b81b721b1))

## [0.13.1](https://github.com/j3ko/agent-plugins/compare/v0.13.0...v0.13.1) (2026-12-03)


### Bug Fixes

* **orchestrate:** continue on a supporting edit; resume a blocked Codex role ([#93](https://github.com/j3ko/agent-plugins/issues/93)) ([9b01f18](https://github.com/j3ko/agent-plugins/commit/9b01f184b62702111240ab0aef45e6ce2992650c))

## [0.13.0](https://github.com/j3ko/agent-plugins/compare/v0.12.2...v0.13.0) (2026-12-02)


### Features

* **dev-team:** state the worktree setup once in .dev-team.toml ([#83](https://github.com/j3ko/agent-plugins/issues/83)) ([6a2b2f9](https://github.com/j3ko/agent-plugins/commit/6a2b2f9d03a66d1500c0761370463c208a2fcc3a))
* **orchestrate:** report the cause of a Codex failure in dispatch.json ([#90](https://github.com/j3ko/agent-plugins/issues/90)) ([0a5d592](https://github.com/j3ko/agent-plugins/commit/0a5d5929396b9ccc5153643fb6dd82914d6fcdcd))


### Bug Fixes

* **codex:** state the output-size and temporary-file rules in each Codex role prompt ([#87](https://github.com/j3ko/agent-plugins/issues/87)) ([038568c](https://github.com/j3ko/agent-plugins/commit/038568c7dee92567bfe9383637772bcc96dd6c88))
* **orchestrate:** a fix-up round updates the PR body ([#88](https://github.com/j3ko/agent-plugins/issues/88)) ([83eabd5](https://github.com/j3ko/agent-plugins/commit/83eabd50becc853df466069bb69cf0a868a8f689))
* **orchestrate:** list the callers of a changed public item, and read a file before a spec states its contents ([#89](https://github.com/j3ko/agent-plugins/issues/89)) ([049e550](https://github.com/j3ko/agent-plugins/commit/049e550364d73a6a2a63ea3e30fd7356d80c2bce))
* **orchestrate:** review a PR in another repository with a native Claude reviewer ([#91](https://github.com/j3ko/agent-plugins/issues/91)) ([e18eedf](https://github.com/j3ko/agent-plugins/commit/e18eedfe637587d5e13bcbbdc80723530aaa18cc))
* **roles:** limit the start-up reading of a dev-team role ([#82](https://github.com/j3ko/agent-plugins/issues/82)) ([edf5688](https://github.com/j3ko/agent-plugins/commit/edf5688d7bf291a7bc92f554c634c1af54b72c4e))
* **roles:** the main session arranges the independent review ([#85](https://github.com/j3ko/agent-plugins/issues/85)) ([dd502f8](https://github.com/j3ko/agent-plugins/commit/dd502f8b5cf67f0a31f33181121ab06ada88c6b6))

## [0.12.2](https://github.com/j3ko/agent-plugins/compare/v0.12.1...v0.12.2) (2026-11-25)


### Bug Fixes

* **codex:** dispatch with bundled role prompts ([#74](https://github.com/j3ko/agent-plugins/issues/74)) ([13a0f4f](https://github.com/j3ko/agent-plugins/commit/13a0f4f153ce8a791391af39b0866b92857150de))

## [0.12.1](https://github.com/j3ko/agent-plugins/compare/v0.12.0...v0.12.1) (2026-11-24)


### Bug Fixes

* **implementer:** continue on a gap that is not material ([#71](https://github.com/j3ko/agent-plugins/issues/71)) ([f61c8af](https://github.com/j3ko/agent-plugins/commit/f61c8afc94f92e642cd9923d26c553d3829fc327))
* **orchestrate:** keep role worktrees until the end of the review loop ([#69](https://github.com/j3ko/agent-plugins/issues/69)) ([e2cbdad](https://github.com/j3ko/agent-plugins/commit/e2cbdad1d49a2f7d8072b05dceaa19fca54e93f3))

## [0.12.0](https://github.com/j3ko/agent-plugins/compare/v0.11.1...v0.12.0) (2026-11-24)


### Features

* **bootstrap:** add a skill that installs the project setup lines ([#65](https://github.com/j3ko/agent-plugins/issues/65)) ([74d25ae](https://github.com/j3ko/agent-plugins/commit/74d25aeb7e2193ee5644a7e4d00821819eb5cc2a))


### Bug Fixes

* **codex:** make the wait rule opt-in ([#62](https://github.com/j3ko/agent-plugins/issues/62)) ([9a7e253](https://github.com/j3ko/agent-plugins/commit/9a7e253efa9e959977e08472ed03690380ea2f6e))
* **codex:** remove the role synchronization hook ([#63](https://github.com/j3ko/agent-plugins/issues/63)) ([23f7d44](https://github.com/j3ko/agent-plugins/commit/23f7d4461f23fb179e2525f5c1ec5e4137116245))

## [0.11.1](https://github.com/j3ko/agent-plugins/compare/v0.11.0...v0.11.1) (2026-11-23)


### Bug Fixes

* **orchestrate:** state when the workflow applies and load the skill for each PR task ([#56](https://github.com/j3ko/agent-plugins/issues/56)) ([0800f53](https://github.com/j3ko/agent-plugins/commit/0800f533eb0cbe8eeea47b01d123fa0f745d162f))

## [0.11.0](https://github.com/j3ko/agent-plugins/compare/v0.10.1...v0.11.0) (2026-11-22)


### Features

* **writing-for-agents:** add rules that preserve the meaning of a wording edit ([#51](https://github.com/j3ko/agent-plugins/issues/51)) ([4a79453](https://github.com/j3ko/agent-plugins/commit/4a79453db17a94a3bbe32dcae9fa1006422d3568))


### Bug Fixes

* **orchestrate:** read .dev-team.toml in the main checkout ([#49](https://github.com/j3ko/agent-plugins/issues/49)) ([a6a70e3](https://github.com/j3ko/agent-plugins/commit/a6a70e323bd47a24d944c816fe2a9007a4ed8d72))
* **roles:** add two Git lessons to the implementer ([#50](https://github.com/j3ko/agent-plugins/issues/50)) ([9c04d58](https://github.com/j3ko/agent-plugins/commit/9c04d582025ac261449d9485763ccde7fa452c02))

## [0.10.1](https://github.com/j3ko/agent-plugins/compare/v0.10.0...v0.10.1) (2026-11-22)


### Bug Fixes

* **orchestrate:** refuse specs that name the report file; document native worktrees ([#42](https://github.com/j3ko/agent-plugins/issues/42)) ([6b8fb88](https://github.com/j3ko/agent-plugins/commit/6b8fb88f424f179829c777323a80d46caa331810))

## [0.10.0](https://github.com/j3ko/agent-plugins/compare/v0.9.0...v0.10.0) (2026-11-21)


### Features

* **orchestrate:** read the permission file from .dev-team.toml ([#39](https://github.com/j3ko/agent-plugins/issues/39)) ([c242426](https://github.com/j3ko/agent-plugins/commit/c2424263002736e8cb1df749bbd5bb53ca8e042b))

## [0.9.0](https://github.com/j3ko/agent-plugins/compare/v0.8.0...v0.9.0) (2026-11-20)


### Features

* **codex:** inject long-running wait rule through hooks ([#36](https://github.com/j3ko/agent-plugins/issues/36)) ([54337bc](https://github.com/j3ko/agent-plugins/commit/54337bc04f4442f312506b96d8640e23a2eb3fc9))

## [0.8.0](https://github.com/j3ko/agent-plugins/compare/v0.7.0...v0.8.0) (2026-11-16)


### Features

* **orchestrate:** name source files with line ranges in specs ([#32](https://github.com/j3ko/agent-plugins/issues/32)) ([e7a8042](https://github.com/j3ko/agent-plugins/commit/e7a804215c276a5b32b94894e383eda1d789bb70))
* **orchestrate:** require review of design documents ([#30](https://github.com/j3ko/agent-plugins/issues/30)) ([43ac22b](https://github.com/j3ko/agent-plugins/commit/43ac22b6dcaa0c0b1829817b49f91c015fba233d))

## [0.7.0](https://github.com/j3ko/agent-plugins/compare/v0.6.0...v0.7.0) (2026-11-15)


### Features

* **orchestrate:** add a launcher for cross-host roles ([#28](https://github.com/j3ko/agent-plugins/issues/28)) ([e306781](https://github.com/j3ko/agent-plugins/commit/e306781231e30d59be3808f191a8695966d3e4f2))
* **roles:** apply retrospective rules to the spec template and roles ([#26](https://github.com/j3ko/agent-plugins/issues/26)) ([0987fc1](https://github.com/j3ko/agent-plugins/commit/0987fc147a512b569e6cf7dcbaa3c38608a4b0c6))

## [0.6.0](https://github.com/j3ko/agent-plugins/compare/v0.5.0...v0.6.0) (2026-11-14)


### Features

* **handoff:** persist session context for agent switches ([#23](https://github.com/j3ko/agent-plugins/issues/23)) ([27c970e](https://github.com/j3ko/agent-plugins/commit/27c970ec8e7ccfe383bf1e439d9ffe10f595b760))

## [0.5.0](https://github.com/j3ko/agent-plugins/compare/v0.4.4...v0.5.0) (2026-11-13)


### Features

* **orchestrate:** support project role defaults and model shorthand ([#20](https://github.com/j3ko/agent-plugins/issues/20)) ([b2a475e](https://github.com/j3ko/agent-plugins/commit/b2a475e17f617c43d28f63c2ef566a67513c4c45))

## [0.4.4](https://github.com/j3ko/agent-plugins/compare/v0.4.3...v0.4.4) (2026-11-12)


### Bug Fixes

* **agents:** align reviewer and researcher wording with STE writing rules ([#16](https://github.com/j3ko/agent-plugins/issues/16)) ([1055a12](https://github.com/j3ko/agent-plugins/commit/1055a122d8bbaa5b1beb24acf4ef9303b0ac8179))
* **agents:** check coding standards only at repository root ([#15](https://github.com/j3ko/agent-plugins/issues/15)) ([61d04bc](https://github.com/j3ko/agent-plugins/commit/61d04bc7e1da61a1816fa725434f6857f9ecaa05))
* **orchestrate:** align orchestrate skill wording with STE writing rules ([#17](https://github.com/j3ko/agent-plugins/issues/17)) ([bea1fdf](https://github.com/j3ko/agent-plugins/commit/bea1fdffb97fc332738b5b2f3822be9735bff551))

## [0.4.3](https://github.com/j3ko/agent-plugins/compare/v0.4.2...v0.4.3) (2026-11-11)


### Bug Fixes

* **agents:** align implementer wording with STE writing rules ([#13](https://github.com/j3ko/agent-plugins/issues/13)) ([d6e4a89](https://github.com/j3ko/agent-plugins/commit/d6e4a899c7c62a98f76495e958b72080a7ff617d))
