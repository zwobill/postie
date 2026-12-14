#!/bin/bash
set -e
cd "$(dirname "$0")"
exec "${HERMES_PYTHON:-$HOME/.hermes/hermes-agent/venv/bin/python}" phone_bridge.py --lan
