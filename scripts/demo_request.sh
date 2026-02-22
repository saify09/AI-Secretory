#!/usr/bin/env bash
# ════════════════════════════════════════════════════════
#  Send a demo meeting request to the local API
# ════════════════════════════════════════════════════════

BASE_URL="${1:-http://localhost:8000}"

echo "🚀 Sending demo meeting request to $BASE_URL..."

RESPONSE=$(curl -s -X POST "$BASE_URL/webhook/web" \
  -H "Content-Type: application/json" \
  -d '{
    "guest_name": "John Smith",
    "guest_email": "john.smith@acme.com",
    "purpose": "Q2 partnership strategy and product roadmap alignment",
    "requested_duration_minutes": 30,
    "preferred_timezone": "America/New_York",
    "idempotency_key": "demo-request-001"
  }')

echo "Response: $RESPONSE"

CONV_ID=$(echo $RESPONSE | python3 -c "import sys,json; print(json.load(sys.stdin).get('conversation_id',''))" 2>/dev/null)

if [ -n "$CONV_ID" ]; then
    echo ""
    echo "✅ Conversation created: $CONV_ID"
    echo ""
    echo "📊 Check status:"
    echo "   curl $BASE_URL/conversations/$CONV_ID/status"
    echo ""
    echo "📋 View summary (requires auth):"
    echo "   curl -H 'X-API-Key: dev-owner-key-12345' $BASE_URL/conversations/$CONV_ID/summary"
    echo ""
    echo "⏳ Wait a few seconds for the agent to process, then approve:"
    echo "   curl -X POST -H 'Content-Type: application/json' \\"
    echo "        -H 'X-API-Key: dev-owner-key-12345' \\"
    echo "        -d '{\"conversation_id\":\"$CONV_ID\",\"action\":\"approve\",\"owner_id\":\"owner_001\",\"idempotency_key\":\"approval-001\"}' \\"
    echo "        $BASE_URL/conversations/$CONV_ID/approve"
fi
