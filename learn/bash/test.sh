curl -X POST "https://llm-api.mcisaas.com/v1/chat/completions" \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer sk-zwfoJSA4XtpLfYMAwnyFMATiyMhd11STx9oBHGdb1CmFLbAZ" \
    -d '{
        "messages": [
            {
                "role": "user",
                "content": "hi"
            }
        ],
        "max_tokens": 4096,
        "model": "claude-sonnet-4-6"
    }'