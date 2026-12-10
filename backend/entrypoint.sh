#!/bin/sh
set -eu

# Prepare disk-mounted directories as root, then run the app unprivileged.
for directory in \
    /app/uploads \
    /app/vector_store \
    /app/generated_documents \
    "${UPLOAD_DIR:-}" \
    "${VECTOR_STORE_DIR:-}" \
    "${GENERATED_DOCUMENT_DIR:-}" \
    "${HF_HOME:-}"; do
    if [ -n "$directory" ]; then
        mkdir -p "$directory"
        chown careerpilot:careerpilot "$directory"
    fi
done

exec gosu careerpilot:careerpilot "$@"
