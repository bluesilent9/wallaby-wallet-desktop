# Wallaby Wallet Desktop V1 Build 43 validation

Built from the checksum-verified Desktop 42 source archive. Paired against
the separately extracted Wallet Server 56 package.

- The packaged Desktop launcher and Qt fixtures checked signed-out
  Server Mempool with local Core enabled, unavailable overlays and recovery,
  exact TXID tracking, guest restart and account-scope isolation.
- The packaged native viewer restored focus to the Bitaroo connection card
  after click-away and Escape. The Qt smoke retained the intentional skip
  link and checked stable Bitaroo status through a refresh and a change in
  Server support. The native outside-click save fixture used synthetic slots
  and no exchange connection.
- The paired HTTP fixture exercised real installation key challenge/proof,
  guest access after account sign-out, read-only snapshot and exact TXID
  lookup, redacted Server diagnostics and denial of arbitrary RPC fields.
  Another paired fixture checked a partial ZIP with the local file exactly
  once, an authorized peer export and an unavailable peer in the manifest.
- Link-state fixtures covered Wi-Fi down, SSH-only loss with Wi-Fi connected,
  recovery, wired/other links and unavailable NetworkManager. SSH events
  record only enum classifications and recent UTC transition timing.
- The focused extracted-package suite ran 41 checks with 40 passing and
  one skipped due to the missing isolated Bitcoin Core executable. A broader
  Desktop discovery run passed 169 of 174 cases, skipped three and could
  not start the isolated Core executable for two older integration cases.
  Full inherited Agent test discovery is not a passing release gate in
  this environment. Real Core, SSH, Wi-Fi and Bitaroo flows were not tested.

Upgrade Wallet Server to Build 56 before enabling trusted device features.
After upgrade, sign in once on each Desktop to enroll the installation.
No live installs, deployment, account access or GitHub publishing.

# Wallaby Wallet Desktop V1 Build 42 validation

Built from the checksum-verified Desktop 41 source archive, with Wallet
Server 54 as the compatibility baseline.

- The extracted Desktop passed 169 regression tests. Six JavaScript
  regressions covered the standalone Authorise list, transaction review
  expiry, polling, archive approval, extinction and synchronisation.
- The packaged Qt entry point verified the request cards, error and timeout
  states, click-away without activating the underlying navigation, local
  success, duplicate suppression, navigation, account scope and absence of
  prior approved cards on reopening. The signed result was simulated.
- The packaged Administration fixture checked account eligibility and the
  profile editor. The vault fixture exercised the existing password-change
  and encrypted-data recovery paths through the Desktop.
- The paired workflow smoke checked authenticated preparation, refusal,
  retry and deletion against extracted Server 54. All three Server 54
  account-profile guard tests passed. In a separate Server 54 suite, ten
  checks passed and the login-under-lock test hit its 600 ms timeout.
  That finding is on the unmodified Server 54 package and was reproduced
  independently of Desktop.
- The release tool verified 322 installed files. Fixtures were isolated.
  Live devices, signing, broadcasts and Bitaroo sign-in were outside
  the test scope.

# Wallaby Wallet Desktop V1 Build 41 validation scope

- Signed-out automatic Mempool refresh, explicit request validation, exact local TXID lookup and outage/recovery placeholders.
- User chooser profile management, conditional Edit and Delete, outside-click discard and separate password rotation.
- Bitaroo in-app overlay, accessible password visibility toggle, auto-save with or without a test, and encrypted slot checks across an account password change.
- Online/offline Clients cards, and personal versus SMSF Bitaroo naming.
- Fixture coverage only: no live accounts, wallets or transactions.

# Wallaby Wallet Desktop V1 Build 40 validation

- In the extracted package, 165 Desktop regression cases ran: 162 passed
  and three were skipped by the test suite. Two older real-Core cases were
  omitted because their isolated bitcoind executable was absent.
- The packaged guest Qt fixture verifies a one-shot green fill, steady
  amounts when a new block appears, empty/verified-missing/unknown and
  unconfirmed clock states, and late results rejected across login or logout.
- The authenticated packaged Qt fixture accepts an exact synthetic receipt,
  automatically retries two lookup misses and displays the transaction
  without a Search click. It also verifies restored pending searches, no
  restore after confirmation, and the new Transaction Builder button label.
