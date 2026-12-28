# Infisical operation

Deployed in infisical on rycen5, using existing CloudNativePG database infisical. Dedicated Redis/TLS; private nginx publication in its separate repository. Values and recovery material are never committed.

Operator watches infisical-pilot only and uses Universal Auth: reader project role, ten-minute access tokens, 30-day client credentials. Project-only maintenance identity renews itself and the reader after23days; it does not depend on the instance-admin bootstrap token. Kubernetes Auth integration was not enabled because it required relaxing private-address SSRF restrictions. ALLOW_INTERNAL_IP_CONNECTIONS remains at its default. Paid IP allowlists and custom roles are not assumed available.

Host units: homelab-infisical-backup.timer04:07, homelab-infisical-credentials.timer05:07 and homelab-infisical-tls.timer10:47 Europe/Madrid. Executables installed root-only; source updates do not automatically install new host executables. Reinstall matching reviewed sources explicitly when changing host tooling.

Root-only private state: /var/lib/homelab-apps/infisical/private. Recovery key separate from encrypted NAS /mnt/d08tb/infisical-backups; Windows user-DPAPI recovery in runtime/infisical. Never regenerate ENCRYPTION_KEY on restart. Never restore all PostgreSQL databases to recover this application. restore-test.py uses only a disposable cloned database and namespace, separate Redis and API-only application.

Review metadata and checks before import. Existing Secrets are not adopted. Pilot targets use Orphan, no automatic workload reload, and no push loop. The user confirmed login and a changed password, and explicitly declined MFA on2026-12-28. A reviewed first production consumer remains a separate acceptance step. Avoid repeating initial database migrations concurrently; initial empty schema needed about nine minutes on existing NFS. Preserve root backups and verify zero application connections before recovery of a stale lock.

Argo manual sync, no automatic prune. Rollback consumer references before disabling synchronization. Keep DB, PVC, bootstrap and encrypted backups; reverting application images may require a compatible database restore.
