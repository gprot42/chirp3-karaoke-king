#!/bin/bash
# Environment Setup for Chirp3 Karaoke King
# Source this file before running the application: source env-setup.sh

# Set your Google Cloud Project ID
export GOOGLE_CLOUD_PROJECT="genosis-prod"

# Set path to your Google Cloud credentials JSON file
export GOOGLE_APPLICATION_CREDENTIALS="/Users/aicoder/chirp-demo-credentials.json"

echo "✅ Google Cloud environment variables set:"
echo "   GOOGLE_CLOUD_PROJECT: $GOOGLE_CLOUD_PROJECT"
echo "   GOOGLE_APPLICATION_CREDENTIALS: $GOOGLE_APPLICATION_CREDENTIALS"
echo ""
echo "You can now run the application:"
echo "   uv run python main.py"