- Shutdown tests emulate a broker that cannot open IP sockets. The same
  Unix-only service policy is retained; a synthetic listener settles
  before completion without changing saved startup preferences.
- Node diagnostics confirm the Server 53 error envelopes are only treated
  as not found when every queried node explicitly reports no transaction
  in mempool or blockchain. The local guest needs a synced full index and
  caught-up chain to report a miss.
- No live service, credentials, wallet or Bitcoin transfer were used.

# Wallaby Wallet Desktop V1 Build 39 validation

- 164 Desktop regression tests passed against extracted package code, including
  all ten typed Server 53 preparation refusals, legacy replies, unknown
  outcomes and hard-delete acknowledgement. Four focused Server 53 tests passed.
- Both Qt suites passed through the packaged Desktop entry point with disposable
  fixtures. They checked one-click deletion, keeping unrelated pending attempts,
  last-row return to Stage 1, preserving the saved template, and the explicit
  return to the diagram and fresh Next flow after a typed Stage 3 refusal.
- The packaged Desktop Qt entry point and authenticated workflow API were also
  paired with extracted Server 53. The fixture deleted the old attempt,
  withheld previous transaction data, observed the specific refusal and then
  restored that data. With no local Core on the Desktop, the user path returned
  to the same diagram and a fresh Next produced two signing wallet choices.
  The refused ID created no new server workflow. No signing or Send was queued.
- Package metadata, checksums and 322 installed source files were verified.
  No live accounts, wallets, nodes, installation or deployment were used.
  The exact cause of the original live failure was not independently verified.

# Wallaby Wallet Desktop V1 Build 38 validation

Build 38 pairs with Wallet Server V1 Build 52 for one-click pending attempt
deletion. The isolated package checks use synthetic accounts, approvals and
funding fixtures. The protected-worker check sends a withdrawal through the
extracted Server's authenticated relay to the extracted Desktop worker. It
verifies the acknowledgement, the fence after restart, rejection of the old
approval and successful fresh preparation using the released reservation.
The Desktop checks cover malformed and lost receipts, an explicit retry by
immutable ID, and preservation of unrelated checkpoints and broadcast history.

The extracted Desktop passed 163 regression tests and both Qt suites.
The Qt workflow verified that a Server refusal leaves the row available,
deleting a legacy declined attempt preserves a second pending attempt, and
deleting the final row returns to Stage 1 with the original template still
loadable. The extracted Server passed 13 focused regression tests. The
release script checked 322 installed Desktop source files against the
checkout. The Debian package metadata and both archive checksums passed.

A withdrawal prevents the protected worker from accepting that approval
again. Deletion cannot revoke signatures already produced or undo a
transaction already submitted to Bitcoin Core. An already verified
broadcast is excluded from pending deletion. Live devices, existing
production queues and live Bitcoin actions are outside these checks.

# Wallaby Wallet Desktop V1 Build 37 validation

Build 37 release checks use disposable accounts, extracted Debian packages,
synthetic requests and isolated Core fixtures. See the release directory
for package hashes, verification results and fixture limitations.

# Wallaby Wallet Desktop V1 Build 36 validation

Build 36 includes wallet-wide transaction projections, discard confirmation,
scoped local owner preferences, first explicit Core start defaults, Client
and Server badges, compact Clients cards, native Bitaroo setup, and remote
diagnostic exports. See Build36 test evidence and the Server 48 contract.

# Wallaby Wallet Desktop V1 Build 35 validation

A supervised Personal session exposed the exact visible login, 2FA, account
type and Builder controls. The live UTC Builder CSV used a day-first UTC
timestamp and arrived with no final newline. Only structural facts and
aggregate checks were retained. An isolated fixture runs the native report window from the Debian package. It
checks a trusted Qt click on the manual 2FA submit control, account matching,
blob download, matching export scope, official logout control and session
cleanup. A Personal account presented in the SMSF slot is refused. A live combined automated run,
actual SMSF page labels and real logout confirmation still require testing.

## Build 34 validation

Build 34 adds the Server 47 encrypted Bitaroo credential vault and a local
supervised report trial. Tests use synthetic credentials and a loopback Qt
Builder fixture. The actual exchange login and report controls remain
unverified. Build 34 supports manual navigation and report validation while
those production controls are unverified.

## Build 33 validation

