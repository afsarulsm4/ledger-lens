# Dependency review

The previous local npm install log identified Vite 6.4.2 under GHSA-p4f5-76q4-ffq7. The [GitHub advisory](https://github.com/advisories/GHSA-p4f5-76q4-ffq7) concerns network-exposed development servers. This application only needs a static React build. The build now uses the existing esbuild package directly and has no development server. React versions were left unchanged.

The offline clean install and production build passed. Vite was absent from both package-lock.json and the installed dependency tree. A registry-wide audit could not run because DNS returned ENOTFOUND registry.npmjs.org. Run npm audit inside frontend with registry access. Avoid automatic forced upgrades. Inspect advisories and retest each change.

The demo is intended for local synthetic inputs. Use a high-entropy APP_TOKEN. Keep the service on loopback. Do not expose it to untrusted uploads or use real financial records before implementing tenant isolation, resource limits, hardened parsing, encrypted storage and approved data retention. No remote model is enabled by default.
