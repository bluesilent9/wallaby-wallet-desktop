> [!CAUTION]
> **TRANSACTION SIGNING EXPOSES YOUR KEYS TO THE SIGNING ENVIRONMENT.**
> If you use the Wallet Desktop protected worker for transaction signing, it handles your wallet passphrase locally and temporarily unlocks Bitcoin Core to request signatures. This gives the locally installed worker signing authority and puts your wallet keys and funds at risk if the worker, its dependencies or the computer are compromised. **Independently audit the source code and its dependencies before compiling or using the signing worker.** The intended workflow keeps private keys in Core and does not export them to Wallaby Dashboard; that does not remove the risk of an unlocked wallet or a compromised signing computer.

# Wallaby Wallet Desktop

Wallaby Wallet Desktop includes protected local signing for installations connected to Bitcoin Core.

The current release is **Wallet Desktop V1 Build 52**, on Development, for Ubuntu or Kubuntu 26.04 LTS on amd64.

[Download Build 52](https://github.com/bluesilent9/wallaby-wallet-desktop/raw/refs/heads/Development/dist/wallaby-wallet-desktop_1.0.0~dev52_amd64.deb) · [Source](https://github.com/bluesilent9/wallaby-wallet-desktop/tree/Development) · [SHA-256](https://github.com/bluesilent9/wallaby-wallet-desktop/blob/Development/dist/SHA256SUMS.txt)

Use [Wallaby Dashboard Server V1](https://github.com/bluesilent9/wallaby-dashboard-server/releases/tag/V1) for the paired Stable Server. See the [Dashboard installation guide](https://github.com/bluesilent9/wallaby-dashboard-server/blob/Stable/docs/CLEAN_INSTALL.md) or the [Suite Wallet page](https://bluesilent9.github.io/wallaby-suite/wallet/).
