# Wallaby Wallet Desktop V1 Build 53

**Development build for Ubuntu or Kubuntu 26.04 LTS on amd64.**

- Administration now shows **Wallet Dashboard Profile**.
- With [Wallaby Dashboard Server V2 Build 1](https://github.com/bluesilent9/wallaby-dashboard-server/tree/Development), Save downloads `profile.7z` without a backup password. The archive can include read-only Bitaroo API keys, so keep it private. Existing encrypted backups still load with their original password.
- If upgrading from Dashboard V1, save a V1-compatible backup using your current Desktop before updating either app. Keep its password if prompted. New V2 backups that contain Bitaroo keys cannot be restored on V1.

[Download the Build 53 DEB](https://raw.githubusercontent.com/bluesilent9/wallaby-wallet-desktop/e8416bad56f36ba73705432d379d76cbbdd498e7/dist/wallaby-wallet-desktop_1.0.0~dev53_amd64.deb) and verify it against the [Build 53 SHA-256 file](https://raw.githubusercontent.com/bluesilent9/wallaby-wallet-desktop/e8416bad56f36ba73705432d379d76cbbdd498e7/dist/SHA256SUMS-Desktop53.txt).

## Previous Development build: V1 Build 52

**Development release for Ubuntu or Kubuntu 26.04 LTS on amd64.**

- Authorise displays all requests awaiting review. Transaction Signing review uses a left-to-right diagram with one labelled amount per output, including the network fee.
- The Authorise page scrolls through the open review. The floating review remains modal and the background stays undimmed.
- The verified connection badge displays Wallaby Dashboard Stable and Development versions.

[Download the Build 52 DEB](https://github.com/bluesilent9/wallaby-wallet-desktop/raw/refs/heads/Development/dist/wallaby-wallet-desktop_1.0.0~dev52_amd64.deb) and check [the SHA-256 file](dist/SHA256SUMS.txt). Install it after upgrading to [Wallaby Dashboard Server V1](https://github.com/bluesilent9/wallaby-dashboard-server/releases/tag/V1). Desktop retains its existing Dashboard connection settings, passwords and workflow state.

# Wallaby Wallet Desktop V1 Build 44

Upgrade Wallet Server to Build 57 first, then upgrade Desktop.
Mempool uses the connected Server before the first Wallet account sign-in.
Its public view does not grant access to private logs or wallet operations.
Client Logs ZIPs contain only the available text exports.

On Ownership, open the Personal or SMSF Bitaroo card for your account.
Enter the full read-only API key and select any Bitaroo PDF statements
needed to establish history. Click outside the panel to submit the changes.
The app does not automate Bitaroo's website sign-in. The Server can read the
key to refresh in the background; do not substitute a trading key.

API trade overlap checks order-book continuity only. Express Buy and
Express Sell were missing from the tested API feed and continue to require
statement evidence. A successful connection does not imply complete history.

## Previous releases

# Wallaby Wallet Desktop V1 Build 43

Build 43 uses Wallet Server 56 for trusted signed-out Mempool and Server log
downloads. Upgrade the Server first, then Desktop, and sign in once on each
Desktop so its installation identity can be enrolled. Regular sign-out keeps
that enrollment. If the Server rejects a stale enrollment, sign in again.
With Wallet Server enabled, signed-out Mempool shows the Server's result,
including when the Server reports unavailable. A Core-only Desktop remains
supported with Wallet Server off.

Administration has two log actions. Client Logs saves the local file when
there are no authorized remote targets, or a ZIP with the local file once
and up to 16 eligible remote exports, with a manifest for unavailable peers.
Guest Server Logs contains a short, allowlisted operational projection.
Older Server builds retain their signed-in flows and own-client logs.

Local diagnostics record coarse NetworkManager link snapshots alongside
SSH loss and recovery. These events describe timing and link availability.
They do not determine which route SSH used or what caused a drop.

# Wallaby Wallet Desktop V1 Build 42

Authorise lists local requests on cards. Click a card to review it in the
protected window. Click outside or press Escape to dismiss the review.
A confirmed local approval changes that card to green for the current
application run and Wallet account. A locally signed card records the
local signature result. Transaction Builder separately shows verification
and delivery progress.

The account switcher shows Change password when the signed-in account
is selected and its existing password change flow is available. Edit
and Delete appear for other accounts only when Wallet Server verifies
that they are signed out. Source and licences are available in Connections.

Build 42 uses the existing Wallet Server Build 54 interfaces.

# Build 41 changes

- Signed-out Mempool loads fees, blocks and transaction-ID searches from the connected local Bitcoin Core node, without requiring a Wallet Server session. Missing block data uses an on-cube status label.
- Administration uses the user chooser for Edit and Delete. Server 54 reports and enforces whether a user is signed in on any device. Existing signed-in sessions prevent both actions. Password change for the current profile remains available separately.
- The Bitaroo connection card opens an in-app overlay. The Test action and clicking outside save valid changes. Bitaroo login credentials are encrypted locally using a key derived from the same account vault root as Transaction Builder. The Wallet Server only receives encrypted envelopes. Salary Builder remains protected by the Wallet account password. An older independently encrypted Bitaroo login stays untouched until the user re-enters and saves it. A Bitaroo test still requires manual 2FA.
- The Clients page shows disconnected nodes as grey cards with last-seen UTC; connected clients omit last seen. Personal Bitaroo wallet cards include the owner’s name. Existing SMSF titles are unchanged.

# Wallaby Wallet Desktop — V1 Build 40

This Desktop-only update pairs with Wallet Server 53. After a verified
broadcast, Mempool opens and starts tracking the exact transaction ID, with
up to three further attempts for short indexing delays. A zero-confirmation
result pulses the clock face white and red. A verified lookup miss is solid
red; unavailable or unindexed data is not presented as a verified miss.
Without a TXID the clock is hidden. Green blocks fill once when their initial
data arrives; later block updates preserve their settled levels.

The first Transaction Builder button is now “Create a new transaction”.
Both sending-wallet balances in Authorise Transaction Review display the
Bitcoin symbol. Shutdown checks the retired IPv6 listener without opening an
IPv6 socket in the Unix-only broker, and keeps the saved connection choices.

The 19:30 display reported for block 979255 was its actual localised header
time, distinct from when a connected node first observed it. No timestamp
code was changed.

# Wallaby Wallet Desktop — V1 Build 39

Server 53 reports specific reasons a new transaction could not be prepared.
Stage 3 displays the action for that reason. Review payment again returns
to the same diagram, where Next starts a fresh preparation. Existing
reviews and unknown outcomes still use the saved-status checks. Install
Server 53 first to receive the new reason codes.

# Wallaby Wallet Desktop — V1 Build 38


Build 38 uses Server 52 to delete pending Transaction Builder attempts by
their immutable ID. Acknowledgement removes the local encrypted checkpoint.
Saved templates and verified broadcast history remain available. Install
Server 52 first, then Desktop 38 on the originating and signing machines.
Older servers continue to use their existing cancellation checks. A node
withdrawal prevents later use of the same queued approval after the worker
receives and persists it. Deletion cannot undo signing or broadcast already
performed by Bitcoin Core.

Build 37 coordinates sign-out, protected operation shutdown and connection
status, preserves the configured connection choices, and uses a single
Pending Transaction Requests list for reopening submitted work. The
Authorise review can show a locally observed projected wallet-wide balance
without changing the reviewed transaction or approval checks.

Server Build 51 enables automatic sharing of redacted diagnostics between
authenticated Wallet clients, including signed-out Desktop nodes with verified
enrolment. Upgrade Server first and then the Desktop requester and target.
Remote client logs require the new Server policy. The Client Logs and
Server Logs downloads are separate.

Server Build 50 introduced cancellation after a provably unattempted,
terminal denial. That contract continues in Server 51. Older or ambiguous
denials retain their reservations. Keep a signing device on its current
version while a signing decision is pending.

Clients replaces Nodes. It lists authenticated, connected devices by hostname.
Remembered offline nodes can still be managed underneath. Direct mobile QR
pairing stays in Connections. A future authenticated server-connected mobile
can appear in Clients; this package does not provide a mobile app.

When signed out with local Bitcoin Core connected, Mempool uses the same
animated view and accepts transaction IDs. Guest searches live in the current
app session only. Older confirmed lookups may require a Core transaction index.

Mempool uses offline-rendered Blender sprites and no runtime 3D renderer.
Each cube has 101 measured display levels, rounded to the nearest percentage
point while the actual weight remains unchanged. Projected blocks drain
during the rightward slide and refill at the new position. A mined block
changes to green at the actual mined weight. The marker uses an offline
turntable render and still tracks the next estimated block or exact mined
height. Reduced-motion clients get immediate state changes and a static marker.

## Transaction Builder

Transaction Builder starts at **Stage 1 of 3** with the template chooser.
Loading a template or starting a new one replaces it with **Stage 2 of 3**,
the diagram editor. Unsubmitted edits live in memory and are discarded
when you close the app or return to templates. Save reusable plans with
**Save template**. Existing local or server checkpoints and the legacy
browser workspace are preserved.

The payment popup updates a provisional estimate as you edit a fixed
amount, fee contribution or **Send maximum**. The diagram updates when
you click outside. The estimate can show available and locked funds,
insufficient funds, network fees and change. Wallet Server Build 40 with
the funding snapshot supplies account-wide read-only data. The Desktop
performs the calculation locally. Missing or stale funding data makes the
estimate unavailable.

Desktop drafting keeps transaction-specific funding, fee and vault data local.
With Wallet Server 37 or later, **Next** submits the disclosed payment fields
and replaces the diagram with **Stage 3 of 3**, the signing stage. It supports
fixed and maximum payments from multiple confirmed family descriptor wallets.
Receiving addresses come from the account catalogue. Explicit preparation sends
only the payment, destination, funding and fee fields. Server-selected amounts,
change and funding remain provisional until a signer verifies them with local
Bitcoin Core.

Choose an eligible node above each wallet card, then click the card to request
its signatures. On the signing device, compare the locally verified recipients,
amounts, change and fee with the payment you intend to approve. This review
replaces typing a separate payment reference. Full addresses remain in the
expandable transaction details. A requirement turns green only after the
required signatures verify for each of its inputs. Once all requirements
verify, select an eligible broadcast node and click **Send**. With Wallet
Server 43, that click authorises broadcast through a connected mainnet node
with the ordinary authenticated broadcast transport and transaction readback,
even when the node has no funding wallets. Server 42 requires a compatible
protected node with funding monitors. The signing devices verify funding and
wallet policies before approval. The ordinary broadcast node runs Bitcoin Core
preflight and submits the finalized raw transaction. Wallet Server verifies the
exact bytes through the selected node before confirming broadcast.
After a verified receipt, Desktop opens the built-in Mempool page and looks up
the confirmed transaction ID. Send is unavailable on servers without the
automatic Send capability. Earlier queued manual requests retain their
original approval path.

Servers without the version 2 workflow can still open and edit templates.
Exchange and historical records can be receiving destinations only. A reserved
receiving address requires a valid existing reservation. Taproot script-path
spends and wrapped scripts other than single-key SegWit stay unsupported.
Vault actions or change policies that a node cannot verify are refused.
Within the same signed-in session, returning to Transaction Builder reopens the
active Stage 3 review and reads its current status. **Leave review** clears that
automatic return. Use **Open review** in Pending Transaction Requests or
**Resume submitted Desktop transaction** from the template chooser after
relaunch on the same desktop. The encrypted local continuation verifies the
same request and route before displaying status. A closed session does not
resend requests. If Prepare times out, **Check preparation status** consults
the original request. If it has not been found, you can explicitly retry the
same reviewed request. Check the selected broadcast node if Send is uncertain.
Wallet Server 39 reports specific workflow conflicts and can release reservations
from expired reviews that never reached a signer. A reservation that protects a
delivered approval still blocks another payment.


**Leave review** returns to templates and keeps the submitted review.
**Cancel transaction** asks Wallet Server to cancel a review that has never
been routed to a signer. Wait for confirmed cancellation before preparing
again. If preparation reports an input reservation, **Open earlier submitted
reviews** lists recoverable reviews on this desktop.

Closing the Desktop window asks Wallet Server to cancel the current unused
review. A missing reply leaves its record available through **Resume submitted
Desktop transaction**. Wallet Server 40 can also cancel an in-flight Prepare
under its original identifier and replace an identical unused preview when
you explicitly prepare again. If a signer may have received an approval, its
review and reservations stay recoverable.

**Pending Transaction Requests** appears below all three steps. Each number
belongs to one transaction on the current desktop and account. Existing
groups keep their numbers until Wallet Server confirms cancellation or
Desktop verifies the broadcast receipt. The list shows the name of a loaded,
unchanged template or **Custom**. **Delete Transaction** only requests
cancellation where it can be done safely. Uncertain signing or broadcast
outcomes stay in the list.

## Encrypted transaction templates

With a compatible Wallet Server, new desktop transaction templates are encrypted
for your account and sync through the Wallet Server API. Sign in with the same
account on another desktop to open the vault. Older Wallet Servers continue to use
the existing desktop-local store. Existing desktop-local, payday and browser
templates stay in their existing stores. There is no automatic import or deletion.

If your account password was reset, sign in with the current password and open
**Administration → Transaction template sync → Recover encrypted templates**.
Enter the previous password in the native dialog. This rewraps the vault key
without rewriting the encrypted templates. If the previous password is unavailable,
server account recovery alone cannot unlock the existing vault.

A copied vault provides an offline way to try password guesses. Argon2id makes
each guess costly. Use a strong, unique account password. A password change
cannot protect copies that were already taken while an older password was in use.
Opening a template keeps its contents in the local diagram editor.


Kubuntu 26.04 amd64 development application. This locally built package integrates Wallet and Agent in one protected window. No GitHub uploads or server source changes were made.

## Install and open

Finish wallet/disc work and close earlier Wallaby windows. This package replaces wallaby-agent and preserves its configuration and protected services.

Install wallaby-wallet-desktop_1.0.0~dev38_amd64.deb using the package installer, or:

```sh
sudo apt install ./wallaby-wallet-desktop_1.0.0~dev38_amd64.deb
systemctl --user daemon-reload
systemctl --user restart wallaby-wallet-desktop-broker.service
```

Open Wallaby Wallet from KDE's application menu. A native administrator prompt may be needed to prepare its existing protected RAM workspace. Core and Server connections are independent and optional; either, both, or neither may be configured. No Bitcoin Core package is installed automatically.

## Connections

The Connections page replaces Connectivity. It contains compact Core, Server and peer cards. Click a card to open its options. Core and Server have switches: grey means deliberately off, red means Core or RPC is unavailable, amber means the chain is updating, and green means connected and up to date. While Core is starting, the amber card reads Starting up. The client checks RPC every few seconds while it waits for the cookie or for RPC warmup. Persistent connection failures retry about once a minute. Switch Core off to edit its settings. Click away from connection settings to save; invalid values leave the form open with an explanation. Click the connected Core card or focus it and press Enter to open a compact panel containing chain progress and Local History recovery controls. Peers have a delete icon and always retry connection when their route is available; they do not have switches. Existing direct connections disabled in an earlier Agent are re-enabled in desktop mode.

Use + beside Peers to choose Generate a QR code or Receive a QR code. Receiving uses the camera with a native permission prompt, without microphone access. The existing authenticated peer protocol, expiry and Mobile verification-only permissions remain in use. Peer Connections is removed from the main sidebar, and its notifications lead to Connections.

Core options are its executable, existing data directory, RPC cookie and RPC port. Core reads its default bitcoin.conf and settings.json for that data directory/network. Wallaby passes -server=1 and foreground process settings; it never passes -prune, -conf, -settings, -nosettings or -reindex and never rewrites Core's own files. Legacy custom-path and desktop-login startup options are removed. First launch disables any old managed Core login-start link and migrates the service settings to defaults. Existing custom files remain untouched but are no longer selected.

The Core switch starts the managed service and connects RPC together. Wallet Server uses the existing pinned-host-key SSH tunnel. The app automatically registers its local Bitcoin Core node through the existing read-only node port when both connections are enabled. Server messages still cannot invoke local mutation or signing commands.

Deliberate on/off choices are saved. Opening the application restores the connections left on. Closing Wallaby dims the existing window and displays a shutdown notice inside it. The protected worker first checks for unfinished operations and stops peer activity. Wallaby then disconnects its server services and waits for the managed Bitcoin Core process to flush and stop. Finally, it clears the protected workspace and closes the window. If a step fails, the same overlay shows the error and lets you retry. Unfinished wallet work still prevents unsafe closure. Core running outside the managed service is never stopped; close it yourself before starting Wallaby's managed Core. No Core startup occurs at desktop login.

The local Address Book uses the standard receiving cards with the latest used address, history navigation, and local address generation for supported wallets with private keys. Watch-only wallets and vaults have a disabled generation button. Extinct Watch is omitted.

The Server card is amber and reads Connecting... until the application reaches Wallet Server. The Nodes page shows current registration status from Wallet Server. Registration starts automatically when both connections are enabled. Turning either off stops registration. The settings dialog shows its status separately from the desktop connection.

## Accounts and remembered login

Administration centres the chosen user's profile icon, name and date of birth, with fading neighbours and wrapping arrow navigation. First selection is alphabetical; successful remembered login selects the saved account automatically. The single-user case wraps to the same user. Account creation before login remains on the server web interface.

Account credentials are stored in KDE Wallet, scoped to the configured server/SSH account and verified server identity. They are not written to the public settings broker, ordinary configuration, browser persistent storage or command-line arguments. The protected client performs OPAQUE; the server receives its existing blinded messages, never the account password. KDE Wallet may ask for OS wallet unlock/access the first time or when locked. There is no plaintext-file fallback.

Saved login runs after connecting to the server. If its saved password is incorrect, the client deletes that record and opens an empty password dialog without an initial error. An incorrect manually entered password then displays an error. Successful manual login replaces the remembered credential. Switching accounts deletes the previous account's record for that server. Log out deletes the stored credential and clears local authentication, including while the server is offline. Closing the app preserves remembered login; logging out does not. KDE Wallet must permit deletion to confirm logout.

Administration remains available offline. Download Client Logs exports sanitised local and protected diagnostics. Download Server Logs becomes selectable once Wallet Server is connected and an account is signed in. Hover over the disabled button for the reason.

## Server compatibility

The application loads its own installed UI and consumes JSON through the existing SSH application tunnel. The server web interface is unchanged and can continue to be used during testing. Build 15 works with the existing server and requires the template vault v1 API to enable encrypted sync. Server logs are available after account login through the existing API.

One small server addition is needed for dates of birth before login: include optional date_of_birth in each pre-login /api/family users entry. Build 31 omits it. Until added, the client displays Date of birth not provided. See CLIENT_PROTOCOL.txt for the exact additive change and the previously proposed optional node-capability endpoint.

## Source and validation

The source ZIP contains all Desktop application files, tests, build scripts, adapted UI, and the bundled Python dependencies. Build with python3 packaging/build.py from an extracted source folder, with Python, gcc, dpkg and the application dependencies available. System dependencies, Bitcoin Core and the separate Wallet Server source are not bundled. The distributed OPAQUE JavaScript includes compiled WebAssembly; its upstream Rust source/toolchain is not included. Licence, package provenance and API declarations are supplied in src/vendor/opaque.

See VALIDATION.md and the exported test/check results. Production signing, optical media, live KDE Wallet permissions and corrected service startup on the target desktop require live testing.

### Desktop Build 45

Before requesting a fresh full mempool snapshot, Desktop checks Linux memory
headroom for the host and its service. If memory is already low it defers the
expensive capture without interrupting ordinary requests or existing snapshot
pages. Diagnostic exports include a rate-limited entry for this condition and
changes in the service's OOM kill counter when available. These diagnostics
do not include transaction contents or credentials. Server Build 57 remains
compatible and is unchanged.

### Desktop Build 46

Mempool lookups continue normally even when memory is low. The Desktop notes
significant memory pressure or growth around fresh full mempool captures
(at most once an hour for ordinary pressure), and separately notes newly
observed cgroup OOM kills. Measurements are numeric only. No wallet data
or credentials are added to diagnostics. Server Build 57 is unchanged.

### Desktop Build 47

Bitaroo cards show the annual check. Open a card for reconciliation details and upload AUD/BTC PDFs to verify the saved records.
