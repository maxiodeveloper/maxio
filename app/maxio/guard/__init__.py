"""On-chain guard: read-only checks of EVM addresses and of transactions before they are signed.

maxio never asks for a seed phrase or a private key and never signs or sends anything. It reads
public chain data through public RPC endpoints (the address being checked is visible to them).
"""
