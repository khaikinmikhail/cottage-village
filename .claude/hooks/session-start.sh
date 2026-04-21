#!/bin/bash
set -euo pipefail

if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

# Install dependencies based on what manifests are present
if [ -f "$CLAUDE_PROJECT_DIR/package.json" ]; then
  echo "Installing Node.js dependencies..."
  cd "$CLAUDE_PROJECT_DIR"
  npm install
fi

if [ -f "$CLAUDE_PROJECT_DIR/requirements.txt" ]; then
  echo "Installing Python dependencies..."
  pip install -r "$CLAUDE_PROJECT_DIR/requirements.txt"
fi

if [ -f "$CLAUDE_PROJECT_DIR/pyproject.toml" ]; then
  echo "Installing Python project dependencies..."
  cd "$CLAUDE_PROJECT_DIR"
  pip install -e .
fi

if [ -f "$CLAUDE_PROJECT_DIR/Gemfile" ]; then
  echo "Installing Ruby dependencies..."
  cd "$CLAUDE_PROJECT_DIR"
  bundle install
fi

if [ -f "$CLAUDE_PROJECT_DIR/go.mod" ]; then
  echo "Installing Go dependencies..."
  cd "$CLAUDE_PROJECT_DIR"
  go mod download
fi

if [ -f "$CLAUDE_PROJECT_DIR/Cargo.toml" ]; then
  echo "Installing Rust dependencies..."
  cd "$CLAUDE_PROJECT_DIR"
  cargo fetch
fi

echo "Session start hook completed."
