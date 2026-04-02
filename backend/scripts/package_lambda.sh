#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(dirname "$SCRIPT_DIR")"
BUILD_DIR="$BACKEND_DIR/build"
DIST_DIR="$BACKEND_DIR/dist"

echo "==> Cleaning previous builds..."
rm -rf "$BUILD_DIR" "$DIST_DIR"
mkdir -p "$BUILD_DIR" "$DIST_DIR"

# Build Lambda layer (shared code + dependencies)
echo "==> Building Lambda layer..."
LAYER_DIR="$BUILD_DIR/layer/python"
mkdir -p "$LAYER_DIR"

python3 -m pip install -r "$BACKEND_DIR/requirements.txt" \
    --target "$LAYER_DIR" \
    --platform manylinux2014_x86_64 \
    --only-binary=:all: \
    --python-version 3.12 \
    --quiet 2>/dev/null || \
python3 -m pip install -r "$BACKEND_DIR/requirements.txt" \
    --target "$LAYER_DIR" \
    --quiet

# Copy shared source code into layer
cp -r "$BACKEND_DIR/src/common" "$LAYER_DIR/"
cp -r "$BACKEND_DIR/src/models" "$LAYER_DIR/"
cp -r "$BACKEND_DIR/src/services" "$LAYER_DIR/"

cd "$BUILD_DIR/layer"
zip -r "$DIST_DIR/lambda-layer.zip" python/ -q
echo "    Created: dist/lambda-layer.zip"

# Package each handler group as a separate zip
for HANDLER_GROUP in chat api events; do
    HANDLER_DIR="$BACKEND_DIR/src/handlers/$HANDLER_GROUP"
    if [ -d "$HANDLER_DIR" ]; then
        echo "==> Packaging handler: $HANDLER_GROUP..."
        HANDLER_BUILD="$BUILD_DIR/handlers/$HANDLER_GROUP"
        mkdir -p "$HANDLER_BUILD"
        cp -r "$HANDLER_DIR"/* "$HANDLER_BUILD/"
        cd "$HANDLER_BUILD"
        zip -r "$DIST_DIR/handler-$HANDLER_GROUP.zip" . -q
        echo "    Created: dist/handler-$HANDLER_GROUP.zip"
    fi
done

echo "==> Lambda packaging complete!"
ls -lh "$DIST_DIR/"