Build 33 exercises signed-out local-Core Mempool under a delayed snapshot,
projection failure, empty results and session transitions. It checks wallet
password eligibility and the card tooltips, compares loading-label coordinates
to the loaded visual, and confirms the former Bitaroo API paths are blocked
while both PDF upload slots remain.

## Build 32 validation

Build 32 separates the 500 ms projected-block drain from a linear fill rate
equivalent to two seconds for a full cube. Cold-loading placeholders use
empty pre-rendered cubes. The Qt fixtures exercise exact displayed levels,
independent drain/rise timing, wallet result colours, tooltip behavior and
saved-key control states. Exchange responses and credentials are synthetic.

## Build 31 validation

The Build 30 fixture reproduced repeated replacement of the Mobile Devices
page during unchanged periodic status polls. The refresh compared omitted
boolean fields with normalised false values and compared missing activity
objects with populated defaults. Build 31 normalises both sides. Clients
updates the affected fields by inventory identity, preserving mounted cards,
focus and the previous snapshot on a temporary read failure.

Build 31 checks Personal and SMSF independently with mock history responses.
One unsuccessful endpoint keeps the matching history card unverified. The
existing export fixtures cover Australian financial years and CSV boundaries.
No real exchange account, API key or transaction is required.

Mempool art was rendered in Blender Cycles with transmission materials,
studio lighting, and bevelled geometry. The release includes the render and
atlas generator sources and all seven packed WebP atlases. Runtime playback
uses a bounded frame sequence on changes and CSS for idle pulse, bubbles and
marker. The package contains both the Desktop and protected process; the
protected process version is 2.0.0~dev134.

## Earlier validation

Build 30 uses Wallet Server 44 for encrypted salary storage and headless
compatibility. It retains the established protected login and transaction APIs.
Bitaroo is an export-only trial. The financial-year parameter is interpreted as
the ending year in Australia/Sydney. Coverage against live history and the
exchange's PDF statements requires testing with the account holder's keys.
Optional WebGL uses one small renderer for the tracked-transaction prism.
Software, low-power and reduced-motion environments retain shaded block geometry
and a static or CSS-composited marker.

Build 29 separates completed signing roles from broadcast eligibility. Server
43 supplies the same authenticated node list and may include an ordinary
broadcast-only node. Navigation retains only the active Stage 3 review ID in
the same signed-in Desktop session and reopens it by reading status. Signer
readiness is checked again for each authenticated session; a late reply from
an expired session cannot change current readiness. The Pending Transaction
Requests table centres its contents within each cell.

Build 28 uses the separate automatic Send contract shared with Wallet Server
Build 42. The originating Desktop requires a selected eligible node and an
explicit Send after verification of all signatures. The selected protected
worker independently verifies the finalized bytes and calls Core preflight
before sending them. An uncertain attempt is reconciled by exact bytes only.
Old manual requests are not converted. Server Build 41 cannot dispatch the
new Send route. A protected node with the pre-upgrade broker process still
running remains ineligible until the broker restarts with the new code.


Build 27 fixes the bottom-right footer. The extracted Build 25 package
contained a literal V1 BUILD 22 footer even though the package was Build 25.
Desktop package metadata, installed footer, window title and request headers
now use the same version in src/desktop_version.py. The packaged view uses
a versioned entry URL, an off-the-record profile and no-store responses.
The raw HTML uses the unnumbered development fallback. A second package
built with a deliberately different version exercises the same source and
launcher. The Qt fixture first confirms that a previous page was read from
a disk cache and then checks that the protected viewer loads its own version.

The existing Pending Transaction Requests table uses the same dot palette
as Pending Wallet Requests. The packaged Qt fixture measures the dot and
its placement beside accessible status text for amber, green and red.

Build 26 tests Desktop signing without entering a payment reference. The
protected worker still prompts for an encrypted Core wallet's passphrase,
requires fee acknowledgement where applicable, pins the locally reviewed
proposal and checks that PSBT preparation preserves its unsigned bytes.
Synthetic tests reject altered or replayed signing requests. Broadcast
uses the unchanged separate final reference. The old mobile transaction
review routes by HTTP and paired channel refuse to produce verification
records. General linked-device facts and other wallet reviews remain.

