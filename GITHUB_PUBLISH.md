# Release workflow

1. Review and approve the candidate diff against the identified main commit.
2. Create development branch `v2-standalone` from main through the authorized GitHub workflow. Commit reviewed source and docs only. Preserve main and stable releases.
3. Inspect all three native Actions runs. Fix and rerun failed jobs. Download and checksum candidate artifacts without creating a release.
4. Validate all three packages on clean physical endpoints, following VALIDATION.md. Review signing/notarization/Authenticode, bundled license notices and organizational rights.
5. Obtain explicit owner approval before merging, tagging v2.0.0 or publishing release assets. No automated release publication is configured.
6. After release publication and verification, prepare LinkedIn follow-up for owner approval. Do not post automatically.

Keep actual captures, local reports, credentials, signing keys and corporate information out of any commit. The existing MIT license is unchanged.
