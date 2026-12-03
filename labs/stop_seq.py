import boto3
import time
REGION = "ap-southeast-2"
ACCOUNT_ID = "415744340135"
INF_PROFILE = (
    f"arn:aws:bedrock:{REGION}:{ACCOUNT_ID}:application-inference-profile/pj4kpzyk2sjx"
)

bedrock = boto3.client("bedrock-runtime")

start = time.perf_counter()
resp = bedrock.converse(
    modelId=INF_PROFILE,  # example ID, verify in your Region
    system=[{"text": "You extract fields from invoices and reply with JSON only."}],
    messages=[
        {
            "role": "user",
            "content": [
                {
                    "text": "Invoice: INV-1001. Vendor: Acme Supplies. Date: 2026-11-30. Total: $125.50. Items: 2x Printer Paper at $25.25, 3x Pens at $25.00. Return the extracted fields as JSON."
                }
            ],
        }
    ],
    inferenceConfig={
        "maxTokens": 100,  # always set explicitly
        "temperature": 0.0,  # extraction: favor consistency
        "topP": 0.9,
        "stopSequences": ["</json>"], # need to see which stop sequence works
    },
    # topK and other provider-specific knobs go here, not in inferenceConfig
    # additionalModelRequestFields={"top_k": 40}, # Not supported for this model
)

print(f"Response:\n{resp['output']['message']['content'][0]['text']}")
# print(resp["stopReason"], resp["usage"])  # inputTokens, outputTokens, totalTokens
print(f"Stop reason: {resp['stopReason']}")
print(f"Usage: {resp['usage']}")
print(f"Time: {time.perf_counter() - start}")
