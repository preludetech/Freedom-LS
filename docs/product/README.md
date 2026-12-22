# Freedom LS — Product Documentation

_Last updated: 2026-12-22_

What an operator, integrator or security reviewer needs to know about Freedom LS that the code and the user manual don't say: what a deployment must supply, what can be configured, how data is protected, and what is not built.

How each feature is used is in the [user manual](../user_manual/index.md). The read-only API is in the [API reference](../api.md).

**Two things worth knowing up front:**

- **FLS is not certified** under ISO 27001 or any other framework. The operator owns everything above the host's own certification. See [security and data handling](./security-and-data-handling.md#infrastructure-and-shared-responsibility).
- **FLS is never deployed standalone.** A production deployment is a downstream project that installs FLS as a submodule. See [deployment](./deployment.md).

| Doc | What it holds |
|---|---|
| [Configuration and Extension](./configuration-and-extension.md) | Every setting, branding and theming, the replaceable backends and policies, and the conformance suite. |
| [Deployment](./deployment.md) | What FLS requires of any host: the worker, the scheduled housekeeping run, storage, health probes and system libraries. |
| [Security and Data Handling](./security-and-data-handling.md) | Security controls, the personal data collected, privacy obligations, retention and erasure, and the shared-responsibility split. |
| [Multi-Tenancy and Isolation](./multi-tenancy-and-isolation.md) | The site isolation guarantee, and what an organisation is and is not. |
| [Webhooks](./webhooks.md) | The outbound events, signing, templates, retries and delivery guarantees. |
| [Roadmap](./roadmap.md) | What is planned, half-built or deliberately left out. |