Build 25 keeps the Desktop approval iframe mounted throughout background
status polls. Temporary errors stay beside the original review and timer,
and another approval requires an explicit review. At 05:59:30 AEDT on
4 December, the protected worker reported a workspace-lock timeout while
Wallet Server reported a deferred getblockchaininfo read. The exports do not
include the exact signing error. The window reload was reproduced in the
Desktop redraw path independently of the server result.

The Desktop pending requests panel stores group numbering, verified label
and checked status in the account-bound encrypted continuation journal.
It uses existing authenticated workflow status and cancellation operations.
Synthetic tests cover number reuse after acknowledged cancellation,
read-only resume, unsafe cancellation, signature and broadcast states,
and confirmed removal. The Core panel requires observed backlog of at
least two blocks and a subsequent fully caught-up height to close itself.

Transaction diagnostics correlate Desktop workflow requests, local approval
and result exchange using hashed diagnostic references and fixed event
fields. Tests exercise field rejection, duplicate poll suppression and
clock-stamped protected log export. Pending groups can use Wallet Server
41's optional authenticated index and atomic group cancellation. Earlier
servers use the existing verified exact-ID path for untouched reviews.

Build 24's packaged Qt fixture on a Desktop with no local Core checks
fixed and changed amounts, Send Maximum, available funds, change and
insufficiency. It checks the popup updates before the diagram and audits
the Server wire before Next for amounts, destinations, template data and
spending calls. The packaged Server 40 paired test consumes the new
read-only endpoint using synthetic funding. Four matching legacy
planner comparisons cover a fixed multi-input payment, a changed amount
and rate, a multi-wallet maximum with shared fees, and insufficient funds.
The protected adapter tests incompatible Server, stale snapshots,
inconsistent coin totals, overlapping inputs and authenticated route
restrictions. All estimates are provisional. The signing safeguards are
unchanged.

On 3 December at 22:30 AEDT, both exports recorded a Prepare rejected with
inputs_reserved. The exports do not link that reservation to a particular
prior review or show a cancellation acknowledgement. Build 22 closed the
window without asking Wallet Server to cancel its preview.

Build 23 tests the native window close with an untouched Stage 3 review and
checks that exactly one cancellation reaches the server. The same saved
payment can be prepared again. The Qt fixture also checks that leaving a
review does not cancel it, the reservation error opens saved reviews,
explicit cancellation requires confirmation, and a lost acknowledgement
is resolved by reading the original review. Signing that may have reached a
device stays recoverable after relaunch. A Server 40-compatible fixture
checks the intent-bound close during an in-flight Prepare.

The packaged Qt fixture delays a Prepare HTTP reply while the separate
capability endpoint keeps serving a ready node. It checks that the connection
and review remain active, and recovers the same request through explicit
status checks without resending Prepare. The true outage fixture still pauses
routing and Send. The packaged protected-worker fixture rotates its node token
with old relay work in flight. It checks fresh signed registration before
relay actions on the replacement token and validates that paired trust survives.

The packaged Kubuntu launcher and Qt viewer start maximised. The UI fixture
checks that loading or creating a template replaces Stage 1 with Stage 2 and
that Next replaces Stage 2 with inline Stage 3. The diagram omits draft save,
draft resume and the payment details and fee limits section. Pre-submit
edits send no draft requests and disappear on relaunch. Existing encrypted
checkpoints, encrypted templates and the browser workspace are preserved.
Back from a submitted review shows the pinned diagram. Next reopens the
same review without another Prepare.

The signing stage names wallets and eligible devices. Selecting a device
alone sends no request. Clicking the wallet card waits for local approval.
Verified progress updates and Send stays disabled until every required
signature is verified. Post-submit encrypted continuation resumes the pinned
workflow. Tests exercise separate explicit Send and an exact synthetic
receipt and reject invalid, altered, cross-workflow and replayed proofs.

The 22:13–22:14 AEDT incident exports show an established Desktop connection
and signed-in session. Build 38 did not record the reason for the fast
workflow 409 that Desktop 21 displayed. Server tests reproduced the exact
message with overlapping funding held by an expired unused review.
Server 39 keeps active and handed-off approval reservations, and releases
expired unused reservations when a new review legitimately prepares. The
Desktop presents the typed conflict reason and lets the user return to the
diagram or resume a previously submitted workflow. An unknown conflict
requires read-only reconciliation and does not replay a mutation.

