#!/bin/bash

set -e

cd "$(dirname "$0")"

echo "Construyendo wheel de p4..."
uv build --wheel
