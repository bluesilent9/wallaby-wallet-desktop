# Build 104 — signing retries, long sessions and small amounts

## Diagnosed from supplied logs

Agent repeatedly reached exactly 10,000 observed public RPC request IDs, then failed its session with `session_limit`. On 19 November at 06:13:39 and 06:14:25 UTC Core rejected `walletpassphrase` with code -14. At 06:14:03 the Agent incorrectly reported review expiry: its prior failed unlock had consumed the prepared review, despite the actual review having begun at 06:12:10. No successful signature is recorded for those failed attempts.

## Resulting behavior

* Absolute amounts below 1,000,000 sats use grouped sats (including negative amounts and zero); at the boundary and above use existing Bitcoin Pipe notation. Verified against Wallet Server Build 30 formatter.
* Incorrect signing passphrases report a specific locally authored error without exposing Core response text or credentials. Known failures before the signing RPC retain the same prepared review and original wall/monotonic deadline. A retry repeats all local transaction checks. Signing RPC invocation consumes review authority; uncertain signing remains attempted and cannot automatically retry. The wallet is relocked on every unlock/sign exit.
* Settled public RPC IDs are retained for 3,630 seconds after confirmed result delivery or an explicit acknowledged refusal to execute, longer than the maximum allowed command deadline of 3,600 seconds. In-flight and uncertain ACK/result IDs remain pinned for the session. The bounded 65,536-ID cache applies backpressure instead of failing a healthy connection when full. Only settled IDs expire; old results, signing and transaction operations are never replayed automatically. Public RPC execution still requires local read-only validation and Server ACK. No signing/transfer authority or private operation is exposed by this change.
* Logging distinguishes actual incorrect-passphrase failures from review expiry, and reports replay tracking pressure with only counts.

No Server protocol or Server build change is required. This release does not change which passphrase a Core wallet accepts.

## Validation

39 Python regression tests passed against isolated Bitcoin Core 31, including current release, signing, replay tracking, wallet history and local deletion checks. Amount formatter parity with Wallet Server Build 30 and the transaction countdown JavaScript checks passed. Python source parsing passed. No historical release was built. Regression coverage includes a real Core single-signature transaction with two incorrect-password attempts followed by a correct-password signature without another review, genuine expiry, uncertain signing, long-session workload, duplicate suppression, uncertain ACK/result suppression, capacity pressure and amount threshold boundaries.
