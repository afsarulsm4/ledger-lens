# Security and dependency review

The [final host verification](evidence/host-verification.txt) used synthetic inputs, a loopback port and an isolated Compose project. The application probe checked rejection of an unauthenticated search. Temporary test volumes were removed. Passing functional checks does not establish production security, tenant isolation or individual reviewer accountability. The packaged excerpt excludes environment files, credentials and raw build logs.

## Dependency review

The previous local npm install log identified Vite 6.4.2 under GHSA-p4f5-76q4-ffq7. The [GitHub advisory](https://github.com/advisories/GHSA-p4f5-76q4-ffq7) concerns network-exposed development servers. This application only needs a static React build. The build now uses the existing esbuild package directly and has no development server. React versions were left unchanged.

The offline clean install and production build passed. Vite was absent from both package-lock.json and the installed dependency tree. The user reported zero vulnerabilities from a host npm audit. The sandbox repeat failed with ENOTFOUND registry.npmjs.org. Avoid automatic forced upgrades. Inspect advisories and retest each change.

The demo is intended for local synthetic inputs. Use a high-entropy APP_TOKEN. Keep the service on loopback. Do not expose it to untrusted uploads or use real financial records before implementing tenant isolation, resource limits, hardened parsing, encrypted storage and approved data retention. No remote model is enabled by default.
