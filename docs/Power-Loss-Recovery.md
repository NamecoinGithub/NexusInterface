# Power-loss recovery and connection errors

An unexpected shutdown while Core is staking or mining may interrupt disk
writes. A failure to connect afterward does not by itself establish the cause:
Core could still be starting, fail to start, have an API configuration or port
conflict, or encounter a storage problem. A peer or synchronization problem is
different from the Interface being unable to reach the Core API. Do not assume
that a blockchain resync is necessary.

## Prepare before an outage

- Use a UPS where practical and shut down the wallet and Core cleanly. Closing
  the window can minimize it instead of quitting; confirm the Core process has
  exited before taking a filesystem backup.
- In **Settings > Core > Embedded Core**, note the **Core Data Directory**.
  Defaults are `~/.Nexus` on Linux, `~/Library/Application Support/Nexus` on
  macOS, and `%APPDATA%\Nexus` on Windows. A Remote Core has a separate data
  directory on its own machine.
- With the relevant Core stopped, make a complete, consistent copy of its data
  directory to separate storage to preserve the local blockchain database,
  configuration, and recovery evidence. Do not copy a live database and assume
  it is consistent. Repeat and check your backups. The Interface's
  backup-directory setting alone is not proof that a current Core data backup
  exists.
- Store your signature-chain username, password, PIN, and any configured
  recovery phrase securely and separately from the computer. While logged in,
  **User > menu > Set recovery phrase** can configure a recovery phrase for
  password and PIN recovery. Current signature-chain accounts do not use
  `wallet.dat`; a Core data backup is not a substitute for these credentials.
- Restrict access to all backups: configuration and account credentials can
  contain sensitive material. Never publish them or send them to someone
  offering support. Historical, unmigrated legacy wallets are separate from
  current signature-chain accounts; if an old `wallet.dat` exists, preserve it
  privately rather than deleting it.

## Diagnose after an outage

If possible, before the first Core restart, copy the complete affected data
directory while Core is stopped. Startup recovery may alter files that could
otherwise help diagnose or recover the problem. Keep the copy private.

1. Let Core finish starting. Note the exact displayed error and the Interface
   and Core versions. Verify free disk space, disk health, the selected Core
   data directory, and that only the intended Core is using it. For a Remote
   Core, check its host, API port, TLS and credentials as well as that node's
   own status. Avoid sharing credentials.
2. Once the API connects, use the overview **Connections** tooltip to check
   peer connectivity and synchronization separately. Give synchronization time
   to advance. Missing balances, trust data, or login errors during sync do not
   establish data loss. For example, API `-139` means invalid credentials, but
   the Interface warns that incomplete sync can also affect login. Do not
   change credentials solely because the node is unsynchronized.
3. Find the first relevant startup error in the Core log, not just later
   connection failures. For an embedded full mainnet node, it is
   `<Core Data Directory>/log/0.log`. Testnet and lite mode use subdirectories;
   a Remote Core keeps its own log. **Console > Core output** tails new output
   after a connection and may be empty when startup never connects, so read the
   file directly in that case. Logs and configuration may contain private
   information: inspect and redact them before sharing. Messages such as
   `transaction journal detected` or `failed to erase from keychain` can help
   identify a recovery problem, but do not by themselves establish the cause.
4. If the problem persists, fully quit the wallet, confirm Core has stopped,
   and preserve a private copy of the entire affected directory before trying
   repair, restore, bootstrap, or resynchronization. Do not delete `nexus.conf`
   or the existing directory. Do not mix individual database
   files from different backups or restore over your only copy. Ask a
   knowledgeable maintainer to interpret the error and recommend a
   version-specific recovery procedure; a full-node resync may be needed for a
   confirmed database problem, but is not a cure for every connection failure.
   Restoring an older snapshot can omit newer local state; keep the affected
   directory intact until recovery is verified.

The Interface's **Resync database** control is available only in lite mode and
deletes the lite database; it is not a full-node staking/mining resync. Full
nodes should not use it as an outage-recovery shortcut.

When requesting help, provide the sanitized first error, whether Core is
embedded or remote, full or lite, the network, versions, and whether peers and
sync progress are visible. Never include a password, PIN, recovery phrase,
historical wallet files, or unredacted `nexus.conf`.
