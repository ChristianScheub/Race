#!/usr/bin/env bash
# Downloads the CC0 photo textures and HDRIs (npm package aframe-enviropacks) into $1.
set -euo pipefail
out="$1"; mkdir -p "$out"; cd "$out"
npm pack aframe-enviropacks@0.10.0 --ignore-scripts --silent
echo "ce5772095da479c237e311cbd4a364f24e7bdacc00a7f7a1d22eb48aa9f139bd  aframe-enviropacks-0.10.0.tgz" | sha256sum -c -
tar -xzf aframe-enviropacks-0.10.0.tgz
