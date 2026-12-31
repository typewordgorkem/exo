#!/usr/bin/env bash
# Starts exo on this device. Arguments go to exo.
#
# EXO_MODELS_SHARE   NFS folder with the models, e.g. 192.168.1.83:/mnt/models/exo-models.
#                    It is mounted read-only and this device downloads nothing itself.
set -eu
cd "$(dirname "$0")/.."

if [ -n "${EXO_MODELS_SHARE:-}" ]; then
  folder="$HOME/exo-models"
  mkdir -p "$folder"
  # The device holding the models may start later than this one
  # hard: with soft, a second of poor Wi-Fi ends a model load with an error
  until mount | grep -q " on $folder "; do
    mount_nfs -o ro,vers=3,tcp,nolocks,hard,intr,timeo=300,rsize=1048576,readahead=64 \
      "$EXO_MODELS_SHARE" "$folder" || sleep 10
  done
  export EXO_MODELS_READ_ONLY_DIRS="$folder" EXO_MODELS_FROM_SHARE=true
fi

exec "$PWD/.venv/bin/exo" "$@"
