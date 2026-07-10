"""Real device-integrity providers (threat-model D2). Each implements the same
verify(token, expected_nonce) -> dict contract as DevStubVerifier so verifier.py
can select one per platform without the rest of the pipeline caring which."""
