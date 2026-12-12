KoshkiKroshki v13 source bootstrap archive.

The nine v13.tar.xz.b64.partNN files are the base64-encoded split of one XZ-compressed tar archive.
The GitHub Actions workflow concatenates them in lexical order, verifies the exact encoded size (64492 bytes), decodes and extracts the source, then regenerates runtime assets and commits the expanded source/assets to the repository root.

Archive SHA-256: bbb05bf0cf360c241d800ebb5759bc88043583b7bee91a04703ce36b878722a6
