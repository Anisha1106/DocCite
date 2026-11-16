import json
import urllib.request

URL = "http://127.0.0.1:8000/api/ask/stream"
question = input("Question: ")

request = urllib.request.Request(
    URL,
    data=json.dumps({"question": question}).encode(),
    headers={"Content-Type": "application/json"},
)

with urllib.request.urlopen(request, timeout=600) as response:
    for line in response:
        event = json.loads(line)
        if event["type"] == "sources":
            for i, s in enumerate(event["sources"], start=1):
                print(f"[{i}] {s['source']}, page {s['page']}")
            print()
        elif event["type"] == "token":
            print(event["text"], end="", flush=True)
        elif event["type"] == "done":
            print("\n\nDone.")