Tests use isolated Wallet Server packages and synthetic transactions,
approvals and receipts. No production nodes, wallets, approval or broadcast
were exercised. Bitcoin Core regtest covers PSBT decoding and local change
derivation separately. A node without the required local wallet-policy
evidence cannot approve. The v1 protected transport has regression coverage
but older servers do not offer the Build 22 Stage 3 interface.

## Earlier Desktop behaviour

Build 18's recent logs show two repeat launches spending about 110 seconds
retrying the local SSH forward before the server could complete sign-in. The
forward probe reported the local port was in use. The logs do not identify
the socket owner. An isolated IPv6 socket fixture reproduces the previous
false conflict for a closed connection in TIME_WAIT and checks that a live
listener still blocks forwarding. The packaged server-only UI checks prompt
remembered sign-in once the authenticated forward is ready.

The packaged builder checks staged amount edits, focus changes, outside-only
commit, and an unresolved exact maximum. Draft-derived background requests
and legacy transaction preparation remain blocked.


Build 17 resolves Desktop Transaction Builder names from the existing signed-in
Wallet Server account catalogue. Build 16 used the Address Book source as a
fallback. In Build 17 that field is an account ID for Bitaroo and a descriptor
hash for descriptor-wallet rows, both of which may lack a name. The screenshot
shows the Bitaroo account-ID shape, including the SMSF suffix. The relevant
logs do not contain the catalogue rows themselves.

The package fixture checks personal and SMSF Bitaroo labels, confirmed wallet
names, a historical wallet name, missing metadata, duplicate human labels and
duplicate routing IDs. It also checks that stable IDs still identify the rows
and encrypted drafts use the same wire format without calling the legacy
builder. No server update is required for the label fix.


Build 16 tests the installed Desktop Transaction Builder against independent
web and Desktop fixtures. Loading, local AUD conversion, editing, restoring
and clearing a draft use the isolated encrypted store, and wire capture checks
that private fields do not leave the Desktop in cleartext. The fixture tests
CAS rejection, account and purpose binding, tampering, legacy endpoint
blocking, device-only persistence, and ciphertext stability on normal password
change and recovery. Build 16 requires the Server contract for encrypted sync,
and Desktop preparation remains unavailable in this build.


Build 15 adds a compatible fixture for encrypted desktop template sync. The
production client authenticates the fixture using the installed OPAQUE code.
A second desktop unlocks a saved template. Atomic password change and recovery
after an administrative reset preserve the document ciphertext, while wrong
passwords, tampered data and conflicting revisions fail without replacing it.
Native recovery is tested separately from the renderer and rejects renderer-only
requests. Older server behavior retains the existing local template store.
The production Server requires the versioned implementation in CLIENT_PROTOCOL.


The Wallet laptop log records Core warmup interrupting its first node registration attempt. The protected worker stopped, but its red status did not indicate a completed failure to the ordinary node controller. The controller retained the forward without retrying registration. The observing laptop had application access, and the server export still showed no registered Agents. The logs contain no registration or heartbeat for that failed attempt. Build 13 exposes terminal failures to the retry loop while preserving the existing budget for transient control requests.

Regression fixtures exercise the normal protected node controller against isolated Bitcoin Core and Wallet Server Build 33, including startup warmup, registration, heartbeat, withdrawal, and a fresh session under the same node identity. The desktop uses the authenticated server capability response to update both node presence and readiness. Browser checks cover the keyboard and click-only Core history panel and its normal viewport fit. The packaged launcher and isolated broker startup paths are also checked.

No production connections or settings were changed. No server update is needed.

Build 14 uses one notification request path, including the local calendar date and
IANA time zone. The previous page-specific request returned HTTP 400 against
Wallet Server Build 33. Qt fixtures check a populated list, an empty list, an
error and recovery with Australia/Sydney. They also check the Nodes label and
green indicator, and distinct client and server log filenames. The save fixture
checks that editing the suggested client filename controls the destination.

The supplied client logs record Core warmup and a later off-to-online transition.
They contain no paired block and header heights to link the reported red state
to one-block catch-up. Build 14 logs those heights on status transitions. A
same-process node that was already current stays green for brief, healthy
one-block catch-up. Initial sync, stale tips and additional lag show Updating,
and an actual RPC failure still shows an error. The server's readiness checks
continue to decide when its builders are available.
