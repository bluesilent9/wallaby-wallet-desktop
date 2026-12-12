# Build 105 — bounded mempool capture and long-running memory evidence

## What the supplied logs establish

The Build 104 dropouts at 19 November 2026 07:05 and 07:08 UTC differ from the old 10,000-ID session rotation. Core readiness timed out first; later both the SSH transport and local Core became unavailable. Protected Python worker RSS was about 200 MiB. Protected service memory, which includes its Qt/WebEngine window, peaked below 1 GiB with no recorded cgroup OOM/high/max events. These logs do not establish whether global memory pressure, an external process, Core itself or network failure caused the dropouts. No claim is made that the Agent caused an OOM kill.

A routine reboot should not be necessary solely to clear accumulated Agent memory. Whole-system/Core behavior cannot be guaranteed from one diagnostic export.

## Improvements

* Incrementally read the fixed local `getrawmempool [true]` response, discarding unrelated verbose fields one entry at a time. The 64 MiB complete-response bound, 100,000-entry bound and 16 MiB remote reply bound remain. Only the local fixed public RPC uses streaming; wallet and secret operations do not.
* Validate the entire response envelope, matching RPC ID, JSON completion, duplicate fields/transaction IDs and dependency graph before publishing a snapshot. Truncation, malformed JSON, oversized bodies/entries or invalid footer cannot produce a successful partial capture. Capture failures close the stream/HTTP connection.
* Store compact tuples instead of nested dictionaries for every transaction. Construct independently owned protocol dictionaries for only the requested 1,000-entry page. The wire format and captured fields are unchanged; no partial mempool substitutes for a complete capture.
* Periodic diagnostics expire unused snapshot storage without requiring another snapshot request. No forced Python GC, allocator trimming, secret paging or worker restart is used.
* New local transaction reviews discard expired/withdrawn prepared PSBT reviews, retaining the same review-expiry and uncertain-signing safeguards.
* Every five minutes and on existing failure/export paths, log numeric-only host available RAM/swap, memory pressure and global OOM/major-fault/swap counters, plus aggregate same-user Core, SSH and WebEngine process counts/RSS. Process arguments, credentials, wallet records and raw journals are never read for these additions.
* Existing RPC concurrency, replay tracking, SSH diagnostics, public catalogue and background policy-review result limits remain bounded. Snapshot changes do not expand Server authority.

No Server update is required.

## Validation

39 Python checks passed, including isolated real Core streaming, single-signature passphrase retry/expiry and uncertain-signing guards, replay tracking, automatic diagnostics and release identity. Streaming tests cover split HTTP/UTF-8 boundaries, complete page parity, duplicate records, invalid/truncated footer, total/per-entry limits, failure cleanup, independent page objects and idle expiry. A simulated 14-day workload (1,008 replacements spaced 20 simulated minutes apart) passed without accumulating retained captures. This is accelerated lifecycle testing, not 14 days of elapsed uptime.

Synthetic 60,000-transaction captures in separate fresh processes: previous peak traced Python allocations 142,440,516 bytes, new 28,699,088 bytes (79.9% reduction); retained traced allocations 46,379,430 versus 25,478,750 bytes. Peak process RSS in this fixture was 310,048 versus 87,968 KiB. These figures apply to the synthetic snapshot path, not total Agent/Core/system memory. Both modes had tracing enabled; wall time was 1.637 versus 3.130 seconds, reflecting the streaming parser's CPU/memory tradeoff. Runtime source/package consistency is checked separately by the release tool.
