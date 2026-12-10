# Security Policy

## Overview

lyra-intel: Lyra Intel is an intelligence platform designed to analyze repositories of any size - from small projects to enterprise monorepos with millions of lines of code. With 70+ components, it provides end-to-end analysis, security scanning, AI integration, and more. 

## Reporting a Vulnerability

If you discover a security issue, please report it responsibly:

1. **Do NOT** open a public issue
2. Email the maintainer or open a private security advisory on GitHub
3. Include steps to reproduce the vulnerability
4. Allow reasonable time for a fix before disclosure

## Supported Versions

| Version | Supported |
|---------|-----------|
| latest  | ✅        |

<!-- pq-crypto:start -->
## Cryptography and post-quantum readiness

Reviewed 2026-12-10 against NIST FIPS 203 (ML-KEM), FIPS 204 (ML-DSA) and FIPS 205 (SLH-DSA), NIST IR 8547 and NSA CNSA 2.0.

| Area | What this repository uses | Quantum status |
|---|---|---|
| Transport (Node.js) | The `mcp-server` package uses the OpenSSL bundled with Node. Run it on Node 24 LTS, or Node 22.20 or later. | Node 22.20+ and 24.5+ bundle OpenSSL 3.5, which offers the hybrid X25519MLKEM768 key exchange (X25519 plus ML-KEM-768, FIPS 203) by default. Node 18 and 20 are end of life and bundle OpenSSL 3.0, which cannot negotiate it. |
| Transport (Python) | The Python services use the OpenSSL that Python was built against. | X25519MLKEM768 needs OpenSSL 3.5 or later: Debian trixie (the current `python:*-slim` base, used by the Dockerfile) or Alpine 3.22+. Bookworm-based images ship OpenSSL 3.0 and cannot negotiate it. |
| API tokens | `src/auth/jwt_auth.py` signs JWTs with HMAC-SHA-256 (HS256) and compares signatures with `hmac.compare_digest`. The algorithm is fixed in code, so a token cannot select `none`. | Symmetric, so quantum-safe at 256 bits. The caller supplies the secret: use at least 32 random bytes. |
| API keys | `src/auth/api_key_auth.py` generates key ids and secrets with `secrets.token_hex` and stores only a SHA-256 digest salted with the server secret. | Safe. SHA-256 and 192-bit random keys keep their margin against quantum search. |
| Non-security hashes | MD5 appears only as a bucket, fingerprint or document-id function (data partitioning, hashed embedding buckets, alert fingerprints, search document ids, archive content fingerprints). Each call passes `usedforsecurity=False`. The in-memory documentation cache uses SHA-256. | Not a security use: no signature, MAC, password or integrity check of untrusted data depends on these values. They are kept as MD5 because stored indexes and exported JSON already contain them. |
| Wallet keys | This repository holds no wallet or signing keys. Solana and other chains appear only as search keywords and classification labels. | Not applicable. |

Dates that apply: NIST IR 8547 (final, October 2026) deprecates quantum-vulnerable signatures and key establishment (RSA, ECDSA, EdDSA, ECDH) after 2030 and disallows them after 2035, and disallows 112-bit symmetric ciphers in 2030. CNSA 2.0 requires quantum-resistant algorithms in new US National Security System acquisitions from 2027-01-01. AES-256 and SHA-256 or stronger keep their security margin against quantum search.

Report a weakness in this section the same way as any other vulnerability. To re-run the scan: `node scripts/pq-scan.mjs <path-to-this-repo>` from [nirholas/three.ws](https://github.com/nirholas/three.ws).
<!-- pq-crypto:end -->
