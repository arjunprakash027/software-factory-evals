#!/usr/bin/env bash
set -uo pipefail

mkdir -p /logs/verifier
chmod 700 /tests
python3 /tests/verify.py
