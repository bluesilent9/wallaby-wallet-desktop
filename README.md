> [!CAUTION]
> **TRANSACTION SIGNING EXPOSES YOUR KEYS TO THE SIGNING ENVIRONMENT.**
> If you use Wallaby Agent for transaction signing, the Agent handles your wallet passphrase locally and temporarily unlocks Bitcoin Core to request signatures. This gives the locally installed Agent signing authority and puts your wallet keys and funds at risk if the Agent, its dependencies or the computer are compromised. **Independently audit the source code and its dependencies before compiling or using the Agent for transaction signing.** The intended workflow keeps private keys in Core and does not export them to Wallet Server; that does not remove the risk of an unlocked wallet or a compromised signing computer.

# Wallaby Wallet Desktop

Wallaby Wallet Desktop includes Wallaby Agent for installations with local Bitcoin Core.

**No Stable application release has been promoted yet.** The latest Development release is **Wallet Desktop V1 Build 49** for Ubuntu or Kubuntu 26.04 LTS on amd64.

[Download the .deb](https://github.com/bluesilent9/wallaby-agent/blob/Development/dist/wallaby-wallet-desktop_1.0.0~dev49_amd64.deb) · [Source archive](https://github.com/bluesilent9/wallaby-agent/blob/Development/dist/Wallaby_Wallet_Desktop_V1_Build49_Source.zip) · [SHA-256 checksums](https://github.com/bluesilent9/wallaby-agent/blob/Development/dist/SHA256SUMS-Desktop49.txt)

Upgrade [Wallet Server to V1 Build 61](https://github.com/bluesilent9/wallaby-wallet-server/tree/Development) before updating Desktop.

See the [Development README](https://github.com/bluesilent9/wallaby-agent/blob/Development/README.md) for installation and the current release notes, or visit the [Wallaby Wallet landing page](https://bluesilent9.github.io/wallaby-suite/wallet/).
